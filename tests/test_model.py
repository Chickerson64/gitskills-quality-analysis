import csv
import json

from gitskills_quality.model import generate


def write_rows(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def test_model_compares_two_targets_with_baseline(tmp_path):
    skills_path = tmp_path / "skill_metrics.csv"
    rows = []
    for index in range(50):
        count = index % 8 + 1
        rows.append(
            {
                "file_sha": f"{index:040x}",
                "file_bytes": index * 100 + 10,
                "characters": index * 90 + 5,
                "physical_lines": index + 1,
                "nonblank_lines": index,
                "body_chars": index * 80,
                "copy_count": count,
                "additional_occurrences": count - 1,
                "repository_count": min(count, index % 5 + 1),
            }
        )
    write_rows(skills_path, list(rows[0]), rows)

    jev_path = tmp_path / "jev_metrics.csv"
    jev_rows = [
        {
            "file_sha": row["file_sha"],
            "inferred_language": "en",
            "activation_clarity_score_0_1": 0.5,
            "instruction_actionability_score_0_1": 0.6,
            "prose_readability_score_0_1": 0.7,
        }
        for row in rows
    ]
    write_rows(jev_path, list(jev_rows[0]), jev_rows)

    quality_path = tmp_path / "jev_quality_metrics.csv"
    quality_features = (
        "failure_recovery_score_0_1",
        "safety_boundaries_score_0_1",
        "state_repeatability_score_0_1",
        "navigability_score_0_1",
        "cohesion_score_0_1",
        "modularity_composability_score_0_1",
    )
    quality_rows = [
        {
            "file_sha": row["file_sha"],
            "inferred_language": "en",
            **{feature: 0.75 for feature in quality_features},
        }
        for row in rows
    ]
    write_rows(quality_path, list(quality_rows[0]), quality_rows)

    report_path, predictions_path, report = generate(
        skills_path,
        tmp_path / "model",
        jev_path=jev_path,
        jev_quality_path=quality_path,
    )
    repeat_report_path, repeat_predictions_path, _ = generate(
        skills_path,
        tmp_path / "model-repeat",
        jev_path=jev_path,
        jev_quality_path=quality_path,
    )

    assert report_path.is_file()
    assert report_path.read_bytes() == repeat_report_path.read_bytes()
    assert predictions_path.read_bytes() == repeat_predictions_path.read_bytes()
    assert report["eligible_hashes"] == 50
    assert report["split"]["training_hashes"] + report["split"]["test_hashes"] == 50
    assert report["features"]["numeric"][-9:] == [
        "activation_clarity_score_0_1",
        "instruction_actionability_score_0_1",
        "prose_readability_score_0_1",
        *quality_features,
    ]
    assert report["features"]["categorical"] == ["inferred_language"]
    assert set(report["features"]["numeric"]).isdisjoint(
        {"copy_count", "repository_count", "additional_occurrences"}
    )
    assert set(report["targets"]) == {"copy_count", "repository_count"}
    for outcome in report["targets"].values():
        assert set(outcome["baseline"]) == {"mae", "rmse", "r2"}
        assert set(outcome["random_forest"]) == {"mae", "rmse", "r2"}

    with predictions_path.open(encoding="utf-8", newline="") as stream:
        predictions = list(csv.DictReader(stream))
    assert len(predictions) == report["split"]["test_hashes"] * 2
    assert {row["target"] for row in predictions} == {
        "copy_count",
        "repository_count",
    }
    assert "content" not in json.loads(report_path.read_text())["inputs"]
