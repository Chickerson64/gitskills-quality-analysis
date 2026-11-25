import csv
import hashlib
import io
import json
import sqlite3
from contextlib import closing
from zipfile import ZipFile

import pytest

from gitskills_quality import sample
from gitskills_quality.basic_metrics import (
    CSV_FIELDS,
    compute_skill_metrics,
    write_outputs,
)
from gitskills_quality.explore import language_input, profile


@pytest.fixture
def database(tmp_path):
    path = tmp_path / sample.DATABASE
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE repos (
                full_name TEXT PRIMARY KEY, owner, stars, forks, created_at, pushed_at,
                language, is_fork, license
            );
            CREATE TABLE artifacts (
                repo_full_name, path, file_sha, dedup_primary, content, body_chars,
                filename, frontmatter_valid, location_class, history_fetched,
                first_commit_at, last_commit_at, commit_count, discovered_at, description,
                PRIMARY KEY (repo_full_name, path)
            );
            CREATE TABLE artifact_siblings (
                repo_full_name, artifact_path, entry_name, content, content_fetched,
                PRIMARY KEY (repo_full_name, artifact_path, entry_name)
            );
            CREATE TABLE mining_runs (run_id INTEGER PRIMARY KEY, started_at, finished_at);
            INSERT INTO repos VALUES ('o/a', 'o', 0, 0, NULL, NULL, 'Python', 0, ' ');
            INSERT INTO repos VALUES ('o/b', 'o', 1, 0, NULL, NULL, NULL, 0, NULL);
            INSERT INTO mining_runs VALUES (1, '2026-07-09T08:00:00Z', '2026-07-10T00:00:00Z');
            INSERT INTO artifact_siblings VALUES ('o/a', 'same/SKILL.md', 'one', 'x', 1);
            INSERT INTO artifact_siblings VALUES ('o/b', 'same/SKILL.md', 'two', NULL, 1);
            INSERT INTO artifact_siblings VALUES ('o/a', 'missing', 'three', NULL, 0);
        """)
        text, other = "ñ\0\nnext", "independent"
        shas = [
            hashlib.sha1(
                f"blob {len(value.encode())}\0".encode() + value.encode()
            ).hexdigest()
            for value in (text, other)
        ]
        db.executemany(
            "INSERT INTO artifacts VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    "o/a",
                    "same/SKILL.md",
                    shas[0],
                    1,
                    text,
                    7,
                    "SKILL.md",
                    1,
                    "canonical",
                    1,
                    "2026-07-09T03:00:00-04:00",
                    "2026-07-09T09:00:00Z",
                    2,
                    "2026-07-09T08:00:00Z",
                    "\t",
                ),
                (
                    "o/b",
                    "same/SKILL.md",
                    shas[0],
                    0,
                    text,
                    7,
                    "SKILL.md",
                    1,
                    "other",
                    0,
                    None,
                    None,
                    None,
                    "2026-07-09T08:00:00Z",
                    None,
                ),
                (
                    "o/b",
                    "case/skill.md",
                    shas[1],
                    1,
                    other,
                    11,
                    "skill.md",
                    0,
                    "other",
                    1,
                    "bad date",
                    "2026-07-09T09:00:00Z",
                    2,
                    None,
                    "description",
                ),
            ],
        )
        db.commit()
    return path


def test_profile_preserves_distinct_units_and_uses_compound_join(database):
    with closing(sample.open_database(database)) as db:
        result, schema, missing, copies, spread, lengths, _ = profile(db)

    assert sorted(copies) == [1, 2]
    assert sorted(spread) == [1, 2]
    assert result["copy_groups"]["grouped_occurrences"] == 3
    assert result["copy_groups"]["groups_without_one_representative"] == 0
    assert result["occurrence_relationships"]["sibling_orphans"] == 1
    assert result["occurrence_relationships"]["siblings_on_nonrepresentatives"] == 1
    assert result["occurrence_relationships"]["discovery_equals_run_start"] == 2
    assert result["content_audit"]["nonrepresentatives_with_content"] == 1
    assert result["content_audit"]["stored_content_blob_sha_mismatches"] == 0
    assert result["content_audit"]["stored_text_with_nul"] == 2
    assert sorted(lengths["bytes_utf8"]) == [8, 11]
    assert sorted(lengths["physical_lines"]) == [1, 2]
    assert result["history"]["usable_rows"] == 1
    assert result["history"]["chronology"]["first_after_discovery"] == 0
    assert result["history"]["chronology"]["last_after_discovery"] == 1
    assert result["history"]["timestamps"]["first_commit_at"]["invalid"] == 1
    keys = schema["tables"]["artifacts"]["columns"]
    assert {column["name"]: column["pk"] for column in keys if column["pk"]} == {
        "repo_full_name": 1,
        "path": 2,
    }
    licenses = next(row for row in missing if row["field"] == "license")
    assert (licenses["n"], licenses["null"], licenses["blank_text"]) == (2, 1, 1)


def test_basic_metrics_export_one_row_per_hash_without_text(database, tmp_path):
    with closing(sample.open_database(database)) as db:
        rows = compute_skill_metrics(db)

    by_hash = {row["file_sha"]: row for row in rows}
    assert len(rows) == 2
    assert sorted(row["copy_count"] for row in rows) == [1, 2]
    copied = next(row for row in rows if row["copy_count"] == 2)
    assert copied["file_bytes"] == 8
    assert copied["characters"] == 7
    assert copied["physical_lines"] == 2
    assert copied["nonblank_lines"] == 2
    assert copied["body_chars"] == 7
    assert copied["additional_occurrences"] == 1
    assert copied["repository_count"] == 2

    csv_path, metadata_path = write_outputs(tmp_path, rows, sample.DATABASE_SHA256)
    with csv_path.open(encoding="utf-8", newline="") as stream:
        exported = list(csv.DictReader(stream))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))

    assert tuple(exported[0]) == CSV_FIELDS
    assert {row["file_sha"] for row in exported} == set(by_hash)
    assert "content" not in exported[0]
    assert metadata["row_count"] == 2
    assert metadata["raw_skill_text_included"] is False
    assert metadata["database_sha256"] == sample.DATABASE_SHA256


def test_basic_metrics_reject_content_that_does_not_match_its_hash(database):
    with closing(sqlite3.connect(database)) as db:
        db.execute(
            "UPDATE artifacts SET content = 'changed' WHERE dedup_primary = 1 "
            "AND repo_full_name = 'o/a'"
        )
        db.commit()
    with closing(sample.open_database(database)) as db:
        with pytest.raises(ValueError, match="does not match hash"):
            compute_skill_metrics(db)


def test_acquire_validates_download_and_rejects_corruption(
    database, tmp_path, monkeypatch
):
    archive_bytes = io.BytesIO()
    with ZipFile(archive_bytes, "w") as archive:
        archive.write(database, sample.DATABASE)
    database_bytes, zipped = database.read_bytes(), archive_bytes.getvalue()
    database_hash = hashlib.sha256(database_bytes).hexdigest()
    archive_hash = hashlib.sha256(zipped).hexdigest()
    monkeypatch.setattr(sample, "DATABASE_BYTES", len(database_bytes))
    monkeypatch.setattr(sample, "DATABASE_SHA256", database_hash)
    monkeypatch.setattr(sample, "ARCHIVE_BYTES", len(zipped))
    monkeypatch.setattr(sample, "ARCHIVE_SHA256", archive_hash)
    monkeypatch.setattr(sample, "urlopen", lambda url, timeout: io.BytesIO(zipped))
    target = tmp_path / "target"

    assert sample.acquire(target) == (archive_hash, database_hash)
    assert sample.acquire(target, validate_only=True) == (archive_hash, database_hash)
    (target / sample.DATABASE).write_bytes(b"x" + database_bytes[1:])
    with pytest.raises(ValueError, match="SHA-256"):
        sample.acquire(target, validate_only=True)

    with pytest.raises(ValueError, match="exceeds"):
        monkeypatch.setattr(
            sample, "urlopen", lambda url, timeout: io.BytesIO(zipped + b"x")
        )
        sample.acquire(tmp_path / "oversize")
    assert not (tmp_path / "oversize" / sample.ARCHIVE).exists()


def test_extract_rejects_wrong_zip_member(tmp_path):
    zipped = tmp_path / "bad.zip"
    target = tmp_path / sample.DATABASE
    with ZipFile(zipped, "w") as archive:
        archive.writestr("../outside.db", b"abc")
    with pytest.raises(ValueError, match="expected database"):
        sample.extract_database(zipped, target, 3)
    assert not target.exists()


def test_language_input_skips_frontmatter_and_fenced_code():
    assert (
        " ".join(
            language_input(
                "---\nname: example\n---\nHello here\n````sh\nprivate\n```\nstill private\n"
                "````\n    indented\nMore `private` prose"
            ).split()
        )
        == "Hello here More prose"
    )
