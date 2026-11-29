import csv
import json
import sys
from pathlib import Path

from gitskills_quality.stars_regression import FEATURE_GROUPS, generate

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_popularity_regression import _fixture_rows, make_database, write_rows


def test_generate_stars_regression(tmp_path, monkeypatch):
    (
        skill_rows,
        traditional_rows,
        jev_rows,
        quality_rows,
        artifact_rows,
        repo_rows,
    ) = _fixture_rows(n=200)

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

    assert report["inputs"]["eligible_repositories"] == 50
    assert report["split"]["shared_repositories"] == 0
    assert set(report["feature_groups"]) == set(FEATURE_GROUPS)
    assert "stars" not in report["feature_groups"]["D"]["numeric"]
    assert "forks" not in report["feature_groups"]["D"]["numeric"]
    assert "shared_skill_hashes" in report
    assert report["previous_experiments_unchanged"] is True

    with (output_dir / "results.csv").open(encoding="utf-8", newline="") as stream:
        results = list(csv.DictReader(stream))
    assert len(results) == len(FEATURE_GROUPS) * 2 * 5
    for row in results:
        assert {"mae", "rmse", "r2"} <= set(row)

    assert (output_dir / "correlations.csv").is_file()
    assert (output_dir / "permutation_importance.csv").is_file()
    assert (output_dir / "overlap_stats.json").is_file()
    assert (output_dir / "figures" / "model_comparison_raw.png").is_file()
    assert (output_dir / "figures" / "correlation_heatmap.png").is_file()
    assert (output_dir / "report.json").is_file()
    assert "content" not in json.loads((output_dir / "report.json").read_text())
