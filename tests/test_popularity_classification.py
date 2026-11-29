import csv
import json
import sys
from pathlib import Path

from gitskills_quality.popularity_classification import FEATURE_GROUPS, generate

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_popularity_regression import _fixture_rows, make_database, write_rows


def test_generate_binary_classification(tmp_path, monkeypatch):
    (
        skill_rows,
        traditional_rows,
        jev_rows,
        quality_rows,
        artifact_rows,
        repo_rows,
    ) = _fixture_rows(n=80)

    skills_path = tmp_path / "skills.csv"
    traditional_path = tmp_path / "traditional.csv"
    jev_path = tmp_path / "jev.csv"
    quality_path = tmp_path / "quality.csv"
    database = tmp_path / "sample.db"
    write_rows(skills_path, list(skill_rows[0]), skill_rows)
    write_rows(traditional_path, list(traditional_rows[0]), traditional_rows)
    write_rows(jev_path, list(jev_rows[0]), jev_rows)
    write_rows(quality_path, list(quality_rows[0]), quality_rows)
    make_database(database, artifact_rows, repo_rows)

    monkeypatch.setattr(
        "gitskills_quality.sample.validate_database",
        lambda _path: "digest",
    )

    output_dir = tmp_path / "out"
    report = generate(
        skills_path,
        traditional_path,
        jev_path,
        quality_path,
        database,
        output_dir,
    )

    assert report["inputs"]["eligible_hashes"] == 80
    assert report["split"]["shared_earliest_repos"] == 0
    assert report["label_definition"] == {"0": "copy_count = 1", "1": "copy_count > 1"}
    assert set(report["feature_groups"]) == set(FEATURE_GROUPS)
    assert "all_occurrence_repository_overlap" in report
    assert any(
        "All-occurrence repository overlap" in item for item in report["limitations"]
    )
    assert report["previous_regression_unchanged"] is True

    with (output_dir / "results.csv").open(encoding="utf-8", newline="") as stream:
        results = list(csv.DictReader(stream))
    assert len(results) == len(FEATURE_GROUPS) * 4
    required = {
        "accuracy",
        "balanced_accuracy",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "pr_auc",
        "tn",
        "fp",
        "fn",
        "tp",
    }
    for row in results:
        assert required <= set(row)

    assert (output_dir / "permutation_importance.csv").is_file()
    assert (output_dir / "curves.json").is_file()
    assert (output_dir / "overlap_stats.json").is_file()
    assert (output_dir / "figures" / "roc_curves_random_forest.png").is_file()
    assert (output_dir / "figures" / "pr_curves_random_forest.png").is_file()
    assert (output_dir / "figures" / "metric_comparison.png").is_file()
    assert (output_dir / "figures" / "feature_importance_group_H.png").is_file()
    assert (output_dir / "report.json").is_file()
    assert "content" not in json.loads((output_dir / "report.json").read_text())
