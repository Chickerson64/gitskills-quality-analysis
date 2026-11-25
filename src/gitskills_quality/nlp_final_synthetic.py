"""Run the frozen Stage B.2 synthetic screen or compare its matched artifacts."""

import argparse
import hashlib
import json
import math
import os
import time
from collections import Counter
from pathlib import Path
from statistics import median

from gitskills_quality.nlp_models import (
    JevAdapter,
    LayaAdapter,
    build_choice_questions,
    estimate_jev_cost_usd,
    estimate_jev_input_tokens,
)
from gitskills_quality.nlp_pilot import canonical, write_json
from gitskills_quality.nlp_sensitivity import CONCRETE, read_answer

SUITE = Path(__file__).with_name("nlp_b2_pairs.json")
THRESHOLD = 0.10
PLAN_SHA256 = "7c1fb5fbfc015188ba94d794715d8595a79d283ac0304b2cc803e5bec2218ca2"
CRITERIA = {
    "directional_minimum": 4,
    "directional_total": 5,
    "neutral_minimum": 2,
    "neutral_total": 3,
    "rank_tolerance": THRESHOLD,
    "require_full_coverage": True,
    "allow_material_decreases": 0,
}


def build_plan(pairs):
    if len({p["id"] for p in pairs}) != len(pairs):
        raise ValueError("Pair identifiers must be unique")
    required = {
        (construct, kind): count
        for construct in CONCRETE
        for kind, count in (("directional", 5), ("neutral", 3))
    }
    if Counter((p["construct"], p["kind"]) for p in pairs) != required:
        raise ValueError("Unexpected synthetic suite composition")
    plan = []
    for pair in pairs:
        if (
            not all(
                isinstance(pair[key], str) and pair[key].strip()
                for key in ("first", "second")
            )
            or pair["first"] == pair["second"]
        ):
            raise ValueError("Expected two distinct, nonempty texts")
        construct = pair["construct"]
        rubric = {construct: CONCRETE[construct]}
        for side in ("first", "second"):
            plan.append(
                {
                    "id": pair["id"],
                    "construct": construct,
                    "kind": pair["kind"],
                    "side": side,
                    "text": pair[side],
                    "payload_questions": build_choice_questions(rubric),
                }
            )
    return plan


def frozen_plan():
    plan = build_plan(json.loads(SUITE.read_text()))
    digest = hashlib.sha256(canonical([CRITERIA, plan]).encode()).hexdigest()
    if digest != PLAN_SHA256:
        raise ValueError("The frozen Stage B.2 suite, rubric or criteria changed")
    return plan


def summarize(plan, results):
    result_by_case = {(row["id"], row["side"]): row for row in results}
    summary = {}
    for construct in CONCRETE:
        rows = [row for row in plan if row["construct"] == construct]
        metrics = {}
        for measure in ("choice", "ordinal_expectation"):
            tolerance = THRESHOLD if measure == "ordinal_expectation" else 0
            outcomes = {"directional": [], "neutral": []}
            for row in rows:
                if row["side"] != "first":
                    continue
                values = [
                    result_by_case.get((row["id"], side), {})
                    .get("answer", {})
                    .get(measure)
                    for side in ("first", "second")
                ]
                if None not in values:
                    outcomes[row["kind"]].append(values[1] - values[0])
            directional = outcomes["directional"]
            neutral = outcomes["neutral"]
            if measure == "choice":
                improves = sum(d > 0 for d in directional)
                declines = sum(d < 0 for d in directional)
                stable = sum(d == 0 for d in neutral)
            else:
                improves = sum(
                    d > tolerance or math.isclose(d, tolerance, abs_tol=1e-12)
                    for d in directional
                )
                declines = sum(
                    d < -tolerance and not math.isclose(d, -tolerance, abs_tol=1e-12)
                    for d in directional
                )
                stable = sum(
                    abs(d) < tolerance or math.isclose(abs(d), tolerance, abs_tol=1e-12)
                    for d in neutral
                )
            metrics[measure] = {
                "directional_complete": len(directional),
                "directional_improved": improves,
                "material_declines": declines,
                "neutral_complete": len(neutral),
                "neutral_stable": stable,
                "median_directional_delta": median(directional)
                if directional
                else None,
                "pass": len(directional) == 5
                and len(neutral) == 3
                and improves >= 4
                and declines == 0
                and stable >= 2,
            }
        summary[construct] = {
            "metrics": metrics,
            "choice_counts": Counter(
                result["answer"]["choice"]
                for result in results
                if result["construct"] == construct and "answer" in result
            ),
        }
    return summary


def agreement(left, right):
    if (
        not str(left.get("model", "")).startswith(LayaAdapter.model + "|")
        or right.get("model") != JevAdapter.model
    ):
        raise ValueError(
            "Supply the pinned Laya artifact first and the pinned Jev artifact second"
        )
    plan = frozen_plan()
    expected = {(row["id"], row["side"]): row for row in plan}
    results = []
    for artifact in (left, right):
        if artifact["plan"] != plan or artifact["criteria"] != CRITERIA:
            raise ValueError("Artifact differs from the frozen plan")
        index = {(r["id"], r["side"]): r for r in artifact["results"]}
        if len(index) != len(artifact["results"]) or index.keys() != expected.keys():
            raise ValueError("Missing, extra or duplicate result rows")
        for key, row in index.items():
            if any(
                row[field] != expected[key][field] for field in ("construct", "kind")
            ):
                raise ValueError("Result metadata differ from plan")
        results.append(index)
    summary = {}
    for construct in CONCRETE:
        paired = [
            (row["answer"], results[1][key]["answer"])
            for key, row in results[0].items()
            if row["construct"] == construct
            and "answer" in row
            and "answer" in results[1][key]
        ]
        rank_gaps = [
            abs(a["ordinal_expectation"] - b["ordinal_expectation"])
            for a, b in paired
            if "ordinal_expectation" in a and "ordinal_expectation" in b
        ]
        summary[construct] = {
            "matched_choices": len(paired),
            "exact_choices": sum(a["choice"] == b["choice"] for a, b in paired),
            "matched_ranks": len(rank_gaps),
            "median_absolute_rank_gap": median(rank_gaps) if rank_gaps else None,
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("plan", "laya", "jev"), default="plan")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--jev-usd-limit", type=float, default=0)
    parser.add_argument("--compare", nargs=2, type=Path)
    args = parser.parse_args()
    if args.compare:
        left, right = (json.loads(path.read_text()) for path in args.compare)
        write_json(args.output, agreement(left, right))
        return
    plan = frozen_plan()
    tokens = [
        estimate_jev_input_tokens(r["text"], {r["construct"]: CONCRETE[r["construct"]]})
        + 1024
        for r in plan
    ]
    estimate = estimate_jev_cost_usd(sum(tokens))
    adapter = None
    if args.model == "jev":
        if (
            os.getenv("GITSKILLS_JEV_B2_APPROVED") != "1"
            or not os.getenv("TYPESAFE_API_KEY", "").strip()
            or not estimate <= args.jev_usd_limit <= 0.10
        ):
            parser.error(
                "This synthetic schedule needs explicit B.2 approval, credentials and sufficient budget up to $0.10."
            )
        adapter = JevAdapter(allow_remote=True, max_retries=0)
    elif args.model == "laya":
        adapter = LayaAdapter.load()
    results = []
    reserved = 0
    if adapter:
        for case, token_estimate in zip(plan, tokens, strict=True):
            construct = case["construct"]
            rubric = {construct: CONCRETE[construct]}
            row = {key: case[key] for key in ("id", "side", "construct", "kind")}
            results.append(row)
            if (
                args.model == "jev"
                and estimate_jev_cost_usd(reserved + token_estimate)
                > args.jev_usd_limit
            ):
                row["error"] = "budget_limit"
                continue
            started = time.perf_counter()
            attempted = False
            try:
                if adapter.fits(case["text"], rubric):
                    attempted = True
                    row["answer"] = read_answer(
                        adapter.choice_response(case["text"], rubric), construct, False
                    )
                else:
                    row["error"] = "context_limit"
            except (ValueError, RuntimeError) as error:
                row["error"] = type(error).__name__
            row["seconds"] = time.perf_counter() - started
            if args.model == "jev" and attempted:
                meter = adapter.last_input_tokens
                row["provider_input_tokens"] = meter
                reserved += meter if meter is not None else token_estimate
    write_json(
        args.output,
        {
            "criteria": CRITERIA,
            "plan": plan,
            "estimated_jev_usd": estimate,
            "model": adapter.identity if adapter else None,
            "results": results,
            "summary": summarize(plan, results),
            "jev_metered_or_reserved_usd": estimate_jev_cost_usd(reserved),
        },
    )


if __name__ == "__main__":
    main()
