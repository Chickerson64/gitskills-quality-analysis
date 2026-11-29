import csv
import sqlite3
from pathlib import Path

from gitskills_quality.popularity_regression import (
    FEATURE_GROUPS,
    build_analysis_frame,
    generate,
    load_earliest_repositories,
)


def write_rows(path, fieldnames, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def make_database(path: Path, artifact_rows: list[tuple], repo_rows: list[tuple]):
    connection = sqlite3.connect(path)
    connection.execute(
        """
        CREATE TABLE artifacts (
            repo_full_name TEXT,
            path TEXT,
            file_sha TEXT,
            discovered_at TEXT
        )
        """
    )
    connection.execute(
        """
        CREATE TABLE repos (
            full_name TEXT PRIMARY KEY,
            stars INTEGER,
            forks INTEGER,
            is_fork INTEGER,
            language TEXT,
            license TEXT,
            created_at TEXT,
            pushed_at TEXT
        )
        """
    )
    connection.executemany(
        "INSERT INTO artifacts VALUES (?, ?, ?, ?)",
        artifact_rows,
    )
    connection.executemany(
        "INSERT INTO repos VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        repo_rows,
    )
    connection.commit()
    connection.close()


def test_earliest_repository_tie_break(tmp_path, monkeypatch):
    database = tmp_path / "sample.db"
    make_database(
        database,
        [
            (
                "owner/later",
                "b/SKILL.md",
                "aa" * 20,
                "2026-07-10T12:00:00+00:00",
            ),
            (
                "owner/alpha",
                "a/SKILL.md",
                "aa" * 20,
                "2026-07-10T12:00:00+00:00",
            ),
            (
                "owner/early",
                "z/SKILL.md",
                "aa" * 20,
                "2026-07-09T12:00:00+00:00",
            ),
        ],
        [
            ("owner/later", 1, 1, 0, "Python", "MIT", "2025-01-01T00:00:00Z", None),
            ("owner/alpha", 2, 2, 0, "Python", "MIT", "2025-01-01T00:00:00Z", None),
            ("owner/early", 3, 3, 0, "Python", "MIT", "2025-01-01T00:00:00Z", None),
        ],
    )

    def fake_validate(_path):
        return "digest"

    monkeypatch.setattr(
        "gitskills_quality.popularity_regression.validate_database",
        fake_validate,
        raising=False,
    )
    monkeypatch.setattr(
        "gitskills_quality.sample.validate_database",
        fake_validate,
    )

    selected = load_earliest_repositories(database)
    assert selected["aa" * 20]["earliest_repo"] == "owner/early"

    # Same discovery time: repo_full_name then path.
    database_tie = tmp_path / "tie.db"
    make_database(
        database_tie,
        [
            (
                "owner/beta",
                "z/SKILL.md",
                "bb" * 20,
                "2026-07-10T12:00:00+00:00",
            ),
            (
                "owner/alpha",
                "b/SKILL.md",
                "bb" * 20,
                "2026-07-10T12:00:00+00:00",
            ),
            (
                "owner/alpha",
                "a/SKILL.md",
                "bb" * 20,
                "2026-07-10T12:00:00+00:00",
            ),
        ],
        [
            ("owner/beta", 1, 1, 0, "Python", "MIT", "2025-01-01T00:00:00Z", None),
            ("owner/alpha", 2, 2, 0, "Python", "MIT", "2025-01-01T00:00:00Z", None),
        ],
    )
    selected_tie = load_earliest_repositories(database_tie)
    assert selected_tie["bb" * 20]["earliest_repo"] == "owner/alpha"
    assert selected_tie["bb" * 20]["earliest_path"] == "a/SKILL.md"


def _fixture_rows(n=80):
    skill_rows = []
    traditional_rows = []
    jev_rows = []
    quality_rows = []
    artifact_rows = []
    repo_rows = []
    quality_features = (
        "failure_recovery_score_0_1",
        "safety_boundaries_score_0_1",
        "state_repeatability_score_0_1",
        "navigability_score_0_1",
        "cohesion_score_0_1",
        "modularity_composability_score_0_1",
    )
    for index in range(n):
        file_sha = f"{index:040x}"
        copy_count = (index % 9) + 1
        repo = f"owner/repo-{index // 4}"
        skill_rows.append(
            {
                "file_sha": file_sha,
                "file_bytes": 100 + index,
                "characters": 90 + index,
                "physical_lines": 10 + index,
                "nonblank_lines": 8 + index,
                "body_chars": 80 + index,
                "copy_count": copy_count,
                "additional_occurrences": copy_count - 1,
                "repository_count": min(copy_count, 3),
            }
        )
        traditional_rows.append(
            {
                "file_sha": file_sha,
                "bytes": 100 + index,
                "physical_lines": 10 + index,
                "nonblank_lines": 8 + index,
                "frontmatter_valid": index % 2,
            }
        )
        jev_rows.append(
            {
                "file_sha": file_sha,
                "inferred_language": "en" if index % 2 == 0 else "unknown",
                "activation_clarity_score_0_1": 0.1 * (index % 5),
                "instruction_actionability_score_0_1": 0.2,
                "prose_readability_score_0_1": 0.3,
            }
        )
        quality_rows.append(
            {
                "file_sha": file_sha,
                "inferred_language": jev_rows[-1]["inferred_language"],
                **{feature: 0.5 for feature in quality_features},
            }
        )
        artifact_rows.append(
            (
                repo,
                f"skills/s{index}/SKILL.md",
                file_sha,
                f"2026-07-{(index % 20) + 1:02d}T12:00:00+00:00",
            )
        )
        if index % 4 == 0:
            repo_rows.append(
                (
                    repo,
                    index * 3,
                    index,
                    0,
                    "Python" if index % 2 == 0 else "TypeScript",
                    "MIT",
                    "2025-01-01T00:00:00Z",
                    "2026-06-01T00:00:00Z",
                )
            )
    return (
        skill_rows,
        traditional_rows,
        jev_rows,
        quality_rows,
        artifact_rows,
        repo_rows,
    )


def test_generate_grouped_split_and_outputs(tmp_path, monkeypatch):
    (
        skill_rows,
        traditional_rows,
        jev_rows,
        quality_rows,
        artifact_rows,
        repo_rows,
    ) = _fixture_rows()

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
    assert report["split"]["training_hashes"] + report["split"]["test_hashes"] == 80
    assert set(report["feature_groups"]) == set(FEATURE_GROUPS)
    assert "all_occurrence_repository_overlap" in report
    assert report["all_occurrence_repository_overlap"]["shared_repos"] >= 0
    assert (output_dir / "overlap_stats.json").is_file()
    assert any(
        "All-occurrence repository overlap" in item for item in report["limitations"]
    )

    results_path = output_dir / "results.csv"
    with results_path.open(encoding="utf-8", newline="") as stream:
        results = list(csv.DictReader(stream))
    assert len(results) == len(FEATURE_GROUPS) * 2 * 5
    assert {row["feature_group"] for row in results} == set(FEATURE_GROUPS)
    for row in results:
        assert {"mae", "rmse", "r2"} <= set(row)

    assert (output_dir / "correlations.csv").is_file()
    assert (output_dir / "standardized_coefficients.csv").is_file()
    assert (output_dir / "permutation_importance.csv").is_file()
    assert (output_dir / "figures" / "correlation_heatmap.png").is_file()
    assert (output_dir / "figures" / "model_comparison_raw.png").is_file()
    assert (output_dir / "figures" / "model_comparison_log1p.png").is_file()
    assert (output_dir / "figures" / "feature_importance_group_H.png").is_file()
    assert (output_dir / "report.json").is_file()

    # Target leakage: copy_count must not appear as a predictor feature.
    for spec in report["feature_groups"].values():
        assert "copy_count" not in spec["numeric"]
        assert "copy_count" not in spec["categorical"]

    records, _ = build_analysis_frame(
        skills_path,
        traditional_path,
        jev_path,
        quality_path,
        database,
    )
    assert len({record["earliest_repo"] for record in records}) == 20
