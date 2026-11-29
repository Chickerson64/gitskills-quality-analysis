"""Binary classification companion to the popularity regression experiment.

Predict whether a skill is reused (copy_count > 1) versus singleton
(copy_count = 1), using the same analysis frame, feature groups A–H, and
earliest-repository grouped holdout as the regression pipeline.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    balanced_accuracy_score,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from gitskills_quality.popularity_regression import (
    FEATURE_GROUPS,
    N_PERMUTATIONS,
    SEED,
    TEST_SIZE,
    all_occurrence_overlap,
    build_analysis_frame,
    make_matrix,
    write_csv,
)

MODEL_BUILDERS = {
    "DummyClassifier": lambda: DummyClassifier(strategy="most_frequent"),
    "LogisticRegression": lambda: LogisticRegression(
        max_iter=1000,
        class_weight="balanced",
        random_state=SEED,
    ),
    "RandomForest": lambda: RandomForestClassifier(
        n_estimators=200,
        min_samples_leaf=2,
        class_weight="balanced",
        random_state=SEED,
        n_jobs=1,
    ),
    "GradientBoosting": lambda: GradientBoostingClassifier(random_state=SEED),
}


def binary_label(copy_count: int) -> int:
    return 0 if copy_count == 1 else 1


def build_pipeline(numeric_count: int, categorical_count: int, model_name: str):
    transformers = []
    if numeric_count:
        if model_name == "LogisticRegression":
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
            ("classifier", MODEL_BUILDERS[model_name]()),
        ]
    )


def positive_scores(pipeline: Pipeline, x_test) -> np.ndarray:
    classifier = pipeline.named_steps["classifier"]
    if hasattr(classifier, "predict_proba"):
        probabilities = pipeline.predict_proba(x_test)
        classes = list(classifier.classes_)
        if 1 in classes:
            return probabilities[:, classes.index(1)]
        return np.zeros(len(x_test), dtype=float)
    if hasattr(classifier, "decision_function"):
        return np.asarray(pipeline.decision_function(x_test), dtype=float)
    predictions = pipeline.predict(x_test)
    return np.asarray(predictions, dtype=float)


def classification_metrics(y_true, y_pred, y_score) -> dict:
    matrix = confusion_matrix(y_true, y_pred, labels=[0, 1])
    tn, fp, fn, tp = (int(value) for value in matrix.ravel())
    metrics = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "balanced_accuracy": float(balanced_accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, zero_division=0)),
        "tn": tn,
        "fp": fp,
        "fn": fn,
        "tp": tp,
    }
    if len(np.unique(y_true)) < 2:
        metrics["roc_auc"] = float("nan")
        metrics["pr_auc"] = float("nan")
    else:
        metrics["roc_auc"] = float(roc_auc_score(y_true, y_score))
        metrics["pr_auc"] = float(average_precision_score(y_true, y_score))
    return metrics


def evaluate_groups(records, train_indices, test_indices):
    y = np.asarray(
        [binary_label(record["copy_count"]) for record in records], dtype=int
    )
    y_train = y[train_indices]
    y_test = y[test_indices]
    result_rows = []
    curve_payload = {}
    importance_tables = {}

    for group_id, spec in FEATURE_GROUPS.items():
        numeric = spec["numeric"]
        categorical = spec["categorical"]
        matrix, _ = make_matrix(records, numeric, categorical)
        x_train = matrix[train_indices]
        x_test = matrix[test_indices]

        for model_name in MODEL_BUILDERS:
            pipeline = build_pipeline(len(numeric), len(categorical), model_name)
            if model_name == "GradientBoosting":
                # Emphasize the minority class without full hyperparameter search.
                sample_weight = np.where(
                    y_train == 1,
                    (y_train == 0).sum() / max((y_train == 1).sum(), 1),
                    1.0,
                )
                pipeline.fit(x_train, y_train, classifier__sample_weight=sample_weight)
            else:
                pipeline.fit(x_train, y_train)

            y_pred = pipeline.predict(x_test)
            y_score = positive_scores(pipeline, x_test)
            metrics = classification_metrics(y_test, y_pred, y_score)
            result_rows.append(
                {
                    "feature_group": group_id,
                    "feature_group_label": spec["label"],
                    "model": model_name,
                    "n_train": int(len(train_indices)),
                    "n_test": int(len(test_indices)),
                    "n_features_numeric": len(numeric),
                    "n_features_categorical": len(categorical),
                    "train_positive_rate": float(y_train.mean()),
                    "test_positive_rate": float(y_test.mean()),
                    **metrics,
                }
            )

            if len(np.unique(y_test)) == 2:
                fpr, tpr, _ = roc_curve(y_test, y_score)
                precision, recall, _ = precision_recall_curve(y_test, y_score)
                curve_payload[f"{group_id}_{model_name}"] = {
                    "fpr": fpr.tolist(),
                    "tpr": tpr.tolist(),
                    "precision": precision.tolist(),
                    "recall": recall.tolist(),
                }

            if model_name == "RandomForest":
                importance = permutation_importance(
                    pipeline,
                    x_test,
                    y_test,
                    n_repeats=N_PERMUTATIONS,
                    random_state=SEED,
                    n_jobs=1,
                    scoring="average_precision",
                )
                names = [*numeric, *categorical]
                rows = [
                    {
                        "feature": name,
                        "importance_mean": float(importance.importances_mean[index]),
                        "importance_std": float(importance.importances_std[index]),
                    }
                    for index, name in enumerate(names)
                ]
                rows.sort(key=lambda row: row["importance_mean"], reverse=True)
                importance_tables[group_id] = rows

    return result_rows, curve_payload, importance_tables, y_test


def plot_roc_curves(curve_payload, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 5))
    for group_id in FEATURE_GROUPS:
        key = f"{group_id}_RandomForest"
        if key not in curve_payload:
            continue
        payload = curve_payload[key]
        ax.plot(payload["fpr"], payload["tpr"], label=f"Group {group_id}")
    ax.plot([0, 1], [0, 1], linestyle="--", color="gray", linewidth=1)
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title("ROC curves (Random Forest by feature group)")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_pr_curves(curve_payload, baseline_rate: float, path: Path) -> None:
    fig, ax = plt.subplots(figsize=(7, 5))
    for group_id in FEATURE_GROUPS:
        key = f"{group_id}_RandomForest"
        if key not in curve_payload:
            continue
        payload = curve_payload[key]
        ax.plot(payload["recall"], payload["precision"], label=f"Group {group_id}")
    ax.axhline(
        baseline_rate,
        linestyle="--",
        color="gray",
        linewidth=1,
        label=f"Prevalence ({baseline_rate:.3f})",
    )
    ax.set_xlabel("Recall")
    ax.set_ylabel("Precision")
    ax.set_title("Precision-recall curves (Random Forest by feature group)")
    ax.legend(fontsize=8)
    ax.grid(True, alpha=0.3)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_metric_comparison(result_rows, path: Path) -> None:
    groups = list(FEATURE_GROUPS)
    models = list(MODEL_BUILDERS)
    metrics = ("balanced_accuracy", "f1", "roc_auc", "pr_auc")
    fig, axes = plt.subplots(2, 2, figsize=(11, 8), sharex=True)
    for axis, metric in zip(axes.ravel(), metrics, strict=True):
        for model_name in models:
            values = []
            for group_id in groups:
                match = next(
                    row
                    for row in result_rows
                    if row["feature_group"] == group_id and row["model"] == model_name
                )
                values.append(match[metric])
            axis.plot(groups, values, marker="o", label=model_name)
        axis.set_title(metric)
        axis.set_xlabel("Feature group")
        axis.grid(True, alpha=0.3)
    axes[0, 0].legend(fontsize=7)
    fig.suptitle("Binary reuse classification metrics by feature group")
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
    ax.set_xlabel("Permutation importance (PR-AUC increase)")
    ax.set_title(title)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def summarize_best(result_rows):
    non_dummy = [row for row in result_rows if row["model"] != "DummyClassifier"]
    return {
        "best_balanced_accuracy": max(
            non_dummy, key=lambda row: row["balanced_accuracy"]
        ),
        "best_f1": max(non_dummy, key=lambda row: row["f1"]),
        "best_roc_auc": max(non_dummy, key=lambda row: row["roc_auc"]),
        "best_pr_auc": max(non_dummy, key=lambda row: row["pr_auc"]),
        "best_balanced_accuracy_by_group": {
            group_id: max(
                [row for row in non_dummy if row["feature_group"] == group_id],
                key=lambda row: row["balanced_accuracy"],
            )
            for group_id in FEATURE_GROUPS
        },
    }


def generate(
    skills_path: Path,
    traditional_path: Path,
    jev_path: Path,
    jev_quality_path: Path,
    database_path: Path,
    output_dir: Path,
):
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

    result_rows, curve_payload, importance_tables, y_test = evaluate_groups(
        records, train_indices, test_indices
    )
    summary = summarize_best(result_rows)

    output_dir.mkdir(parents=True, exist_ok=True)
    figures = output_dir / "figures"
    write_csv(output_dir / "results.csv", result_rows)

    importance_flat = []
    for group_id, rows in sorted(importance_tables.items()):
        for row in rows:
            importance_flat.append({"feature_group": group_id, **row})
    write_csv(output_dir / "permutation_importance.csv", importance_flat)

    (output_dir / "curves.json").write_text(
        json.dumps(curve_payload) + "\n", encoding="utf-8"
    )
    overlap_path = output_dir / "overlap_stats.json"
    overlap_path.write_text(
        json.dumps(
            {
                "split": {
                    "method": "GroupShuffleSplit on earliest_repo",
                    "seed": SEED,
                    "test_fraction": TEST_SIZE,
                    "training_hashes": int(len(train_indices)),
                    "test_hashes": int(len(test_indices)),
                    "shared_earliest_repos": 0,
                },
                "all_occurrence_repositories": occurrence_overlap,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )

    plot_metric_comparison(result_rows, figures / "metric_comparison.png")
    plot_roc_curves(curve_payload, figures / "roc_curves_random_forest.png")
    plot_pr_curves(
        curve_payload,
        float(y_test.mean()),
        figures / "pr_curves_random_forest.png",
    )
    for group_id in FEATURE_GROUPS:
        plot_feature_importance(
            importance_tables.get(group_id, []),
            f"Group {group_id} RF permutation importance",
            figures / f"feature_importance_group_{group_id}.png",
        )

    labels = np.asarray(
        [binary_label(record["copy_count"]) for record in records], dtype=int
    )
    report = {
        "status": "exploratory; not a team-approved research analysis",
        "task": "binary reuse classification (copy_count > 1)",
        "label_definition": {
            "0": "copy_count = 1",
            "1": "copy_count > 1",
        },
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
            "comparable_to": "popularity_regression",
        },
        "class_balance": {
            "eligible_hashes": len(records),
            "positive_count": int(labels.sum()),
            "negative_count": int(len(labels) - labels.sum()),
            "positive_rate": float(labels.mean()),
            "imbalance_handling": [
                "DummyClassifier most_frequent baseline",
                "LogisticRegression class_weight=balanced",
                "RandomForest class_weight=balanced",
                "GradientBoosting inverse-frequency sample_weight",
                "Report balanced accuracy, F1, ROC-AUC, and PR-AUC",
            ],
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
        "summary": {
            key: {
                "feature_group": payload["feature_group"],
                "model": payload["model"],
                "balanced_accuracy": payload["balanced_accuracy"],
                "f1": payload["f1"],
                "roc_auc": payload["roc_auc"],
                "pr_auc": payload["pr_auc"],
                "accuracy": payload["accuracy"],
            }
            if key != "best_balanced_accuracy_by_group"
            else {
                group_id: {
                    "model": row["model"],
                    "balanced_accuracy": row["balanced_accuracy"],
                    "f1": row["f1"],
                    "roc_auc": row["roc_auc"],
                    "pr_auc": row["pr_auc"],
                }
                for group_id, row in payload.items()
            }
            for key, payload in summary.items()
        },
        "outputs": {
            "results_csv": str(output_dir / "results.csv"),
            "permutation_importance_csv": str(
                output_dir / "permutation_importance.csv"
            ),
            "curves_json": str(output_dir / "curves.json"),
            "overlap_stats_json": str(overlap_path),
            "figures": str(figures),
        },
        "limitations": [
            "Binary reuse label is a snapshot proxy, not a quality label.",
            "Repository stars and forks are contemporaneous sample metadata.",
            "Earliest discovery selects one repository per skill for predictors.",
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
            "Class imbalance is addressed with class weights / sample weights and imbalance-aware metrics, not with resampling or tuning.",
            "Single holdout split; no cross-validation or hyperparameter search.",
            "This remains an exploratory association pending team approval.",
        ],
        "scikit_learn_version": sklearn.__version__,
        "raw_skill_text_included": False,
        "previous_regression_unchanged": True,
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
        default=Path("outputs/popularity-classification"),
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
        f"Classified {report['inputs']['eligible_hashes']} hashes across "
        f"{len(FEATURE_GROUPS)} feature groups; wrote {args.output_dir}"
    )


if __name__ == "__main__":
    main()
