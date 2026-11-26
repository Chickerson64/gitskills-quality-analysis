import hashlib
import sqlite3

import pytest

from gitskills_quality.traditional import content_metrics, measure, path_history


def sha(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def test_exact_size_and_integrity():
    raw = "é\r\n \n\0x".encode()
    assert content_metrics(raw, sha(raw)) == {
        "bytes": 8,
        "physical_lines": 3,
        "nonblank_lines": 2,
    }
    with pytest.raises(ValueError, match="does not match"):
        content_metrics(raw, "0" * 40)


@pytest.mark.parametrize(
    ("fetched", "discovery", "status", "age", "count", "screened"),
    [
        (0, "2026-07-03", "not_collected", None, None, None),
        (1, "2026-07-01", "first_after_discovery", None, 2, None),
        (1, "2026-07-02", "last_after_discovery", 0, 2, None),
        (1, "2026-07-03", "endpoints_by_discovery", 1, 2, 2),
    ],
)
def test_history(fetched, discovery, status, age, count, screened):
    row = {
        "history_fetched": fetched,
        "first_commit_at": "2026-07-02T00:00:00Z",
        "last_commit_at": "2026-07-03T00:00:00Z",
        "discovered_at": discovery + "T00:00:00Z",
        "commit_count": 2,
    }
    assert path_history(row) == {
        "history_status": status,
        "approx_path_age_days": age,
        "collected_path_touches": count,
        "path_touches_endpoints_by_discovery": screened,
    }


def test_blob_limit_keeps_all_occurrences_and_separates_outcomes():
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.execute("""
            CREATE TABLE artifacts (
                file_sha, repo_full_name, path, dedup_primary, content, frontmatter_valid,
                location_class, history_fetched, first_commit_at, last_commit_at,
                commit_count, discovered_at, PRIMARY KEY (repo_full_name, path)
            )
        """)
        blobs = sorted((sha(raw), raw) for raw in (b"A", b"B"))
        blob, raw = blobs[0]
        db.executemany(
            "INSERT INTO artifacts VALUES (?, ?, ?, ?, ?, 1, 'other', 0, NULL, NULL, NULL, NULL)",
            [
                (blob, "a", "1", 1, raw),
                (blob, "a", "2", 0, None),
                (blob, "b", "1", 0, None),
                (blobs[1][0], "b", "2", 1, blobs[1][1]),
            ],
        )
        features, occurrences, outcomes = measure(db, 1)
        assert features == [
            {
                "file_sha": blob,
                "bytes": 1,
                "physical_lines": 1,
                "nonblank_lines": 1,
                "frontmatter_valid": 1,
            }
        ]
        assert len(occurrences) == 3
        assert all(
            row["file_sha"] == blob and row["collected_path_touches"] is None
            for row in occurrences
        )
        assert outcomes == [
            {
                "file_sha": blob,
                "occurrence_count": 3,
                "repository_count": 2,
                "additional_occurrences": 2,
                "exact_duplicate_group": 1,
            }
        ]
