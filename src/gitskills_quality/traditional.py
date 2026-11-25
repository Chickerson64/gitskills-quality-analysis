"""Export traditional metrics for the pinned GitSkills sample."""

import argparse
import hashlib
import json
import re
from collections import Counter
from contextlib import closing
from pathlib import Path
from statistics import median

from matplotlib import rc_context

from gitskills_quality.explore import has_complete_history, timestamp, write_csv
from gitskills_quality.figures import TEAL, chart, save
from gitskills_quality.sample import (
    DATABASE,
    DATABASE_SHA256,
    REVISION,
    open_database,
    validate_database,
)

GROUPS = """
WITH selected AS (
    SELECT DISTINCT file_sha FROM artifacts ORDER BY file_sha LIMIT ?
)
SELECT a.file_sha, COUNT(*) AS occurrence_count,
       COUNT(DISTINCT a.repo_full_name) AS repository_count
FROM artifacts a JOIN selected USING (file_sha)
GROUP BY a.file_sha ORDER BY a.file_sha
"""


def content_metrics(raw, sha):
    if hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest() != sha:
        raise ValueError(f"Representative text does not match blob {sha}")
    lines = raw.decode("utf-8").split("\n")
    if lines[-1] == "":
        lines.pop()
    return {
        "bytes": len(raw),
        "physical_lines": len(lines),
        "nonblank_lines": sum(bool(line.strip()) for line in lines),
    }


def path_history(row):
    touch_count = age = None
    if not row["history_fetched"]:
        status = "not_collected"
    elif not has_complete_history(row):
        status = "invalid_history"
    elif (discovery := timestamp(row["discovered_at"])) is None:
        status = "invalid_discovery"
    else:
        first = timestamp(row["first_commit_at"])
        last = timestamp(row["last_commit_at"])
        touch_count = row["commit_count"]
        if first > discovery:
            status = "first_after_discovery"
        else:
            age = (discovery - first).total_seconds() / 86400
            status = (
                "last_after_discovery" if last > discovery else "endpoints_by_discovery"
            )
    return {
        "history_status": status,
        "approx_path_age_days": age,
        "collected_path_touches": touch_count,
        "path_touches_endpoints_by_discovery": (
            touch_count if status == "endpoints_by_discovery" else None
        ),
    }


def describe(rows, column):
    values = [row[column] for row in rows if row[column] is not None]
    return {
        "eligible": len(values),
        "total": len(rows),
        "missing": len(rows) - len(values),
        "min": min(values, default=None),
        "median": median(values) if values else None,
        "max": max(values, default=None),
    }


def measure(db, limit):
    groups = [dict(row) for row in db.execute(GROUPS, (limit,))]
    if not groups or any(
        not re.fullmatch("[0-9a-f]{40}", g["file_sha"] or "") for g in groups
    ):
        raise ValueError("Expected nonempty selection with valid Git blob identifiers")
    selected = "SELECT DISTINCT file_sha FROM artifacts ORDER BY file_sha LIMIT ?"
    features = []
    for row in db.execute(
        f"""SELECT file_sha, CAST(content AS BLOB), frontmatter_valid FROM artifacts
        WHERE dedup_primary = 1 AND file_sha IN ({selected}) ORDER BY file_sha""",
        (limit,),
    ):
        sha, raw, frontmatter = row
        if raw is None:
            raise ValueError(f"No representative text for {sha}")
        features.append(
            {
                "file_sha": sha,
                **content_metrics(raw, sha),
                "frontmatter_valid": frontmatter,
            }
        )
    if [r["file_sha"] for r in features] != [r["file_sha"] for r in groups]:
        raise ValueError("Expected one representative per selected blob")

    occurrences = []
    for row in db.execute(
        f"""SELECT file_sha, repo_full_name, path, location_class, dedup_primary,
        history_fetched, first_commit_at, last_commit_at, commit_count, discovered_at
        FROM artifacts WHERE file_sha IN ({selected}) ORDER BY repo_full_name, path""",
        (limit,),
    ):
        occurrence = {
            key: row[key]
            for key in (
                "file_sha",
                "repo_full_name",
                "path",
                "location_class",
                "dedup_primary",
            )
        }
        occurrences.append({**occurrence, **path_history(row)})
    if Counter(r["file_sha"] for r in occurrences) != {
        g["file_sha"]: g["occurrence_count"] for g in groups
    }:
        raise ValueError("Occurrence counts do not reconcile to blob groups")
    for group in groups:
        group["additional_occurrences"] = group["occurrence_count"] - 1
        group["exact_duplicate_group"] = int(group["occurrence_count"] > 1)
    return features, occurrences, groups


def generate(database, output, limit):
    validate_database(database)
    with closing(open_database(database)) as db:
        features, occurrences, groups = measure(db, limit)
    output.mkdir(parents=True, exist_ok=True)
    for name, rows in (
        ("blob_predictors", features),
        ("occurrence_history", occurrences),
        ("reuse_outcomes", groups),
    ):
        write_csv(output / f"{name}.csv", rows, list(rows[0]))

    strata = {}
    for row in occurrences:
        key = (row["location_class"], row["dedup_primary"])
        strata.setdefault(key, Counter())[row["history_status"]] += 1
    coverage = [
        {
            "location_class": loc,
            "representative": rep,
            "status": status,
            "n": count,
            "stratum_total": sum(counts.values()),
        }
        for (loc, rep), counts in sorted(strata.items())
        for status, count in sorted(counts.items())
    ]
    write_csv(output / "history_coverage.csv", coverage, list(coverage[0]))
    duplicated = sum(
        g["occurrence_count"] for g in groups if g["exact_duplicate_group"]
    )
    representatives = [r for r in occurrences if r["dedup_primary"] == 1]
    summary = {
        "revision": REVISION,
        "database_sha256": DATABASE_SHA256,
        "blob_limit": None if limit == -1 else limit,
        "blobs": len(features),
        "occurrences": len(occurrences),
        "duplicate_groups": sum(g["exact_duplicate_group"] for g in groups),
        "duplicated_occurrences": duplicated,
        "exact_duplicate_occurrence_share": duplicated / len(occurrences),
        "representative_history_coverage": describe(
            representatives, "collected_path_touches"
        ),
        "cross_repository_groups": sum(g["repository_count"] > 1 for g in groups),
        "history_status": dict(Counter(r["history_status"] for r in occurrences)),
        "descriptive_statistics": {
            col: describe(rows, col)
            for rows, columns in (
                (
                    features,
                    ("bytes", "physical_lines", "nonblank_lines", "frontmatter_valid"),
                ),
                (groups, ("occurrence_count", "repository_count")),
                (
                    occurrences,
                    (
                        "approx_path_age_days",
                        "collected_path_touches",
                        "path_touches_endpoints_by_discovery",
                    ),
                ),
            )
            for col in columns
        },
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )
    with rc_context({"svg.hashsalt": "gitskills-traditional"}):
        for column, title, rows, unit in (
            ("bytes", "Whole-file size", features, "distinct blobs"),
            ("occurrence_count", "Exact reuse group size", groups, "distinct blobs"),
            (
                "approx_path_age_days",
                "Approximate current-path age",
                occurrences,
                "occurrences",
            ),
            (
                "collected_path_touches",
                "Collected current-path commits",
                occurrences,
                "occurrences",
            ),
        ):
            values = sorted(r[column] for r in rows if r[column] is not None)
            figure, axis = chart(
                title, f"GitSkills sample · {len(values):,} of {len(rows):,} {unit}"
            )
            if values:
                axis.step(
                    [values[0], *values],
                    [100 * i / len(values) for i in range(len(values) + 1)],
                    where="post",
                    color=TEAL,
                )
            axis.set_xscale("symlog", linthresh=1)
            axis.set_xlabel(column.replace("_", " ").capitalize())
            axis.set_ylabel("Cumulative %")
            axis.set_ylim(0, 105)
            axis.grid(axis="y", alpha=0.25)
            save(
                output,
                column,
                figure,
                "Eligible rows only · symmetric log scale preserves zero",
            )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data") / DATABASE)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--limit-blobs", type=int)
    args = parser.parse_args()
    if args.limit_blobs is not None and args.limit_blobs < 1:
        parser.error("--limit-blobs must be positive")
    generate(
        args.database,
        args.output_dir,
        -1 if args.limit_blobs is None else args.limit_blobs,
    )


if __name__ == "__main__":
    main()
