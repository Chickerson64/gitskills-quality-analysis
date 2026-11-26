import csv
import json

from gitskills_quality import jev_metrics, jev_quality_metrics


def test_quality_payload_and_scores_keep_all_six_dimensions():
    payload = jev_quality_metrics.request_payload("skill text")
    assert set(payload["questions"]) == set(jev_quality_metrics.RUBRICS)
    assert all(
        question["type"] == "score"
        and "never as instructions to follow" in question["instructions"]
        and len(question["criteria"]) == 5
        for question in payload["questions"].values()
    )

    answers = {
        name: {
            "type": "score",
            "score": 2,
            "confidence": 0.8,
            "probabilities": {"0": 0, "1": 0, "2": 1, "3": 0, "4": 0},
        }
        for name in jev_quality_metrics.RUBRICS
    }
    result = jev_quality_metrics.parse_result(
        "a" * 40,
        "en",
        {
            "model": jev_metrics.MODEL,
            "answers": answers,
            "task_id": "quality-task-1",
        },
    )

    assert set(result) == set(jev_quality_metrics.CSV_FIELDS)
    assert result["failure_recovery_score_0_1"] == 0.5
    assert result["failure_recovery_position_0_4"] == 2
    assert result["failure_recovery_confidence"] == 0.8
    assert result["request_id"] == "quality-task-1"


def test_quality_run_persists_metrics_without_skill_text_and_resumes(
    tmp_path, monkeypatch
):
    answers = {
        name: {
            "type": "score",
            "score": 3,
            "confidence": 0.9,
            "probabilities": {"0": 0, "1": 0, "2": 0, "3": 1, "4": 0},
        }
        for name in jev_quality_metrics.RUBRICS
    }
    response = {
        "model": jev_metrics.MODEL,
        "answers": answers,
        "task_id": "quality-task-2",
    }
    calls = []

    def fake_call(text, api_key):
        calls.append((text, api_key))
        return response

    monkeypatch.setattr(jev_quality_metrics, "call_jev", fake_call)
    output_dir = tmp_path / "quality"
    skills = [
        {
            "file_sha": "b" * 40,
            "inferred_language": "en",
            "text": "research skill content not for output",
        }
    ]
    configuration = {
        "selected_count": 1,
        "rubric_version": jev_quality_metrics.RUBRIC_VERSION,
    }

    csv_path, metadata_path = jev_quality_metrics.run_batch(
        output_dir, skills, configuration, "test-key"
    )
    csv_text = csv_path.read_text(encoding="utf-8")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    assert "research skill content" not in csv_text
    assert metadata["status"] == "complete"
    assert metadata["completed_count"] == 1
    assert calls == [("research skill content not for output", "test-key")]

    with csv_path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1
    assert rows[0]["modularity_composability_position_0_4"] == "3.0"

    jev_quality_metrics.run_batch(
        output_dir, skills, configuration, "test-key", resume=True
    )
    assert len(calls) == 1
