"""Profile the pinned GitSkills sample without exporting raw skill content."""

import argparse
import csv
import hashlib
import json
import math
import re
from collections import Counter
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from statistics import median

from langdetect import DetectorFactory, LangDetectException, detect_langs

from gitskills_quality.sample import (
    DATABASE,
    DATABASE_SHA256,
    REVISION,
    open_database,
    validate_database,
)

TABLES = ("artifacts", "repos", "artifact_siblings", "mining_runs")
HISTORY_FIELDS = ("first_commit_at", "last_commit_at", "commit_count")
COPY_GROUPS = """
SELECT file_sha, COUNT(*) AS occurrences, COUNT(DISTINCT repo_full_name) AS repositories,
       SUM(CASE WHEN dedup_primary = 1 THEN 1 ELSE 0 END) AS representatives
FROM artifacts WHERE file_sha IS NOT NULL AND TRIM(file_sha) != '' GROUP BY file_sha
"""
REPO_COUNTS = """
SELECT a.repo_full_name, COUNT(*) AS occurrences, COUNT(DISTINCT a.file_sha) AS contents
FROM artifacts a GROUP BY a.repo_full_name
"""


def records(db, sql):
    return [dict(row) for row in db.execute(sql)]


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def inspect_schema(db):
    return {
        "user_version": db.execute("PRAGMA user_version").fetchone()[0],
        "tables": {
            table: {
                "columns": records(db, f"PRAGMA table_info({identifier(table)})"),
                "foreign_keys": records(
                    db, f"PRAGMA foreign_key_list({identifier(table)})"
                ),
                "indexes": records(db, f"PRAGMA index_list({identifier(table)})"),
            }
            for table in TABLES
        },
    }


def summarize(values):
    if not values:
        return {"n": 0}
    ordered = sorted(values)
    return {
        "n": len(ordered),
        "min": ordered[0],
        "median": median(ordered),
        "p90_nearest_rank": ordered[math.ceil(len(ordered) * 0.90) - 1],
        "p99_nearest_rank": ordered[math.ceil(len(ordered) * 0.99) - 1],
        "max": ordered[-1],
    }


def timestamp(value):
    if value is None:
        return None
    try:
        date = datetime.fromisoformat(value)
    except ValueError:
        return None
    return date.astimezone(timezone.utc) if date.tzinfo is not None else None


def time_range(values):
    parsed = [timestamp(value) for value in values if value is not None]
    dates = [date for date in parsed if date is not None]
    return {
        "parsed": len(dates),
        "null": len(values) - len(parsed),
        "invalid": len(parsed) - len(dates),
        "earliest_utc": min(dates).isoformat() if dates else None,
        "latest_utc": max(dates).isoformat() if dates else None,
    }


def language_input(content):
    lines = content.splitlines()
    if lines and lines[0].strip() == "---":
        for index, line in enumerate(lines[1:], start=1):
            if line.strip() in {"---", "..."}:
                lines = lines[index + 1 :]
                break
    prose = []
    fence = None
    for line in lines:
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", line)
        if fence:
            if (
                marker
                and marker[1][0] == fence[0]
                and len(marker[1]) >= len(fence)
                and not marker[2].strip()
            ):
                fence = None
            continue
        if marker:
            fence = marker[1]
            continue
        if line.startswith(("    ", "\t")):
            continue
        line = re.sub(r"`[^`]*`|https?://\S+|\]\([^)]*\)", " ", line)
        prose.append(line)
    return " ".join(prose)


def inferred_language(content):
    prose = language_input(content)
    if sum(char.isalpha() for char in prose) < 200:
        return "unknown_short"
    try:
        best = detect_langs(prose[:2000])[0]
    except LangDetectException:
        return "unknown_detector"
    return best.lang if best.prob >= 0.90 else "unknown_low_score"


def content_profile(db):
    DetectorFactory.seed = 0
    languages = Counter()
    lengths = {
        "bytes_utf8": [],
        "characters": [],
        "physical_lines": [],
        "body_chars": [],
    }
    audit = Counter()
    for row in db.execute("""
        SELECT file_sha, dedup_primary, CAST(content AS BLOB) AS content, body_chars,
               filename, frontmatter_valid
        FROM artifacts ORDER BY repo_full_name, path
    """):
        content = row["content"]
        primary = row["dedup_primary"] == 1
        sha = row["file_sha"]
        audit["malformed_file_sha"] += not bool(re.fullmatch("[0-9a-f]{40}", sha or ""))
        audit["invalid_primary_flag"] += row["dedup_primary"] not in (0, 1)
        audit["non_exact_filename_occurrences"] += row["filename"] != "SKILL.md"
        if primary:
            audit["frontmatter_flag_zero_representatives"] += (
                row["frontmatter_valid"] == 0
            )
            audit["representatives_missing_content"] += content is None
            if row["body_chars"] is not None:
                lengths["body_chars"].append(row["body_chars"])
                audit["representatives_zero_body_chars"] += row["body_chars"] == 0
        if content is None:
            continue
        audit["nonrepresentatives_with_content"] += not primary
        blob_sha = hashlib.sha1(f"blob {len(content)}\0".encode() + content).hexdigest()
        audit["stored_content_blob_sha_mismatches"] += blob_sha != sha
        try:
            decoded = content.decode("utf-8")
        except UnicodeDecodeError:
            audit["invalid_utf8_content"] += 1
            continue
        audit["empty_stored_content"] += not decoded
        audit["stored_text_with_nul"] += "\0" in decoded
        if primary:
            lengths["bytes_utf8"].append(len(content))
            lengths["characters"].append(len(decoded))
            lengths["physical_lines"].append(
                decoded.count("\n") + bool(decoded and not decoded.endswith("\n"))
            )
            languages[inferred_language(decoded)] += 1
    return lengths, sorted(languages.items()), dict(audit)


def has_complete_history(row):
    first, last = (timestamp(row[field]) for field in HISTORY_FIELDS[:2])
    count = row["commit_count"]
    return (
        first is not None
        and last is not None
        and first <= last
        and type(count) is int
        and count >= 1
    )


def history_profile(db):
    coverage = Counter()
    warnings = Counter(
        dict.fromkeys(
            (
                "first_after_discovery",
                "last_after_discovery",
                "last_after_mining_run_end",
                "multi_commit",
                "multi_commit_last_at_or_before_discovery",
            ),
            0,
        )
    )
    rows = records(
        db,
        "SELECT dedup_primary, location_class, history_fetched, "
        "first_commit_at, last_commit_at, commit_count, discovered_at FROM artifacts",
    )
    last_run = max(
        (
            date
            for (value,) in db.execute("SELECT finished_at FROM mining_runs")
            if (date := timestamp(value)) is not None
        ),
        default=None,
    )
    for row in rows:
        unit = "representative" if row["dedup_primary"] == 1 else "other occurrence"
        location = row["location_class"] or "missing"
        if has_complete_history(row):
            status = "usable endpoints and count"
        elif row["history_fetched"] == 1 or any(
            row[field] is not None for field in HISTORY_FIELDS
        ):
            status = "flagged or partial, unusable summary"
        else:
            status = "no stored history"
        coverage[unit, location, status] += 1
        first = timestamp(row["first_commit_at"])
        last = timestamp(row["last_commit_at"])
        discovery = timestamp(row["discovered_at"])
        warnings["first_after_discovery"] += bool(
            first and discovery and first > discovery
        )
        warnings["last_after_discovery"] += bool(
            last and discovery and last > discovery
        )
        warnings["last_after_mining_run_end"] += bool(
            last and last_run and last > last_run
        )
        if has_complete_history(row) and row["commit_count"] > 1:
            warnings["multi_commit"] += 1
            warnings["multi_commit_last_at_or_before_discovery"] += bool(
                discovery and last <= discovery
            )
    return {
        "by_unit_location_status": [
            {"unit": unit, "location_class": location, "status": status, "n": count}
            for (unit, location, status), count in sorted(coverage.items())
        ],
        "usable_rows": sum(
            n for (_, _, s), n in coverage.items() if s == "usable endpoints and count"
        ),
        "commit_count": summarize(
            [row["commit_count"] for row in rows if has_complete_history(row)]
        ),
        "chronology": dict(warnings),
        "timestamps": {
            key: time_range([row[key] for row in rows])
            for key in ("discovered_at", "first_commit_at", "last_commit_at")
        },
    }


def missing_fields(db, schema):
    output = []
    scopes = [
        ("artifacts", "all occurrences", "1"),
        ("artifacts", "representatives", "dedup_primary = 1"),
        ("artifacts", "nonrepresentatives", "dedup_primary = 0"),
        ("repos", "repositories", "1"),
        ("artifact_siblings", "sibling entries", "1"),
        ("mining_runs", "source mining runs", "1"),
    ]
    for table, unit, predicate in scopes:
        fields = [col["name"] for col in schema["tables"][table]["columns"]]
        aggregates = []
        for field in map(identifier, fields):
            aggregates.extend(
                (
                    f"COUNT(*) - COUNT({field})",
                    f"COUNT(CASE WHEN TYPEOF({field}) = 'text' AND TRIM({field},"
                    " char(9,10,11,12,13,32)) = '' THEN 1 END)",
                )
            )
        n, *counts = db.execute(
            f"SELECT COUNT(*), {', '.join(aggregates)} FROM {table} WHERE {predicate}"
        ).fetchone()
        for index, field in enumerate(fields):
            output.append(
                {
                    "table": table,
                    "unit": unit,
                    "field": field,
                    "n": n,
                    "null": counts[2 * index],
                    "blank_text": counts[2 * index + 1],
                }
            )
    return output


def profile(db):
    schema = inspect_schema(db)
    copy_groups = records(db, COPY_GROUPS)
    repo_counts = records(db, REPO_COUNTS)
    row_counts = {
        table: db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        for table in TABLES
    }
    joined = records(
        db,
        """
        SELECT
          (SELECT COUNT(*) FROM artifacts a LEFT JOIN repos r
             ON r.full_name = a.repo_full_name WHERE r.full_name IS NULL) AS artifact_repo_orphans,
          (SELECT COUNT(*) FROM repos r LEFT JOIN artifacts a
             ON r.full_name = a.repo_full_name WHERE a.repo_full_name IS NULL) AS repos_without_artifacts,
          (SELECT COUNT(*) FROM artifact_siblings s LEFT JOIN artifacts a
             ON a.repo_full_name = s.repo_full_name AND a.path = s.artifact_path
             WHERE a.repo_full_name IS NULL) AS sibling_orphans,
          (SELECT COUNT(*) FROM artifact_siblings s JOIN artifacts a
             ON a.repo_full_name = s.repo_full_name AND a.path = s.artifact_path
             WHERE a.dedup_primary = 0) AS siblings_on_nonrepresentatives,
          (SELECT COUNT(*) FROM artifact_siblings WHERE content IS NOT NULL) AS siblings_with_text,
          (SELECT COUNT(*) FROM artifact_siblings
             WHERE content_fetched = 1 AND content IS NULL) AS sibling_fetch_flags_without_text,
          (SELECT COUNT(DISTINCT discovered_at) FROM artifacts) AS distinct_discovery_timestamps,
          (SELECT COUNT(*) FROM artifacts a WHERE EXISTS
             (SELECT 1 FROM mining_runs m WHERE m.started_at = a.discovered_at))
             AS discovery_equals_run_start,
          (SELECT COUNT(DISTINCT owner) FROM repos WHERE TRIM(owner) != '') AS repository_owners
    """,
    )[0]
    copies = [group["occurrences"] for group in copy_groups]
    spread = [group["repositories"] for group in copy_groups]
    lengths, languages, audit = content_profile(db)
    repository_stats = {}
    for key in ("stars", "forks"):
        repository_stats[key] = summarize(
            [
                value
                for (value,) in db.execute(
                    f"SELECT {key} FROM repos WHERE {key} IS NOT NULL"
                )
            ]
        )
    for key in ("created_at", "pushed_at"):
        repository_stats[key] = time_range(
            [value for (value,) in db.execute(f"SELECT {key} FROM repos")]
        )
    summary = {
        "revision": REVISION,
        "database_sha256": DATABASE_SHA256,
        "row_counts": row_counts,
        "occurrence_relationships": joined,
        "content_audit": audit,
        "copy_groups": {
            "groups": len(copies),
            "grouped_occurrences": sum(copies),
            "ungrouped_occurrences": row_counts["artifacts"] - sum(copies),
            "groups_without_one_representative": sum(
                row["representatives"] != 1 for row in copy_groups
            ),
            "singletons": copies.count(1),
            "multiple_occurrence_groups": sum(count > 1 for count in copies),
            "cross_repository_groups": sum(count > 1 for count in spread),
            "occurrences_in_multiple_groups": sum(
                count for count in copies if count > 1
            ),
            "excess_occurrences": sum(count - 1 for count in copies),
            "occurrences_per_content": summarize(copies),
            "repositories_per_content": summarize(spread),
        },
        "repositories": {
            "grouped_occurrences": sum(row["occurrences"] for row in repo_counts),
            "occurrences_per_repository": summarize(
                [row["occurrences"] for row in repo_counts]
            ),
            "distinct_contents_per_repository": summarize(
                [row["contents"] for row in repo_counts]
            ),
            **repository_stats,
            "languages": records(
                db,
                """
                SELECT language, COUNT(*) AS n FROM repos GROUP BY language ORDER BY n DESC, language
            """,
            ),
            "fork_status": records(
                db, "SELECT is_fork, COUNT(*) AS n FROM repos GROUP BY is_fork"
            ),
            "license_values": records(
                db,
                "SELECT license, COUNT(*) AS n FROM repos GROUP BY license ORDER BY n DESC, license",
            ),
        },
        "location_counts": records(
            db,
            "SELECT location_class, COUNT(*) AS n FROM artifacts GROUP BY location_class",
        ),
        "representative_lengths": {
            key: summarize(values) for key, values in lengths.items()
        },
        "inferred_document_languages": [
            {"label": label, "n": n} for label, n in languages
        ],
        "history": history_profile(db),
        "mining_run_timestamps": {
            key: time_range(
                [value for (value,) in db.execute(f"SELECT {key} FROM mining_runs")]
            )
            for key in ("started_at", "finished_at")
        },
    }
    return (
        summary,
        schema,
        missing_fields(db, schema),
        copies,
        spread,
        lengths,
        repo_counts,
    )


def distribution(values, label):
    return [{label: value, "n": n} for value, n in sorted(Counter(values).items())]


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        writer.writerows(rows)


def generate(database, output):
    from gitskills_quality.figures import render_figures

    validate_database(database)
    with closing(open_database(database)) as db:
        summary, schema, missing, copies, spread, lengths, repo_counts = profile(db)
    output.mkdir(parents=True, exist_ok=True)
    for name, value in (("profile", summary), ("schema", schema)):
        (output / f"{name}.json").write_text(
            json.dumps(value, indent=2) + "\n", encoding="utf-8"
        )
    write_csv(
        output / "missing_data.csv",
        missing,
        ["table", "unit", "field", "n", "null", "blank_text"],
    )
    coverage = summary["history"]["by_unit_location_status"]
    write_csv(
        output / "history_coverage.csv",
        coverage,
        ["unit", "location_class", "status", "n"],
    )
    series = {
        "copy_count": (copies, "occurrences"),
        "copy_repository_spread": (spread, "repositories"),
        "repository_occurrences": (
            [row["occurrences"] for row in repo_counts],
            "occurrences",
        ),
        "repository_distinct_contents": (
            [row["contents"] for row in repo_counts],
            "contents",
        ),
        **{f"size_{key}": (values, key) for key, values in lengths.items()},
    }
    for name, (values, label) in series.items():
        write_csv(output / f"{name}.csv", distribution(values, label), [label, "n"])
    render_figures(output, summary, copies, lengths, missing)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data") / DATABASE)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/phase1"))
    args = parser.parse_args()
    generate(args.database, args.output_dir)


if __name__ == "__main__":
    main()
