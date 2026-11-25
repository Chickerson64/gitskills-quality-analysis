"""Run a bounded NLP measurement pilot on the pinned GitSkills sample."""

import argparse
import hashlib
import json
import os
import random
import sqlite3
import statistics
import tempfile
import time
from collections import Counter
from contextlib import closing
from dataclasses import asdict
from importlib.metadata import version
from pathlib import Path

from gitskills_quality import nlp_text
from gitskills_quality.sample import validate_database

QUESTIONS = {
    "readability": (
        "Repeated rereading needed to parse the prose.",
        "Occasional rereading needed.",
        "Prose easy to read on the first pass.",
    ),
    "clarity": (
        "Intended action, references, or branches are unresolved.",
        "The action and context can be inferred with some effort.",
        "Intended actions, references, and applicable branches are clear.",
    ),
    "specificity": (
        "Essential operational details are missing.",
        "Some useful details are explicit but an important detail is missing.",
        "Relevant inputs, conditions, constraints, and checks are explicit as needed.",
    ),
}
SYNTHETIC = {
    "clarity_low": "Move the draft and the checklist. Put it beside the other one.",
    "clarity_high": "Move the draft and the checklist. Put the draft beside the checklist.",
    "specificity_low": "Save the report to a folder and check that it looks right.",
    "specificity_high": "Save the report to `reports/summary.txt` and check that it has exactly 3 rows.",
}


def sample_rows(path, seed):
    """Draw four hashes per length and structure cell from a stable frame."""
    rng = random.Random(seed)
    cells = {}
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute("""
            SELECT file_sha, body_chars,
                   (instr(content, char(96)||char(96)||char(96)) > 0 OR
                    instr(content, '~~~') > 0),
                   (instr(content, char(10)||'- ') > 0 OR
                    instr(content, char(10)||'1. ') > 0)
            FROM artifacts WHERE dedup_primary=1 AND body_chars IS NOT NULL
            ORDER BY file_sha
        """)
        for sha, length, fence, listed in rows:
            band = 0 if length < 3000 else 1 if length < 10000 else 2
            cells.setdefault((band, fence, listed), []).append(sha)
        for cell in sorted(cells):
            for sha in rng.sample(cells[cell], min(4, len(cells[cell]))):
                raw = db.execute(
                    "SELECT content FROM artifacts WHERE file_sha=? AND dedup_primary=1",
                    (sha,),
                ).fetchone()[0]
                yield sha, raw, cell


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    ) as output:
        scratch = Path(output.name)
        try:
            output.write(canonical(value) + "\n")
            output.close()
            scratch.replace(path)
        finally:
            scratch.unlink(missing_ok=True)


def validate_scores(scores):
    if set(scores) != set(QUESTIONS) or any(
        type(score) is not int or score not in (0, 1, 2) for score in scores.values()
    ):
        raise ValueError("Expected three integer ordinal choices")


class BudgetLimit(Exception):
    """The next live request exceeds the planning budget."""


def cached_score(adapter, identity, state, repeat, cache, *, before_live=None):
    key = hashlib.sha256(
        canonical([identity, QUESTIONS, state, repeat]).encode()
    ).hexdigest()
    path = cache / f"{key}.json"
    if path.exists():
        result = json.loads(path.read_text())
        validate_scores(result)
        return result, True
    if before_live is not None:
        before_live()
    result = adapter.score(state, QUESTIONS)
    validate_scores(result)
    write_json(path, result)
    return result, False


def weighted_scores(rows):
    """Average ordinal encodings weighted by serialized chunk word counts."""
    weight = sum(row["words"] for row in rows)
    if not weight:
        return None
    return {
        key: sum(row["scores"][key] * row["words"] for row in rows) / weight
        for key in QUESTIONS
    }


def analyze(records):
    """Report paired chunk agreements and sensitivity, keeping populations apart."""
    from itertools import combinations

    reports = {}
    for population in ("sample", "synthetic"):
        eligible = [record for record in records if record["population"] == population]
        indexes = {}
        for record in eligible:
            for row in record["attempts"]:
                if "scores" in row:
                    indexes.setdefault((row["model"], row["repeat"]), {})[
                        record["id"], row["chunk"]
                    ] = row["scores"]
        paired = []
        for left, right in combinations(sorted(indexes), 2):
            if left[0] != right[0] and left[1] != right[1]:
                continue
            shared = indexes[left].keys() & indexes[right].keys()
            paired.append(
                {
                    "left": left,
                    "right": right,
                    "paired_chunks": len(shared),
                    "exact_matches": {
                        key: sum(
                            indexes[left][unit][key] == indexes[right][unit][key]
                            for unit in shared
                        )
                        for key in QUESTIONS
                    },
                }
            )
        attempts = [row for record in eligible for row in record["attempts"]]
        flesch = [
            record["readability"]["flesch"]
            for record in eligible
            if record.get("readability", {}).get("flesch") is not None
        ]
        indicator_rows = [
            record["indicators"] for record in eligible if record.get("indicators")
        ]
        indicator_values = {
            key: [row[key] for row in indicator_rows if type(row[key]) in (int, float)]
            for key in (indicator_rows[0] if indicator_rows else ())
            if key != "reason"
        }
        reports[population] = {
            "documents": len(eligible),
            "flesch": {
                "n": len(flesch),
                "median": statistics.median(flesch) if flesch else None,
            },
            "indicators": {
                key: {
                    "n": len(values),
                    "median": statistics.median(values) if values else None,
                }
                for key, values in indicator_values.items()
            },
            "missing_reasons": Counter(r["reason"] for r in eligible if r["reason"]),
            "readability_missing_reasons": Counter(
                reason
                for record in eligible
                if (reason := record.get("readability", {}).get("reason"))
            ),
            "indicator_missing_reasons": Counter(
                row["reason"] for row in indicator_rows if row["reason"]
            ),
            "cached_attempts": Counter(
                row["model"] for row in attempts if row.get("cached")
            ),
            "attempt_status": Counter(f"{r['model']}:{r['status']}" for r in attempts),
            "wall_seconds_by_model": {
                model: sum(
                    r["seconds"]
                    for r in attempts
                    if r["model"] == model and not r.get("cached")
                )
                for model in sorted({r["model"] for r in attempts})
            },
            "chunk_distributions": [
                {
                    "model": model,
                    "repeat": repeat,
                    "n": len(values),
                    "counts": {
                        key: [
                            sum(v[key] == score for v in values.values())
                            for score in range(3)
                        ]
                        for key in QUESTIONS
                    },
                }
                for (model, repeat), values in sorted(indexes.items())
            ],
            "paired": paired,
        }
        if population == "synthetic":
            reports[population]["high_minus_low"] = [
                {
                    "model": model,
                    "repeat": repeat,
                    "construct": key,
                    "delta": values[key + "_high", 1][key]
                    - values[key + "_low", 1][key],
                }
                for (model, repeat), values in sorted(indexes.items())
                for key in ("clarity", "specificity")
                if (key + "_high", 1) in values and (key + "_low", 1) in values
            ]
    return reports


def jev_authorized(args):
    return os.environ.get(
        "GITSKILLS_JEV_APPROVED"
    ) == "1" and 0 < args.jev_usd_limit < float("inf")


def run_pilot(args, jev_class, laya_class):
    from gitskills_quality import nlp_models

    if args.jev and not jev_authorized(args):
        raise PermissionError("Jev requires data and spending approval.")
    implementation_digest = hashlib.sha256(
        Path(nlp_models.__file__).read_bytes()
    ).hexdigest()
    identities = {}
    adapters = {}
    startup = {}
    for name, enabled, cls in (
        ("laya", args.laya, laya_class),
        ("jev", args.jev, jev_class),
    ):
        if enabled:
            started = time.perf_counter()
            try:
                adapters[name] = (
                    cls.load(device=args.laya_device)
                    if name == "laya"
                    else cls(allow_remote=True)
                )
            except Exception as error:
                startup[name] = {"error_type": type(error).__name__}
            else:
                startup[name] = {"seconds": time.perf_counter() - started}
                identities[name] = {
                    "adapter": adapters[name].identity,
                    "implementation_sha256": implementation_digest,
                }
                if name == "laya":
                    identities[name]["packages"] = {
                        package: version(package)
                        for package in (
                            "laya",
                            "torch",
                            "transformers",
                            "tokenizers",
                            "safetensors",
                        )
                    }
    source = [
        ("sample", sha, raw, cell)
        for sha, raw, cell in sample_rows(args.database, args.seed)
    ] + [("synthetic", key, raw, None) for key, raw in SYNTHETIC.items()]
    records = []
    estimated_usd = 0.0
    reserved_usd = 0.0

    def reserve_jev(cost):
        nonlocal reserved_usd
        if reserved_usd + 3 * cost > args.jev_usd_limit:
            raise BudgetLimit
        reserved_usd += 3 * cost

    for population, key, raw, cell in source:
        document = nlp_text.preprocess(raw)
        language = nlp_text.language_screen(document.prose)
        reason = None
        if population == "sample" and language.status != "eligible":
            reason = language.status
        elif not document.prose.strip():
            reason = "empty_prose"
        chunks = nlp_text.chunk_document(document, max_words=120)
        row = {
            "population": population,
            "id": key,
            "sampling_cell": cell,
            "language": asdict(language),
            "reason": reason,
            "frontmatter": document.frontmatter_status,
            "excluded_counts": document.excluded_counts,
            "readability": asdict(
                nlp_text.readability(
                    document,
                    language="en" if reason is None else None,
                    min_words=1 if population == "synthetic" else 100,
                    min_sentences=1 if population == "synthetic" else 3,
                )
            ),
            "indicators": asdict(nlp_text.indicators(document))
            if reason is None
            else None,
            "chunk_count": len(chunks.chunks),
            "oversize_blocks": [
                [block.start_line, block.end_line] for block in chunks.oversize_blocks
            ],
            "attempts": [],
        }
        records.append(row)
        if reason is not None:
            continue
        scheduled = chunks.chunks
        if len(scheduled) > 3:
            scheduled = (scheduled[0], scheduled[len(scheduled) // 2], scheduled[-1])
        row["scheduled_chunks"] = [
            {
                "index": chunk.index,
                "words": chunk.words,
                "line_ranges": [
                    [block.start_line, block.end_line] for block in chunk.blocks
                ],
                "sha256": hashlib.sha256(chunk.text.encode()).hexdigest(),
            }
            for chunk in scheduled
        ]
        for chunk in scheduled:
            # UTF-8 payload bytes supply a conservative proxy for billed input.
            cost = nlp_models.estimate_jev_cost_usd(
                nlp_models.estimate_jev_input_tokens(chunk.text, QUESTIONS) + 1024
            )
            estimated_usd += args.repeats * cost
            for name, adapter in adapters.items():
                for repeat in range(args.repeats):
                    attempt = {
                        "model": name,
                        "repeat": repeat,
                        "chunk": chunk.index,
                        "words": chunk.words,
                        "status": "ok",
                        "seconds": 0.0,
                    }
                    row["attempts"].append(attempt)
                    started = time.perf_counter()
                    try:
                        if not adapter.fits(chunk.text, QUESTIONS):
                            attempt["status"] = "context_limit"
                            continue
                        result, cached = cached_score(
                            adapter,
                            identities[name],
                            chunk.text,
                            repeat,
                            args.cache,
                            before_live=(lambda: reserve_jev(cost))
                            if name == "jev"
                            else None,
                        )
                        attempt.update(scores=result, cached=cached)
                        if name == "jev" and not cached:
                            attempt["provider_input_tokens"] = adapter.last_input_tokens
                    except BudgetLimit:
                        attempt["status"] = "budget_limit"
                    except Exception as error:
                        attempt["status"] = type(error).__name__
                    finally:
                        attempt["seconds"] = time.perf_counter() - started
        row["aggregates"] = [
            {
                "model": name,
                "repeat": repeat,
                "scores": weighted_scores(matches),
                "scored_chunks": len(matches),
                "scored_words": sum(item["words"] for item in matches),
            }
            for name in adapters
            for repeat in range(args.repeats)
            if (
                matches := [
                    item
                    for item in row["attempts"]
                    if item["model"] == name
                    and item["repeat"] == repeat
                    and "scores" in item
                ]
            )
        ]
    return {
        "runtime": {"platform": os.uname().machine, "python": os.sys.version},
        "startup": startup,
        "cache_identities": identities,
        "models": {
            k: {"checkpoint": a.model, "device": getattr(a, "device", None)}
            for k, a in adapters.items()
        },
        "estimated_jev_usd_byte_proxy": estimated_usd,
        "estimated_jev_usd_retry_reserve": reserved_usd,
        "summary": analyze(records),
        "records": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database", type=Path, default=Path("data/agent_skills_sample.db")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("outputs/issue7/pilot.json")
    )
    parser.add_argument("--cache", type=Path, default=Path("outputs/issue7/cache"))
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--repeats", type=int, choices=(2, 3), default=2)
    parser.add_argument("--laya-device", choices=("cpu", "mps"), default="cpu")
    parser.add_argument("--laya", action="store_true")
    parser.add_argument("--jev", action="store_true")
    parser.add_argument("--jev-usd-limit", type=float, default=0)
    args = parser.parse_args()
    if args.jev and not jev_authorized(args):
        parser.error(
            "Jev requires confirmed data and spending approval and a positive budget."
        )
    jev_class = laya_class = None
    if args.jev or args.laya:
        from gitskills_quality.nlp_models import JevAdapter, LayaAdapter

        jev_class, laya_class = JevAdapter, LayaAdapter
    digest = validate_database(args.database)
    records = run_pilot(args, jev_class, laya_class)
    write_json(
        args.output,
        {
            "schema_version": 2,
            "seed": args.seed,
            "database_sha256": digest,
            "repeats": args.repeats,
            **records,
        },
    )


if __name__ == "__main__":
    main()
