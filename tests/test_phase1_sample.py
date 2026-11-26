import csv
import hashlib
import io
import json
import sqlite3
from contextlib import closing
from urllib.error import HTTPError
from zipfile import ZipFile

import pytest

from gitskills_quality import jev_metrics, sample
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


def test_jev_selects_deterministic_sample_from_full_hash_set(database):
    with closing(sample.open_database(database)) as db:
        representatives = {
            row["file_sha"]: row["content"]
            for row in db.execute(
                "SELECT file_sha, content FROM artifacts WHERE dedup_primary = 1"
            )
        }
        all_skills = jev_metrics.select_skills(db, limit=None, seed=17)
        first_sample = jev_metrics.select_skills(db, limit=1, seed=17)
        repeated_sample = jev_metrics.select_skills(db, limit=1, seed=17)

    assert [skill["file_sha"] for skill in all_skills] == sorted(representatives)
    assert all(
        skill["text"] == representatives[skill["file_sha"]]
        for skill in all_skills
    )
    assert first_sample == repeated_sample
    assert len(first_sample) == 1
    assert first_sample[0]["file_sha"] in representatives
    assert first_sample[0]["inferred_language"] == "unknown_short"


def test_jev_payload_and_response_use_normalized_rubric_scores():
    payload = jev_metrics.request_payload("skill text")
    assert payload["model"] == "typesafe/jev-1.13"
    assert payload["state"] == "skill text"
    assert set(payload["questions"]) == set(jev_metrics.RUBRICS)
    assert all(
        question["type"] == "score" for question in payload["questions"].values()
    )

    answers = {
        name: {
            "type": "score",
            "score": 2,
            "confidence": 0.8,
            "probabilities": {"0": 0, "1": 0, "2": 1, "3": 0, "4": 0},
        }
        for name in jev_metrics.RUBRICS
    }
    result = jev_metrics.parse_result(
        "a" * 40,
        "en",
        {
            "model": "typesafe/jev-1.13",
            "answers": answers,
            "usage": {"input_tokens": 50, "output_tokens": 20},
            "task_id": "task-1",
            "consumed": "0.001",
        },
    )

    assert set(result) == set(jev_metrics.CSV_FIELDS)
    assert result["activation_clarity_score_0_1"] == 0.5
    assert result["activation_clarity_position_0_4"] == 2
    assert result["activation_clarity_confidence"] == 0.8
    assert result["request_id"] == "task-1"
    assert result["provider"] is None
    assert result["cost"] == "0.001"


def test_jev_request_uses_defapi_and_parses_typed_reply(monkeypatch):
    answers = {
        name: {
            "type": "score",
            "score": 2,
            "confidence": 0.8,
            "probabilities": {"0": 0, "1": 0, "2": 1, "3": 0, "4": 0},
        }
        for name in jev_metrics.RUBRICS
    }
    reply = {
        "model": "typesafe/jev-1.13",
        "answers": answers,
        "usage": {"input_tokens": 50, "output_tokens": 20},
        "task_id": "task-2",
    }
    requests = []

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        return io.BytesIO(json.dumps(reply).encode("utf-8"))

    monkeypatch.setattr(jev_metrics, "urlopen", fake_urlopen)
    result = jev_metrics.call_jev("skill text", "test-key")

    request, timeout = requests[0]
    assert request.full_url == "https://api.defapi.org/api/v1/decisions"
    assert request.get_header("Authorization") == "Bearer test-key"
    assert request.get_header("Accept") == "application/json"
    assert timeout == jev_metrics.REQUEST_TIMEOUT
    assert json.loads(request.data)["state"] == "skill text"
    assert result["task_id"] == "task-2"


def test_jev_request_surfaces_defapi_error_message(monkeypatch):
    def fake_urlopen(request, timeout):
        raise HTTPError(
            jev_metrics.API_URL,
            401,
            "Unauthorized",
            None,
            io.BytesIO(b'{"error":{"message":"Invalid API key"}}'),
        )

    monkeypatch.setattr(jev_metrics, "urlopen", fake_urlopen)
    with pytest.raises(
        RuntimeError, match="Defapi returned HTTP 401:.*Invalid API key"
    ):
        jev_metrics.call_jev("skill text", "test-key")


def test_jev_resume_upgrades_header_only_legacy_csv(tmp_path):
    csv_path = tmp_path / "jev_metrics.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        csv.DictWriter(
            stream, fieldnames=jev_metrics.LEGACY_CSV_FIELDS
        ).writeheader()

    assert jev_metrics.read_completed(csv_path, set()) == set()

    with csv_path.open(encoding="utf-8", newline="") as stream:
        assert tuple(csv.DictReader(stream).fieldnames) == jev_metrics.CSV_FIELDS


def test_jev_resume_rejects_nonempty_legacy_csv(tmp_path):
    csv_path = tmp_path / "jev_metrics.csv"
    with csv_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=jev_metrics.LEGACY_CSV_FIELDS
        )
        writer.writeheader()
        writer.writerow(
            {field: "legacy" for field in jev_metrics.LEGACY_CSV_FIELDS}
        )

    with pytest.raises(ValueError, match="legacy rows"):
        jev_metrics.read_completed(csv_path, set())


def test_jev_run_persists_results_without_saving_skill_text(tmp_path, monkeypatch):
    answers = {
        name: {
            "type": "score",
            "score": 2,
            "confidence": 0.8,
            "probabilities": {"0": 0, "1": 0, "2": 1, "3": 0, "4": 0},
        }
        for name in jev_metrics.RUBRICS
    }
    response = {
        "model": "typesafe/jev-1.13",
        "answers": answers,
        "usage": {"input_tokens": 50, "output_tokens": 20},
        "task_id": "task-3",
    }
    calls = []

    def fake_call(text, api_key):
        calls.append(text)
        return response

    monkeypatch.setattr(jev_metrics, "call_jev", fake_call)
    output_dir = tmp_path / "jev"
    skills = [
        {
            "file_sha": "b" * 40,
            "inferred_language": "en",
            "text": "not for output",
        }
    ]
    configuration = {"selected_count": 1, "rubric_version": jev_metrics.RUBRIC_VERSION}

    csv_path, metadata_path = jev_metrics.run_batch(
        output_dir, skills, configuration, "test-key"
    )
    csv_text = csv_path.read_text(encoding="utf-8")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert "not for output" not in csv_text
    assert metadata["status"] == "complete"
    assert metadata["completed_count"] == 1
    assert calls == ["not for output"]

    jev_metrics.run_batch(
        output_dir, skills, configuration, "test-key", resume=True
    )
    assert calls == ["not for output"]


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
