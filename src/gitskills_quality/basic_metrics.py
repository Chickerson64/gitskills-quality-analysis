"""Export basic content-level size and copy metrics for the pinned sample."""

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from gitskills_quality.sample import (
    DATABASE,
    DATABASE_SHA256,
    REVISION,
    open_database,
    validate_database,
)

CSV_FIELDS = (
    "file_sha",
    "file_bytes",
    "characters",
    "physical_lines",
    "nonblank_lines",
    "body_chars",
    "copy_count",
    "additional_occurrences",
    "repository_count",
)


def compute_skill_metrics(db):
    rows = []
    query = """
        WITH copy_groups AS (
            SELECT file_sha, COUNT(*) AS copy_count,
                   COUNT(DISTINCT repo_full_name) AS repository_count,
                   SUM(CASE WHEN dedup_primary = 1 THEN 1 ELSE 0 END)
                       AS representative_count
            FROM artifacts
            GROUP BY file_sha
        )
        SELECT copy_groups.file_sha, copy_groups.copy_count,
               copy_groups.repository_count, copy_groups.representative_count,
               CAST(artifacts.content AS BLOB) AS content,
               artifacts.body_chars
        FROM copy_groups
        LEFT JOIN artifacts
          ON artifacts.file_sha = copy_groups.file_sha
         AND artifacts.dedup_primary = 1
        ORDER BY copy_groups.file_sha
    """
    for row in db.execute(query):
        file_sha = row["file_sha"]
        if not isinstance(file_sha, str) or not re.fullmatch(r"[0-9a-f]{40}", file_sha):
            raise ValueError("An artifact has a missing or malformed Git blob hash")
        if row["representative_count"] != 1:
            raise ValueError(f"{file_sha}: expected exactly one content representative")
        content = row["content"]
        if content is None:
            raise ValueError(f"{file_sha}: representative is missing content")
        observed_sha = hashlib.sha1(
            f"blob {len(content)}\0".encode("ascii") + content
        ).hexdigest()
        if observed_sha != file_sha:
            raise ValueError(f"{file_sha}: representative content does not match hash")
        try:
            text = content.decode("utf-8")
        except UnicodeDecodeError as error:
            raise ValueError(
                f"{file_sha}: representative content is not UTF-8"
            ) from error

        physical_lines = text.count("\n") + bool(text and not text.endswith("\n"))
        rows.append(
            {
                "file_sha": file_sha,
                "file_bytes": len(content),
                "characters": len(text),
                "physical_lines": physical_lines,
                "nonblank_lines": sum(
                    bool(line.strip()) for line in text.split("\n")
                ),
                "body_chars": row["body_chars"],
                "copy_count": row["copy_count"],
                "additional_occurrences": row["copy_count"] - 1,
                "repository_count": row["repository_count"],
            }
        )
    return rows


def write_outputs(output_dir, rows, database_sha256):
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "skill_metrics.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    metadata = {
        "revision": REVISION,
        "database_sha256": database_sha256,
        "unit": "one row per distinct file_sha",
        "row_count": len(rows),
        "definitions": {
            "file_bytes": "UTF-8 bytes in the complete representative document",
            "characters": "Unicode code points in the complete representative document",
            "physical_lines": (
                "newline-delimited lines; count a final unterminated line"
            ),
            "nonblank_lines": (
                "newline-delimited lines containing non-whitespace characters"
            ),
            "body_chars": "upstream parser's body character count, when available",
            "copy_count": (
                "repository-path occurrences for the hash, including the representative"
            ),
            "additional_occurrences": (
                "copy_count minus one; does not identify an originating copy"
            ),
            "repository_count": "distinct repositories containing the hash",
        },
        "raw_skill_text_included": False,
    }
    metadata_path = output_dir / "skill_metrics_metadata.json"
    metadata_path.write_text(
        json.dumps(metadata, indent=2) + "\n", encoding="utf-8"
    )
    return csv_path, metadata_path


def generate(database, output_dir):
    database_sha256 = validate_database(database)
    with closing(open_database(database)) as db:
        rows = compute_skill_metrics(db)
    return write_outputs(output_dir, rows, database_sha256)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=Path("data") / DATABASE)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/phase1"))
    args = parser.parse_args()
    try:
        csv_path, metadata_path = generate(args.database, args.output_dir)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"Exported {metadata_path.name} and {csv_path.name} for revision {REVISION}"
    )


if __name__ == "__main__":
    main()
