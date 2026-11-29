"""Predict GitHub star counts from aggregated skill and non-popularity repo features.

One row per repository. Stars, forks, and other direct popularity indicators are
excluded from predictors. This experiment is separate from the copy-count
regression and classification pipelines and does not modify their artifacts.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from gitskills_quality.popularity_regression import (
    N_PERMUTATIONS,
    NLP_CATEGORICAL,
    NLP_NUMERIC_FEATURES,
    SEED,
    TEST_SIZE,
    TRADITIONAL_FEATURES,
    categorical_label,
    file_sha256,
    parse_float,
    parse_timestamp,
    read_csv_by_key,
    write_csv,
)

REPO_NON_POPULARITY_NUMERIC = ("repo_age_days", "skill_hash_count", "is_fork")
REPO_NON_POPULARITY_CATEGORICAL = ("repo_language", "repo_license")

FEATURE_GROUPS = {
    "A": {
        "label": "Traditional skill metrics",
        "numeric": TRADITIONAL_FEATURES,
        "categorical": (),
    },
    "B": {
        "label": "NLP metrics",
        "numeric": NLP_NUMERIC_FEATURES,
        "categorical": NLP_CATEGORICAL,
    },
    "C": {
        "label": "Traditional + NLP metrics",
        "numeric": TRADITIONAL_FEATURES + NLP_NUMERIC_FEATURES,
        "categorical": NLP_CATEGORICAL,
    },
    "D": {
        "label": "Skill metrics + non-popularity repository metadata",
        "numeric": TRADITIONAL_FEATURES
        + NLP_NUMERIC_FEATURES
        + REPO_NON_POPULARITY_NUMERIC,
        "categorical": NLP_CATEGORICAL + REPO_NON_POPULARITY_CATEGORICAL,
    },
}

MODEL_BUILDERS = {
    "DummyRegressor": lambda: DummyRegressor(strategy="median"),
    "LinearRegression": lambda: LinearRegression(),
    "Ridge": lambda: Ridge(alpha=1.0),
    "RandomForest": lambda: RandomForestRegressor(
        n_estimators=200,
        min_samples_leaf=2,
        random_state=SEED,
        n_jobs=1,
    ),
    "GradientBoosting": lambda: GradientBoostingRegressor(random_state=SEED),
}

EXCLUDED_PREDICTORS = (
    "stars",
    "forks",
    "copy_count",
    "repository_count",
    "additional_occurrences",
)


def load_skill_feature_table(
    skills_path: Path,
    traditional_path: Path,
    jev_path: Path,
    jev_quality_path: Path,
) -> tuple[dict[str, dict], dict]:
    skills = read_csv_by_key(skills_path, "file_sha")
    traditional = read_csv_by_key(traditional_path, "file_sha")
    jev = read_csv_by_key(jev_path, "file_sha")
    jev_quality = read_csv_by_key(jev_quality_path, "file_sha")
    if set(skills) != set(traditional) or set(skills) != set(jev):
        raise ValueError("Skill, traditional, and Jev CSVs must cover the same hashes")
    if set(skills) != set(jev_quality):
        raise ValueError("Jev quality CSV must cover the same hashes as skills")

    table = {}
    for file_sha, skill in skills.items():
        record = {
            "file_sha": file_sha,
            "file_bytes": parse_float(skill.get("file_bytes"), "file_bytes", file_sha),
            "characters": parse_float(skill.get("characters"), "characters", file_sha),
            "physical_lines": parse_float(
                skill.get("physical_lines"), "physical_lines", file_sha
            ),
            "nonblank_lines": parse_float(
                skill.get("nonblank_lines"), "nonblank_lines", file_sha
            ),
            "body_chars": parse_float(skill.get("body_chars"), "body_chars", file_sha),
            "frontmatter_valid": parse_float(
                traditional[file_sha].get("frontmatter_valid"),
                "frontmatter_valid",
                file_sha,
            ),
            "inferred_language": categorical_label(
                jev[file_sha].get("inferred_language")
            ),
        }
        for field in NLP_NUMERIC_FEATURES[:3]:
            record[field] = parse_float(jev[file_sha].get(field), field, file_sha)
        for field in NLP_NUMERIC_FEATURES[3:]:
            record[field] = parse_float(
                jev_quality[file_sha].get(field), field, file_sha
            )
        required = TRADITIONAL_FEATURES + NLP_NUMERIC_FEATURES
        if any(record[field] is None for field in required):
            continue
        table[file_sha] = record

    provenance = {
        "skills_csv": {
            "path": str(skills_path),
            "sha256": file_sha256(skills_path),
            "rows": len(skills),
        },
        "traditional_csv": {
            "path": str(traditional_path),
            "sha256": file_sha256(traditional_path),
            "rows": len(traditional),
        },
        "jev_csv": {
            "path": str(jev_path),
            "sha256": file_sha256(jev_path),
            "rows": len(jev),
        },
        "jev_quality_csv": {
            "path": str(jev_quality_path),
            "sha256": file_sha256(jev_quality_path),
            "rows": len(jev_quality),
        },
        "complete_skill_hashes": len(table),
    }
    return table, provenance


def mode_label(values: list[str]) -> str:
    if not values:
        return "unknown"
    counts = Counter(values)
    # Deterministic tie-break: highest count, then lexicographic label.
    return sorted(counts.items(), key=lambda item: (-item[1], item[0]))[0][0]


def build_repository_frame(
    skills_path: Path,
    traditional_path: Path,
    jev_path: Path,
    jev_quality_path: Path,
    database_path: Path,
) -> tuple[list[dict], dict]:
    from gitskills_quality.sample import open_database, validate_database

    skill_table, skill_provenance = load_skill_feature_table(
        skills_path, traditional_path, jev_path, jev_quality_path
    )
    validate_database(database_path)

    repo_skills: dict[str, set[str]] = defaultdict(set)
    repo_discovered: dict[str, list[str]] = defaultdict(list)
    with open_database(database_path) as connection:
        for row in connection.execute(
            "SELECT repo_full_name, file_sha, discovered_at FROM artifacts"
        ):
            file_sha = row["file_sha"]
            if file_sha not in skill_table:
                continue
            repo_skills[row["repo_full_name"]].add(file_sha)
            repo_discovered[row["repo_full_name"]].append(row["discovered_at"])

        repo_meta = {}
        for row in connection.execute(
            """
            SELECT full_name, stars, forks, is_fork, language, license, created_at
            FROM repos
            """
        ):
            repo_meta[row["full_name"]] = row

    records = []
    excluded = Counter()
    for repo_name, hashes in sorted(repo_skills.items()):
        meta = repo_meta.get(repo_name)
        if meta is None:
            excluded["missing_repo_row"] += 1
            continue
        stars = parse_float(
            None if meta["stars"] is None else str(meta["stars"]),
            "stars",
            repo_name,
        )
        forks = parse_float(
            None if meta["forks"] is None else str(meta["forks"]),
            "forks",
            repo_name,
        )
        is_fork = parse_float(
            None if meta["is_fork"] is None else str(meta["is_fork"]),
            "is_fork",
            repo_name,
        )
        if (
            stars is None
            or forks is None
            or is_fork is None
            or meta["created_at"] is None
        ):
            excluded["incomplete_repo_metadata"] += 1
            continue
        if stars < 0:
            excluded["invalid_stars"] += 1
            continue

        discovered_times = sorted(repo_discovered[repo_name])
        earliest_discovery = parse_timestamp(discovered_times[0])
        created = parse_timestamp(meta["created_at"])
        repo_age_days = (earliest_discovery - created).total_seconds() / 86400.0
        if repo_age_days < 0:
            excluded["negative_repo_age"] += 1
            continue

        skill_rows = [skill_table[file_sha] for file_sha in sorted(hashes)]
        record = {
            "repo_full_name": repo_name,
            "stars": float(stars),
            "forks": float(forks),  # retained for diagnostics only; never a predictor
            "is_fork": float(is_fork),
            "repo_age_days": repo_age_days,
            "repo_language": categorical_label(meta["language"]),
            "repo_license": categorical_label(meta["license"]),
            "skill_hash_count": float(len(hashes)),
            "skill_hashes": sorted(hashes),
            "inferred_language": mode_label(
                [row["inferred_language"] for row in skill_rows]
            ),
        }
        for field in TRADITIONAL_FEATURES + NLP_NUMERIC_FEATURES:
            record[field] = float(np.mean([row[field] for row in skill_rows]))
        records.append(record)

    if len(records) < 50:
        raise ValueError("Insufficient complete repositories for a holdout")

    provenance = {
        **skill_provenance,
        "database": {
            "path": str(database_path),
            "sha256": file_sha256(database_path),
        },
        "aggregation": {
            "unit": "one row per repository",
            "skill_numeric": "mean over distinct file_sha values observed in the repository",
            "inferred_language": "mode over distinct file_sha values; ties broken lexicographically",
            "repo_age_days": (
                "days from repository created_at to earliest skill discovered_at"
            ),
            "excluded_predictors": list(EXCLUDED_PREDICTORS)
            + ["forks", "pushed_at popularity proxies"],
        },
        "eligible_repositories": len(records),
        "exclusions": dict(excluded),
    }
    return records, provenance


def make_matrix(records, numeric, categorical):
    columns = [*numeric, *categorical]
    matrix = np.asarray(
        [[record[column] for column in columns] for record in records], dtype=object
    )
    return matrix, columns


def build_pipeline(numeric_count: int, categorical_count: int, model_name: str):
    transformers = []
    if numeric_count:
        if model_name in {"LinearRegression", "Ridge"}:
            numeric_pipe = Pipeline(
                [
                    ("imputer", SimpleImputer(strategy="median")),
                    ("scaler", StandardScaler()),
                ]
            )
        else:
            numeric_pipe = SimpleImputer(strategy="median")
        transformers.append(("numeric", numeric_pipe, list(range(numeric_count))))
    if categorical_count:
        transformers.append(
            (
                "categorical",
                OneHotEncoder(handle_unknown="ignore"),
                list(range(numeric_count, numeric_count + categorical_count)),
            )
        )
    return Pipeline(
        [
            ("preprocess", ColumnTransformer(transformers)),
            ("regressor", MODEL_BUILDERS[model_name]()),
        ]
    )


def regression_metrics(observed, predicted) -> dict[str, float]:
    return {
        "mae": float(mean_absolute_error(observed, predicted)),
        "rmse": float(math.sqrt(mean_squared_error(observed, predicted))),
        "r2": float(r2_score(observed, predicted)),
    }


def transform_target(values: np.ndarray, target_transform: str) -> np.ndarray:
    if target_transform == "raw":
        return values
    if target_transform == "log1p":
        return np.log1p(values)
    raise ValueError(target_transform)


def invert_predictions(predictions: np.ndarray, target_transform: str) -> np.ndarray:
    if target_transform == "raw":
        return predictions
    if target_transform == "log1p":
        return np.expm1(np.clip(predictions, a_min=None, a_max=20))
    raise ValueError(target_transform)


def pearson_spearman(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    if np.std(x) == 0 or np.std(y) == 0:
        return float("nan"), float("nan")
    pearson = float(np.corrcoef(x, y)[0, 1])
    x_rank = x.argsort().argsort().astype(float)
    y_rank = y.argsort().argsort().astype(float)
    spearman = float(np.corrcoef(x_rank, y_rank)[0, 1])
    return pearson, spearman


def correlation_rows(records: list[dict]) -> list[dict]:
    y = np.asarray([record["stars"] for record in records], dtype=float)
    features = TRADITIONAL_FEATURES + NLP_NUMERIC_FEATURES + REPO_NON_POPULARITY_NUMERIC
    rows = []
    for feature in features:
        values = np.asarray([record[feature] for record in records], dtype=float)
        pearson, spearman = pearson_spearman(values, y)
        rows.append(
            {"feature": feature, "pearson_r": pearson, "spearman_rho": spearman}
        )
    return rows


def shared_skill_hash_stats(records, train_indices, test_indices) -> dict:
    train_hashes: set[str] = set()
    test_hashes: set[str] = set()
    for index in train_indices:
        train_hashes.update(records[index]["skill_hashes"])
    for index in test_indices:
        test_hashes.update(records[index]["skill_hashes"])
    shared = train_hashes & test_hashes
    return {
        "train_skill_hashes": len(train_hashes),
        "test_skill_hashes": len(test_hashes),
        "shared_skill_hashes": len(shared),
        "fraction_of_train_hashes_shared": (
            len(shared) / len(train_hashes) if train_hashes else 0.0
        ),
        "fraction_of_test_hashes_shared": (
            len(shared) / len(test_hashes) if test_hashes else 0.0
        ),
        "implication": (
            "Repositories are disjoint across the holdout, but identical skill "
            "content hashes can still appear in both partitions through copies."
        ),
    }


def evaluate_groups(records, train_indices, test_indices):
    y_raw = np.asarray([record["stars"] for record in records], dtype=float)
    result_rows = []
    importance_tables = {}

    for group_id, spec in FEATURE_GROUPS.items():
        for excluded in EXCLUDED_PREDICTORS:
            if (
                excluded in spec["numeric"]
                or excluded in spec["categorical"]
                or excluded == "forks"
                and "forks" in spec["numeric"]
            ):
                raise RuntimeError(f"Feature group {group_id} leaks {excluded}")
        if "stars" in spec["numeric"] or "forks" in spec["numeric"]:
            raise RuntimeError(f"Feature group {group_id} includes popularity fields")

        numeric = spec["numeric"]
        categorical = spec["categorical"]
        matrix, _ = make_matrix(records, numeric, categorical)
        x_train = matrix[train_indices]
        x_test = matrix[test_indices]
        y_train_raw = y_raw[train_indices]
        y_test_raw = y_raw[test_indices]

        for target_transform in ("raw", "log1p"):
            y_train = transform_target(y_train_raw, target_transform)
            y_test_model = transform_target(y_test_raw, target_transform)
            for model_name in MODEL_BUILDERS:
                pipeline = build_pipeline(len(numeric), len(categorical), model_name)
                pipeline.fit(x_train, y_train)
                predictions = invert_predictions(
                    pipeline.predict(x_test), target_transform
                )
                metrics = regression_metrics(y_test_raw, predictions)
                result_rows.append(
                    {
                        "feature_group": group_id,
                        "feature_group_label": spec["label"],
                        "target_transform": target_transform,
                        "model": model_name,
                        "n_train": int(len(train_indices)),
                        "n_test": int(len(test_indices)),
                        **metrics,
                    }
                )
                if model_name == "RandomForest" and target_transform == "raw":
                    importance = permutation_importance(
                        pipeline,
                        x_test,
                        y_test_model,
                        n_repeats=N_PERMUTATIONS,
                        random_state=SEED,
                        n_jobs=1,
                        scoring="neg_mean_absolute_error",
                    )
                    names = [*numeric, *categorical]
                    rows = [
                        {
                            "feature": name,
                            "importance_mean": float(
                                importance.importances_mean[index]
                            ),
                            "importance_std": float(importance.importances_std[index]),
                        }
                        for index, name in enumerate(names)
                    ]
                    rows.sort(key=lambda row: row["importance_mean"], reverse=True)
                    importance_tables[group_id] = rows

    return result_rows, importance_tables


def plot_model_comparison(result_rows, target_transform: str, path: Path) -> None:
    groups = list(FEATURE_GROUPS)
    models = list(MODEL_BUILDERS)
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.5), sharex=True)
    for axis, metric in zip(axes, ("mae", "rmse", "r2"), strict=True):
        for model_name in models:
            values = [
                next(
                    row[metric]
                    for row in result_rows
                    if row["feature_group"] == group_id
                    and row["target_transform"] == target_transform
                    and row["model"] == model_name
                )
                for group_id in groups
            ]
            axis.plot(groups, values, marker="o", label=model_name)
        axis.set_title(metric.upper())
        axis.set_xlabel("Feature group")
        axis.grid(True, alpha=0.3)
    axes[0].legend(fontsize=8)
    fig.suptitle(f"Stars regression ({target_transform} target, metrics on star scale)")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_correlation_heatmap(corr_rows, path: Path) -> None:
    features = [row["feature"] for row in corr_rows]
    data = np.vstack(
        [
            [row["pearson_r"] for row in corr_rows],
            [row["spearman_rho"] for row in corr_rows],
        ]
    )
    fig, ax = plt.subplots(figsize=(max(8, len(features) * 0.45), 3.5))
    image = ax.imshow(data, aspect="auto", cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Pearson", "Spearman"])
    ax.set_xticks(range(len(features)))
    ax.set_xticklabels(features, rotation=75, ha="right", fontsize=8)
    ax.set_title("Feature correlations with repository stars")
    fig.colorbar(image, ax=ax, fraction=0.02)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_feature_importance(rows, title: str, path: Path) -> None:
    if not rows:
        return
    top = rows[:15]
    labels = [row["feature"] for row in reversed(top)]
    values = [row["importance_mean"] for row in reversed(top)]
    errors = [row["importance_std"] for row in reversed(top)]
    fig, ax = plt.subplots(figsize=(8, max(3, len(top) * 0.35)))
    ax.barh(labels, values, xerr=errors, color="#4C78A8")
    ax.set_xlabel("Permutation importance (MAE increase)")
    ax.set_title(title)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def summarize_best(result_rows):
    summary = {}
    for target_transform in ("raw", "log1p"):
        subset = [
            row
            for row in result_rows
            if row["target_transform"] == target_transform
            and row["model"] != "DummyRegressor"
        ]
        summary[target_transform] = {
            "best_mae": min(subset, key=lambda row: row["mae"]),
            "best_r2": max(subset, key=lambda row: row["r2"]),
            "best_mae_by_group": {
                group_id: min(
                    [row for row in subset if row["feature_group"] == group_id],
                    key=lambda row: row["mae"],
                )
                for group_id in FEATURE_GROUPS
            },
        }
    return summary


def generate(
    skills_path: Path,
    traditional_path: Path,
    jev_path: Path,
    jev_quality_path: Path,
    database_path: Path,
    output_dir: Path,
):
    records, provenance = build_repository_frame(
        skills_path,
        traditional_path,
        jev_path,
        jev_quality_path,
        database_path,
    )
    indices = np.arange(len(records))
    train_indices, test_indices = train_test_split(
        indices, test_size=TEST_SIZE, random_state=SEED
    )
    train_repos = {records[index]["repo_full_name"] for index in train_indices}
    test_repos = {records[index]["repo_full_name"] for index in test_indices}
    if train_repos & test_repos:
        raise RuntimeError("Repository holdout leaked repositories")

    hash_overlap = shared_skill_hash_stats(records, train_indices, test_indices)
    corr_rows = correlation_rows(records)
    result_rows, importance_tables = evaluate_groups(
        records, train_indices, test_indices
    )
    summary = summarize_best(result_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    figures = output_dir / "figures"
    write_csv(output_dir / "results.csv", result_rows)
    write_csv(output_dir / "correlations.csv", corr_rows)
    importance_flat = [
        {"feature_group": group_id, **row}
        for group_id, rows in sorted(importance_tables.items())
        for row in rows
    ]
    write_csv(output_dir / "permutation_importance.csv", importance_flat)
    (output_dir / "overlap_stats.json").write_text(
        json.dumps(
            {
                "split": {
                    "method": "random repository holdout",
                    "seed": SEED,
                    "test_fraction": TEST_SIZE,
                    "training_repositories": len(train_repos),
                    "test_repositories": len(test_repos),
                    "shared_repositories": 0,
                },
                "shared_skill_hashes": hash_overlap,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    # Compact frame without the long skill_hashes lists for optional local use.
    frame_rows = [
        {
            key: record[key]
            for key in (
                "repo_full_name",
                "stars",
                "skill_hash_count",
                "is_fork",
                "repo_age_days",
                "repo_language",
                "repo_license",
                *TRADITIONAL_FEATURES,
                *NLP_NUMERIC_FEATURES,
                "inferred_language",
            )
        }
        for record in records
    ]
    write_csv(output_dir / "repository_frame.csv", frame_rows)

    plot_correlation_heatmap(corr_rows, figures / "correlation_heatmap.png")
    plot_model_comparison(result_rows, "raw", figures / "model_comparison_raw.png")
    plot_model_comparison(result_rows, "log1p", figures / "model_comparison_log1p.png")
    for group_id in FEATURE_GROUPS:
        plot_feature_importance(
            importance_tables.get(group_id, []),
            f"Group {group_id} RF permutation importance",
            figures / f"feature_importance_group_{group_id}.png",
        )

    stars = np.asarray([record["stars"] for record in records], dtype=float)
    report = {
        "status": "exploratory; not a team-approved research analysis",
        "task": "repository star-count regression",
        "unit": "one row per repository with mean-aggregated skill features",
        "inputs": provenance,
        "split": {
            "method": "random repository holdout",
            "seed": SEED,
            "test_fraction": TEST_SIZE,
            "training_repositories": len(train_repos),
            "test_repositories": len(test_repos),
            "shared_repositories": 0,
        },
        "shared_skill_hashes": hash_overlap,
        "target_distribution": {
            "n": int(len(stars)),
            "mean": float(stars.mean()),
            "median": float(np.median(stars)),
            "std": float(stars.std()),
            "min": float(stars.min()),
            "max": float(stars.max()),
            "pct_zero": float((stars == 0).mean()),
            "p90": float(np.percentile(stars, 90)),
            "p99": float(np.percentile(stars, 99)),
        },
        "feature_groups": {
            group_id: {
                "label": spec["label"],
                "numeric": list(spec["numeric"]),
                "categorical": list(spec["categorical"]),
            }
            for group_id, spec in FEATURE_GROUPS.items()
        },
        "excluded_predictors": list(EXCLUDED_PREDICTORS) + ["forks"],
        "models": list(MODEL_BUILDERS),
        "target_transforms": ["raw", "log1p"],
        "metrics_scale": "original stars",
        "summary": {
            transform: {
                "best_mae": {
                    "feature_group": payload["best_mae"]["feature_group"],
                    "model": payload["best_mae"]["model"],
                    "mae": payload["best_mae"]["mae"],
                    "rmse": payload["best_mae"]["rmse"],
                    "r2": payload["best_mae"]["r2"],
                },
                "best_r2": {
                    "feature_group": payload["best_r2"]["feature_group"],
                    "model": payload["best_r2"]["model"],
                    "mae": payload["best_r2"]["mae"],
                    "rmse": payload["best_r2"]["rmse"],
                    "r2": payload["best_r2"]["r2"],
                },
                "best_mae_by_group": {
                    group_id: {
                        "model": row["model"],
                        "mae": row["mae"],
                        "rmse": row["rmse"],
                        "r2": row["r2"],
                    }
                    for group_id, row in payload["best_mae_by_group"].items()
                },
            }
            for transform, payload in summary.items()
        },
        "outputs": {
            "results_csv": str(output_dir / "results.csv"),
            "correlations_csv": str(output_dir / "correlations.csv"),
            "permutation_importance_csv": str(
                output_dir / "permutation_importance.csv"
            ),
            "overlap_stats_json": str(output_dir / "overlap_stats.json"),
            "repository_frame_csv": str(output_dir / "repository_frame.csv"),
            "figures": str(figures),
        },
        "limitations": [
            "Stars are contemporaneous sample metadata, not a causal outcome of skill text.",
            "Predictors exclude stars, forks, and other direct popularity indicators.",
            "Skill features are mean-aggregated over distinct hashes observed in each repository.",
            "Repositories are disjoint across the holdout, but shared skill hashes can still cross partitions.",
            (
                f"Shared skill hashes: {hash_overlap['shared_skill_hashes']} "
                f"({hash_overlap['fraction_of_test_hashes_shared']:.1%} of test hashes)."
            ),
            "Single holdout split; no cross-validation or hyperparameter search.",
            "This remains an exploratory association pending team approval.",
        ],
        "scikit_learn_version": sklearn.__version__,
        "raw_skill_text_included": False,
        "previous_experiments_unchanged": True,
    }
    (output_dir / "report.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skills-csv",
        type=Path,
        default=Path("outputs/phase1/skill_metrics.csv"),
    )
    parser.add_argument(
        "--traditional-csv",
        type=Path,
        default=Path("datasets/skills/blob_predictors.csv"),
    )
    parser.add_argument(
        "--jev-csv",
        type=Path,
        default=Path("outputs/phase1/jev-defapi-full/jev_metrics.csv"),
    )
    parser.add_argument(
        "--jev-quality-csv",
        type=Path,
        default=Path("outputs/phase1/jev-quality-full/jev_quality_metrics.csv"),
    )
    parser.add_argument(
        "--database",
        type=Path,
        default=Path("data/agent_skills_sample.db"),
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("outputs/stars-regression"),
    )
    args = parser.parse_args()
    try:
        report = generate(
            args.skills_csv,
            args.traditional_csv,
            args.jev_csv,
            args.jev_quality_csv,
            args.database,
            args.output_dir,
        )
    except (OSError, ValueError, csv.Error, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"Evaluated {report['inputs']['eligible_repositories']} repositories "
        f"across {len(FEATURE_GROUPS)} feature groups; wrote {args.output_dir}"
    )


if __name__ == "__main__":
    main()
