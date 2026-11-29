"""Compare skill and repository feature groups as predictors of copy count.

Exploratory experiment: does repository popularity explain observed copy
count better than traditional or NLP skill characteristics? Results are
associations, not causal claims. Leo's existing model module is left intact.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
from datetime import datetime, timezone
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
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

SEED = 17
TEST_SIZE = 0.2
N_PERMUTATIONS = 30

TRADITIONAL_FEATURES = (
    "file_bytes",
    "characters",
    "physical_lines",
    "nonblank_lines",
    "body_chars",
    "frontmatter_valid",
)
NLP_NUMERIC_FEATURES = (
    "activation_clarity_score_0_1",
    "instruction_actionability_score_0_1",
    "prose_readability_score_0_1",
    "failure_recovery_score_0_1",
    "safety_boundaries_score_0_1",
    "state_repeatability_score_0_1",
    "navigability_score_0_1",
    "cohesion_score_0_1",
    "modularity_composability_score_0_1",
)
NLP_CATEGORICAL = ("inferred_language",)
REPO_POPULARITY = ("stars", "forks")
REPO_METADATA_NUMERIC = (
    "stars",
    "forks",
    "repo_age_days",
)
REPO_METADATA_CATEGORICAL = ("repo_language", "repo_license")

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
        "label": "GitHub stars only",
        "numeric": ("stars",),
        "categorical": (),
    },
    "E": {
        "label": "GitHub forks only",
        "numeric": ("forks",),
        "categorical": (),
    },
    "F": {
        "label": "GitHub stars + forks",
        "numeric": REPO_POPULARITY,
        "categorical": (),
    },
    "G": {
        "label": "Repository metadata",
        "numeric": REPO_METADATA_NUMERIC,
        "categorical": REPO_METADATA_CATEGORICAL,
    },
    "H": {
        "label": "All skill and repository features",
        "numeric": TRADITIONAL_FEATURES + NLP_NUMERIC_FEATURES + REPO_METADATA_NUMERIC,
        "categorical": NLP_CATEGORICAL + REPO_METADATA_CATEGORICAL,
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
    "GradientBoosting": lambda: GradientBoostingRegressor(
        random_state=SEED,
    ),
}


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_csv_by_key(path: Path, key: str) -> dict[str, dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or key not in reader.fieldnames:
            raise ValueError(f"{path}: missing required column {key}")
        rows = {}
        for row in reader:
            value = row[key]
            if not value or value in rows:
                raise ValueError(f"{path}: missing or duplicate {key}")
            rows[value] = row
    return rows


def parse_float(value: str | None, field: str, identity: str) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    try:
        number = float(value)
    except ValueError as error:
        raise ValueError(f"{identity}: {field} must be numeric") from error
    if not math.isfinite(number):
        raise ValueError(f"{identity}: {field} must be finite")
    return number


def parse_timestamp(value: str) -> datetime:
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    return datetime.fromisoformat(text).astimezone(timezone.utc)


def load_earliest_repositories(database_path: Path) -> dict[str, dict]:
    """Select the earliest observed repository per skill with deterministic ties."""
    from gitskills_quality.sample import open_database, validate_database

    validate_database(database_path)
    query = """
        SELECT
            a.file_sha,
            a.repo_full_name,
            a.path,
            a.discovered_at,
            r.stars,
            r.forks,
            r.is_fork,
            r.language AS repo_language,
            r.license AS repo_license,
            r.created_at,
            r.pushed_at
        FROM artifacts AS a
        JOIN repos AS r ON r.full_name = a.repo_full_name
        ORDER BY
            a.file_sha ASC,
            a.discovered_at ASC,
            a.repo_full_name ASC,
            a.path ASC
    """
    selected: dict[str, dict] = {}
    with open_database(database_path) as connection:
        for row in connection.execute(query):
            file_sha = row["file_sha"]
            if file_sha in selected:
                continue
            selected[file_sha] = {
                "file_sha": file_sha,
                "earliest_repo": row["repo_full_name"],
                "earliest_path": row["path"],
                "discovered_at": row["discovered_at"],
                "stars": row["stars"],
                "forks": row["forks"],
                "is_fork": row["is_fork"],
                "repo_language": row["repo_language"],
                "repo_license": row["repo_license"],
                "created_at": row["created_at"],
                "pushed_at": row["pushed_at"],
            }
    return selected


def categorical_label(value: str | None) -> str:
    if value is None:
        return "unknown"
    text = str(value).strip()
    return text if text else "unknown"


def build_analysis_frame(
    skills_path: Path,
    traditional_path: Path,
    jev_path: Path,
    jev_quality_path: Path,
    database_path: Path,
) -> tuple[list[dict], dict]:
    skills = read_csv_by_key(skills_path, "file_sha")
    traditional = read_csv_by_key(traditional_path, "file_sha")
    jev = read_csv_by_key(jev_path, "file_sha")
    jev_quality = read_csv_by_key(jev_quality_path, "file_sha")
    earliest = load_earliest_repositories(database_path)

    if set(skills) != set(traditional) or set(skills) != set(jev):
        raise ValueError("Skill, traditional, and Jev CSVs must cover the same hashes")
    if set(skills) != set(jev_quality):
        raise ValueError("Jev quality CSV must cover the same hashes as skills")
    if set(skills) - set(earliest):
        raise ValueError("Database is missing earliest-repository rows for some hashes")

    records = []
    excluded_incomplete_repo = 0
    for file_sha, skill in skills.items():
        trad = traditional[file_sha]
        nlp = jev[file_sha]
        quality = jev_quality[file_sha]
        repo = earliest[file_sha]

        copy_count = parse_float(skill.get("copy_count"), "copy_count", file_sha)
        if copy_count is None or copy_count < 1 or not float(copy_count).is_integer():
            raise ValueError(f"{file_sha}: copy_count must be a positive integer")

        stars = parse_float(
            None if repo["stars"] is None else str(repo["stars"]),
            "stars",
            file_sha,
        )
        forks = parse_float(
            None if repo["forks"] is None else str(repo["forks"]),
            "forks",
            file_sha,
        )
        is_fork = parse_float(
            None if repo["is_fork"] is None else str(repo["is_fork"]),
            "is_fork",
            file_sha,
        )
        if (
            stars is None
            or forks is None
            or is_fork is None
            or repo["created_at"] is None
        ):
            excluded_incomplete_repo += 1
            continue

        discovered = parse_timestamp(repo["discovered_at"])
        created = parse_timestamp(repo["created_at"])
        repo_age_days = (discovered - created).total_seconds() / 86400.0
        if repo_age_days < 0:
            excluded_incomplete_repo += 1
            continue

        record = {
            "file_sha": file_sha,
            "copy_count": int(copy_count),
            "earliest_repo": repo["earliest_repo"],
            "earliest_path": repo["earliest_path"],
            "discovered_at": repo["discovered_at"],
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
                trad.get("frontmatter_valid"), "frontmatter_valid", file_sha
            ),
            "inferred_language": categorical_label(nlp.get("inferred_language")),
            "stars": stars,
            "forks": forks,
            # is_fork is loaded for eligibility but omitted from predictors:
            # every complete earliest repository in this sample is is_fork=0.
            "repo_age_days": repo_age_days,
            "repo_language": categorical_label(repo["repo_language"]),
            "repo_license": categorical_label(repo["repo_license"]),
        }
        for field in NLP_NUMERIC_FEATURES[:3]:
            record[field] = parse_float(nlp.get(field), field, file_sha)
        for field in NLP_NUMERIC_FEATURES[3:]:
            record[field] = parse_float(quality.get(field), field, file_sha)

        required = TRADITIONAL_FEATURES + NLP_NUMERIC_FEATURES + REPO_METADATA_NUMERIC
        if any(record[field] is None for field in required):
            excluded_incomplete_repo += 1
            continue
        records.append(record)

    if len(records) < 50:
        raise ValueError("Insufficient complete rows for a grouped holdout")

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
        "database": {
            "path": str(database_path),
            "sha256": file_sha256(database_path),
            "earliest_rule": ("min discovered_at, then repo_full_name, then path"),
        },
        "eligible_hashes": len(records),
        "excluded_incomplete_repository_metadata": excluded_incomplete_repo,
        "distinct_earliest_repositories": len(
            {record["earliest_repo"] for record in records}
        ),
    }
    return records, provenance


def make_matrix(
    records: list[dict], numeric: tuple[str, ...], categorical: tuple[str, ...]
):
    columns = [*numeric, *categorical]
    matrix = np.asarray(
        [[record[column] for column in columns] for record in records],
        dtype=object,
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
    if not transformers:
        raise ValueError("Feature group has no features")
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


def invert_predictions(predictions: np.ndarray, target_transform: str) -> np.ndarray:
    if target_transform == "raw":
        return predictions
    if target_transform == "log1p":
        return np.expm1(np.clip(predictions, a_min=None, a_max=20))
    raise ValueError(f"Unknown target transform: {target_transform}")


def transform_target(values: np.ndarray, target_transform: str) -> np.ndarray:
    if target_transform == "raw":
        return values
    if target_transform == "log1p":
        return np.log1p(values)
    raise ValueError(f"Unknown target transform: {target_transform}")


def pearson_spearman(x: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    if np.std(x) == 0 or np.std(y) == 0:
        return float("nan"), float("nan")
    pearson = float(np.corrcoef(x, y)[0, 1])
    x_rank = x.argsort().argsort().astype(float)
    y_rank = y.argsort().argsort().astype(float)
    spearman = float(np.corrcoef(x_rank, y_rank)[0, 1])
    return pearson, spearman


def correlation_rows(records: list[dict]) -> list[dict]:
    y = np.asarray([record["copy_count"] for record in records], dtype=float)
    features = TRADITIONAL_FEATURES + NLP_NUMERIC_FEATURES + REPO_METADATA_NUMERIC
    rows = []
    for feature in features:
        values = np.asarray([record[feature] for record in records], dtype=float)
        pearson, spearman = pearson_spearman(values, y)
        rows.append(
            {
                "feature": feature,
                "pearson_r": pearson,
                "spearman_rho": spearman,
            }
        )
    return rows


def standardized_coefficients(
    pipeline: Pipeline,
    numeric: tuple[str, ...],
    categorical: tuple[str, ...],
) -> list[dict]:
    regressor = pipeline.named_steps["regressor"]
    if not hasattr(regressor, "coef_"):
        return []
    preprocess = pipeline.named_steps["preprocess"]
    names = []
    if numeric:
        names.extend(numeric)
    if categorical:
        encoder = preprocess.named_transformers_["categorical"]
        names.extend(encoder.get_feature_names_out(categorical).tolist())
    coefficients = np.asarray(regressor.coef_, dtype=float).ravel()
    if len(coefficients) != len(names):
        return []
    return [
        {"feature": name, "standardized_coefficient": float(value)}
        for name, value in zip(names, coefficients, strict=True)
    ]


def evaluate_groups(
    records: list[dict],
    train_indices: np.ndarray,
    test_indices: np.ndarray,
) -> tuple[list[dict], dict, dict]:
    y_raw = np.asarray([record["copy_count"] for record in records], dtype=float)
    result_rows = []
    coefficient_tables: dict[str, list[dict]] = {}
    importance_tables: dict[str, list[dict]] = {}

    for group_id, spec in FEATURE_GROUPS.items():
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
                        "n_features_numeric": len(numeric),
                        "n_features_categorical": len(categorical),
                        **metrics,
                    }
                )

                key = f"{group_id}_{target_transform}_{model_name}"
                if (
                    model_name in {"LinearRegression", "Ridge"}
                    and target_transform == "raw"
                ):
                    coefficient_tables[key] = standardized_coefficients(
                        pipeline, numeric, categorical
                    )
                if model_name == "RandomForest" and target_transform == "raw":
                    # Permutation importance uses the same transform space as fit.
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
                    rows = []
                    for index, name in enumerate(names):
                        rows.append(
                            {
                                "feature": name,
                                "importance_mean": float(
                                    importance.importances_mean[index]
                                ),
                                "importance_std": float(
                                    importance.importances_std[index]
                                ),
                            }
                        )
                    rows.sort(key=lambda row: row["importance_mean"], reverse=True)
                    importance_tables[key] = rows

    return result_rows, coefficient_tables, importance_tables


def write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fieldnames = list(rows[0])
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def plot_correlation_heatmap(corr_rows: list[dict], path: Path) -> None:
    features = [row["feature"] for row in corr_rows]
    pearson = np.asarray([row["pearson_r"] for row in corr_rows], dtype=float)
    spearman = np.asarray([row["spearman_rho"] for row in corr_rows], dtype=float)
    data = np.vstack([pearson, spearman])

    fig, ax = plt.subplots(figsize=(max(8, len(features) * 0.45), 3.5))
    image = ax.imshow(data, aspect="auto", cmap="coolwarm", vmin=-1, vmax=1)
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Pearson", "Spearman"])
    ax.set_xticks(range(len(features)))
    ax.set_xticklabels(features, rotation=75, ha="right", fontsize=8)
    ax.set_title("Feature correlations with copy_count")
    fig.colorbar(image, ax=ax, fraction=0.02)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_model_comparison(
    result_rows: list[dict], target_transform: str, path: Path
) -> None:
    groups = list(FEATURE_GROUPS)
    models = list(MODEL_BUILDERS)
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.5), sharex=True)
    metrics = ("mae", "rmse", "r2")
    for axis, metric in zip(axes, metrics, strict=True):
        for model_name in models:
            values = []
            for group_id in groups:
                match = next(
                    row
                    for row in result_rows
                    if row["feature_group"] == group_id
                    and row["target_transform"] == target_transform
                    and row["model"] == model_name
                )
                values.append(match[metric])
            axis.plot(groups, values, marker="o", label=model_name)
        axis.set_title(metric.upper())
        axis.set_xlabel("Feature group")
        axis.grid(True, alpha=0.3)
    axes[0].legend(fontsize=8)
    fig.suptitle(
        f"Model comparison ({target_transform} target, metrics on count scale)"
    )
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_feature_importance(rows: list[dict], title: str, path: Path) -> None:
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


def repositories_by_hash(
    database_path: Path, file_shas: set[str]
) -> dict[str, set[str]]:
    """Map each skill hash to every repository where it occurs in the sample."""
    from gitskills_quality.sample import open_database

    mapping: dict[str, set[str]] = {file_sha: set() for file_sha in file_shas}
    if not file_shas:
        return mapping
    with open_database(database_path) as connection:
        ordered = sorted(file_shas)
        chunk_size = 500
        for start in range(0, len(ordered), chunk_size):
            chunk = ordered[start : start + chunk_size]
            placeholders = ",".join("?" for _ in chunk)
            query = (
                "SELECT file_sha, repo_full_name FROM artifacts "
                f"WHERE file_sha IN ({placeholders})"
            )
            for row in connection.execute(query, chunk):
                mapping[row["file_sha"]].add(row["repo_full_name"])
    return mapping


def all_occurrence_overlap(
    database_path: Path,
    train_shas: set[str],
    test_shas: set[str],
) -> dict:
    """Measure repository co-occurrence across split partitions beyond earliest repos."""
    repos_by_hash = repositories_by_hash(database_path, train_shas | test_shas)
    train_repos: set[str] = set()
    test_repos: set[str] = set()
    for file_sha in train_shas:
        train_repos |= repos_by_hash.get(file_sha, set())
    for file_sha in test_shas:
        test_repos |= repos_by_hash.get(file_sha, set())
    shared = train_repos & test_repos
    train_touch = sum(
        1 for file_sha in train_shas if repos_by_hash.get(file_sha, set()) & shared
    )
    test_touch = sum(
        1 for file_sha in test_shas if repos_by_hash.get(file_sha, set()) & shared
    )
    return {
        "definition": (
            "Union of repo_full_name over all artifact occurrences for hashes "
            "in each split partition"
        ),
        "train_repos": len(train_repos),
        "test_repos": len(test_repos),
        "shared_repos": len(shared),
        "fraction_of_train_repos_shared": (
            len(shared) / len(train_repos) if train_repos else 0.0
        ),
        "fraction_of_test_repos_shared": (
            len(shared) / len(test_repos) if test_repos else 0.0
        ),
        "train_skills_touching_shared_repos": train_touch,
        "test_skills_touching_shared_repos": test_touch,
        "train_skills_with_any_repo_also_in_test": sum(
            1
            for file_sha in train_shas
            if repos_by_hash.get(file_sha, set()) & test_repos
        ),
        "test_skills_with_any_repo_also_in_train": sum(
            1
            for file_sha in test_shas
            if repos_by_hash.get(file_sha, set()) & train_repos
        ),
        "implication": (
            "Earliest-repo grouped split prevents shared earliest repositories, "
            "but skills can still co-occur with the opposite partition through "
            "non-earliest copied repositories."
        ),
    }


def summarize_best(result_rows: list[dict]) -> dict:
    summary = {}
    for target_transform in ("raw", "log1p"):
        subset = [
            row
            for row in result_rows
            if row["target_transform"] == target_transform
            and row["model"] != "DummyRegressor"
        ]
        best_mae = min(subset, key=lambda row: row["mae"])
        best_r2 = max(subset, key=lambda row: row["r2"])
        by_group = {}
        for group_id in FEATURE_GROUPS:
            group_rows = [row for row in subset if row["feature_group"] == group_id]
            by_group[group_id] = min(group_rows, key=lambda row: row["mae"])
        summary[target_transform] = {
            "best_mae": best_mae,
            "best_r2": best_r2,
            "best_mae_by_group": by_group,
        }
    return summary


def generate(
    skills_path: Path,
    traditional_path: Path,
    jev_path: Path,
    jev_quality_path: Path,
    database_path: Path,
    output_dir: Path,
) -> dict:
    records, provenance = build_analysis_frame(
        skills_path,
        traditional_path,
        jev_path,
        jev_quality_path,
        database_path,
    )
    groups = np.asarray([record["earliest_repo"] for record in records], dtype=object)
    splitter = GroupShuffleSplit(n_splits=1, test_size=TEST_SIZE, random_state=SEED)
    train_indices, test_indices = next(splitter.split(records, groups=groups))

    train_repos = {groups[index] for index in train_indices}
    test_repos = {groups[index] for index in test_indices}
    if train_repos & test_repos:
        raise RuntimeError("Grouped split leaked earliest repositories")

    train_shas = {records[index]["file_sha"] for index in train_indices}
    test_shas = {records[index]["file_sha"] for index in test_indices}
    occurrence_overlap = all_occurrence_overlap(database_path, train_shas, test_shas)

    corr_rows = correlation_rows(records)
    result_rows, coefficient_tables, importance_tables = evaluate_groups(
        records, train_indices, test_indices
    )

    output_dir.mkdir(parents=True, exist_ok=True)
    figures = output_dir / "figures"
    write_csv(output_dir / "results.csv", result_rows)
    write_csv(output_dir / "correlations.csv", corr_rows)

    coefficient_flat = []
    for key, rows in sorted(coefficient_tables.items()):
        group_id, target_transform, model_name = key.split("_", 2)
        for row in rows:
            coefficient_flat.append(
                {
                    "feature_group": group_id,
                    "target_transform": target_transform,
                    "model": model_name,
                    **row,
                }
            )
    write_csv(output_dir / "standardized_coefficients.csv", coefficient_flat)

    importance_flat = []
    for key, rows in sorted(importance_tables.items()):
        group_id, target_transform, model_name = key.split("_", 2)
        for row in rows:
            importance_flat.append(
                {
                    "feature_group": group_id,
                    "target_transform": target_transform,
                    "model": model_name,
                    **row,
                }
            )
    write_csv(output_dir / "permutation_importance.csv", importance_flat)

    frame_path = output_dir / "analysis_frame.csv"
    write_csv(
        frame_path,
        [
            {
                key: record[key]
                for key in (
                    "file_sha",
                    "copy_count",
                    "earliest_repo",
                    "earliest_path",
                    "discovered_at",
                    *TRADITIONAL_FEATURES,
                    *NLP_NUMERIC_FEATURES,
                    "inferred_language",
                    *REPO_METADATA_NUMERIC,
                    *REPO_METADATA_CATEGORICAL,
                )
            }
            for record in records
        ],
    )

    plot_correlation_heatmap(corr_rows, figures / "correlation_heatmap.png")
    plot_model_comparison(result_rows, "raw", figures / "model_comparison_raw.png")
    plot_model_comparison(result_rows, "log1p", figures / "model_comparison_log1p.png")
    for group_id in FEATURE_GROUPS:
        key = f"{group_id}_raw_RandomForest"
        plot_feature_importance(
            importance_tables.get(key, []),
            f"Group {group_id} RF permutation importance",
            figures / f"feature_importance_group_{group_id}.png",
        )

    summary = summarize_best(result_rows)
    report = {
        "status": "exploratory; not a team-approved research analysis",
        "hypothesis": (
            "Investigate whether repository popularity explains skill reuse "
            "(copy count) better than traditional or NLP skill characteristics"
        ),
        "unit": (
            "one row per distinct file_sha with earliest observed repository metadata"
        ),
        "inputs": provenance,
        "split": {
            "method": "GroupShuffleSplit on earliest_repo",
            "seed": SEED,
            "test_fraction": TEST_SIZE,
            "training_hashes": int(len(train_indices)),
            "test_hashes": int(len(test_indices)),
            "training_earliest_repos": len(train_repos),
            "test_earliest_repos": len(test_repos),
            "shared_earliest_repos": 0,
        },
        "all_occurrence_repository_overlap": occurrence_overlap,
        "feature_groups": {
            group_id: {
                "label": spec["label"],
                "numeric": list(spec["numeric"]),
                "categorical": list(spec["categorical"]),
            }
            for group_id, spec in FEATURE_GROUPS.items()
        },
        "models": list(MODEL_BUILDERS),
        "target_transforms": ["raw", "log1p"],
        "metrics_scale": "original copy_count",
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
            "standardized_coefficients_csv": str(
                output_dir / "standardized_coefficients.csv"
            ),
            "permutation_importance_csv": str(
                output_dir / "permutation_importance.csv"
            ),
            "analysis_frame_csv": str(frame_path),
            "figures": str(figures),
        },
        "limitations": [
            "Copy count is a snapshot reuse proxy, not a quality label.",
            "Repository stars and forks are contemporaneous sample metadata.",
            "Earliest discovery selects one repository per skill; other copies are ignored for predictors.",
            "GroupShuffleSplit on earliest_repo yields zero shared earliest repositories between train and test.",
            (
                "All-occurrence repository overlap remains: "
                f"{occurrence_overlap['shared_repos']} repositories appear among both "
                "train and test skill occurrence sets; "
                f"{occurrence_overlap['test_skills_touching_shared_repos']}/"
                f"{len(test_shas)} test skills and "
                f"{occurrence_overlap['train_skills_touching_shared_repos']}/"
                f"{len(train_shas)} train skills touch a shared repository via "
                "any occurrence. Dependence across partitions is therefore not "
                "fully eliminated."
            ),
            "is_fork was constant zero among complete earliest repositories and was omitted as a predictor.",
            "Median DummyRegressor often wins MAE on this skewed count distribution; compare RMSE and R2 as well.",
            "Single holdout split; no cross-validation. Associations are exploratory pending team approval.",
            "This remains an exploratory association pending team approval.",
        ],
        "scikit_learn_version": sklearn.__version__,
        "raw_skill_text_included": False,
    }
    overlap_path = output_dir / "overlap_stats.json"
    overlap_path.write_text(
        json.dumps(
            {
                "split": report["split"],
                "all_occurrence_repositories": occurrence_overlap,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    report_path = output_dir / "report.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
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
        default=Path("outputs/popularity-regression"),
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
        f"Evaluated {report['inputs']['eligible_hashes']} hashes across "
        f"{len(FEATURE_GROUPS)} feature groups; wrote {args.output_dir}"
    )


if __name__ == "__main__":
    main()
