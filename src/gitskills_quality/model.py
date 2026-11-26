"""Explore regression models for observed copy and repository counts."""

import argparse
import csv
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

BASE_NUMERIC_FEATURES = (
    "file_bytes",
    "characters",
    "physical_lines",
    "nonblank_lines",
    "body_chars",
)
OPTIONAL_NUMERIC_FEATURES = {
    "traditional": ("frontmatter_valid",),
    "jev": (
        "activation_clarity_score_0_1",
        "instruction_actionability_score_0_1",
        "prose_readability_score_0_1",
    ),
    "jev_quality": (
        "failure_recovery_score_0_1",
        "safety_boundaries_score_0_1",
        "state_repeatability_score_0_1",
        "navigability_score_0_1",
        "cohesion_score_0_1",
        "modularity_composability_score_0_1",
    ),
}
TARGETS = {
    "copy_count": "Observed repository-path occurrences per distinct file hash",
    "repository_count": "Observed distinct repositories per distinct file hash",
}
SEED = 17
TEST_SIZE = 0.2


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if not reader.fieldnames or "file_sha" not in reader.fieldnames:
            raise ValueError(f"{path}: CSV must have a file_sha column")
        rows = list(reader)
    indexed = {}
    for row in rows:
        file_sha = row["file_sha"]
        if not file_sha or file_sha in indexed:
            raise ValueError(f"{path}: missing or duplicate file_sha")
        indexed[file_sha] = row
    return indexed, tuple(reader.fieldnames)


def numeric_value(value, field, file_sha):
    if value is None or value.strip() == "":
        return None
    try:
        number = float(value)
    except ValueError as error:
        raise ValueError(f"{file_sha}: {field} must be numeric") from error
    if not math.isfinite(number):
        raise ValueError(f"{file_sha}: {field} must be finite")
    return number


def load_dataset(
    skills_path, traditional_path=None, jev_path=None, jev_quality_path=None
):
    skills, skill_fields = read_csv(skills_path)
    missing = set((*BASE_NUMERIC_FEATURES, *TARGETS)) - set(skill_fields)
    if missing:
        raise ValueError(
            f"{skills_path}: missing required columns: {', '.join(sorted(missing))}"
        )

    optional_sources = []
    for kind, path in (
        ("traditional", traditional_path),
        ("jev", jev_path),
        ("jev_quality", jev_quality_path),
    ):
        if path is None:
            continue
        rows, fields = read_csv(path)
        unknown = set(rows) - set(skills)
        if unknown:
            raise ValueError(f"{path}: contains hashes absent from {skills_path}")
        source_features = tuple(
            field for field in OPTIONAL_NUMERIC_FEATURES[kind] if field in fields
        )
        if kind in {"jev", "jev_quality"} and "inferred_language" in fields:
            source_features += ("inferred_language",)
        for file_sha, row in rows.items():
            if (
                "inferred_language" in source_features
                and skills[file_sha].get("inferred_language")
                and row.get("inferred_language")
                and skills[file_sha]["inferred_language"] != row["inferred_language"]
            ):
                raise ValueError(f"{file_sha}: Jev language labels do not match")
            skills[file_sha].update(
                {field: row.get(field) for field in source_features}
            )
        optional_sources.append((kind, path, source_features, len(rows)))

    numeric_features = list(BASE_NUMERIC_FEATURES)
    categorical_features = []
    for kind, _, features, _ in optional_sources:
        for feature in features:
            if feature == "inferred_language":
                if feature not in categorical_features:
                    categorical_features.append(feature)
            else:
                numeric_features.append(feature)

    records = []
    for file_sha, row in skills.items():
        if len(file_sha) != 40 or any(
            character not in "0123456789abcdef" for character in file_sha
        ):
            raise ValueError(f"{file_sha}: expected a lowercase Git blob hash")
        record = {"file_sha": file_sha}
        for field in (*numeric_features, *TARGETS):
            record[field] = numeric_value(row.get(field), field, file_sha)
        record["inferred_language"] = (
            row.get("inferred_language", "").strip() or "unknown"
        )
        for target in TARGETS:
            value = record[target]
            if value is None or value < 1 or not value.is_integer():
                raise ValueError(f"{file_sha}: {target} must be a positive integer")
        if record["repository_count"] > record["copy_count"]:
            raise ValueError(f"{file_sha}: repository_count exceeds copy_count")
        records.append(record)

    if len(records) < 10:
        raise ValueError("At least 10 distinct hashes are required for a holdout")
    for feature in numeric_features:
        if all(record[feature] is None for record in records):
            raise ValueError(f"No usable values for feature {feature}")

    provenance = {
        "skills_csv": file_provenance(skills_path, len(skills)),
        "optional_inputs": {
            kind: {
                **file_provenance(path, row_count),
                "features": list(features),
                "matched_hashes": row_count,
                "hash_coverage": row_count / len(skills),
            }
            for kind, path, features, row_count in optional_sources
        },
    }
    return records, numeric_features, categorical_features, provenance


def file_provenance(path, row_count):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return {
        "path": str(path),
        "sha256": digest.hexdigest(),
        "row_count": row_count,
    }


def make_features(records, numeric_features, categorical_features):
    columns = [*numeric_features, *categorical_features]
    return np.asarray(
        [[record[column] for column in columns] for record in records],
        dtype=object,
    )


def make_model(numeric_count, has_language):
    transformers = [
        (
            "numeric",
            SimpleImputer(strategy="median", add_indicator=True),
            list(range(numeric_count)),
        )
    ]
    if has_language:
        transformers.append(
            (
                "language",
                OneHotEncoder(handle_unknown="ignore"),
                [numeric_count],
            )
        )
    preprocess = ColumnTransformer(transformers)
    return Pipeline(
        [
            ("preprocess", preprocess),
            (
                "regressor",
                RandomForestRegressor(
                    n_estimators=200,
                    min_samples_leaf=2,
                    random_state=SEED,
                    n_jobs=1,
                ),
            ),
        ]
    )


def regression_metrics(observed, predicted):
    return {
        "mae": float(mean_absolute_error(observed, predicted)),
        "rmse": float(math.sqrt(mean_squared_error(observed, predicted))),
        "r2": float(r2_score(observed, predicted)),
    }


def generate(
    skills_path,
    output_dir,
    traditional_path=None,
    jev_path=None,
    jev_quality_path=None,
):
    records, numeric_features, categorical_features, provenance = load_dataset(
        skills_path, traditional_path, jev_path, jev_quality_path
    )
    indices = np.arange(len(records))
    train_indices, test_indices = train_test_split(
        indices, test_size=TEST_SIZE, random_state=SEED
    )
    features = make_features(records, numeric_features, categorical_features)
    model = make_model(len(numeric_features), bool(categorical_features))

    report = {
        "status": "exploratory; not a team-approved research analysis",
        "inputs": provenance,
        "unit": "one row per distinct file_sha",
        "eligible_hashes": len(records),
        "split": {
            "method": "random distinct-hash holdout",
            "seed": SEED,
            "test_fraction": TEST_SIZE,
            "training_hashes": len(train_indices),
            "test_hashes": len(test_indices),
        },
        "features": {
            "numeric": numeric_features,
            "categorical": categorical_features,
            "excluded": [
                "file_sha",
                "copy_count and derived reuse counts",
                "repository_count",
                "retrospective path age and touch counts",
                "Jev confidence and probability fields",
            ],
        },
        "imputation": "numeric training-set medians with missingness indicators",
        "models": {
            "baseline": "training-set median (DummyRegressor)",
            "regressor": {
                "type": "RandomForestRegressor",
                "n_estimators": 200,
                "min_samples_leaf": 2,
                "random_state": SEED,
                "n_jobs": 1,
            },
        },
        "targets": {},
        "limitations": [
            "Copy and repository counts are snapshot reuse proxies, not direct quality labels.",
            "The sample contains selected hashes and repository counts are conditional on that sample.",
            "Distinct hashes in a random split can still share repositories or related content.",
            "This is a contemporaneous association, not a time-ordered forecast.",
            "Jev scores are exploratory and not validated quality labels.",
            "Path history is incomplete and retrospective, so it is excluded as a predictor.",
        ],
        "raw_skill_text_included": False,
    }
    predictions = []
    for target, description in TARGETS.items():
        observed_train = np.asarray(
            [records[index][target] for index in train_indices], dtype=float
        )
        observed_test = np.asarray(
            [records[index][target] for index in test_indices], dtype=float
        )
        baseline = DummyRegressor(strategy="median")
        baseline.fit(np.zeros((len(train_indices), 1)), observed_train)
        baseline_predictions = baseline.predict(np.zeros((len(test_indices), 1)))

        model.fit(features[train_indices], observed_train)
        model_predictions = model.predict(features[test_indices])
        report["targets"][target] = {
            "definition": description,
            "training_median": float(np.median(observed_train)),
            "baseline": regression_metrics(observed_test, baseline_predictions),
            "random_forest": regression_metrics(observed_test, model_predictions),
        }
        for index, actual, baseline_prediction, model_prediction in zip(
            test_indices,
            observed_test,
            baseline_predictions,
            model_predictions,
            strict=True,
        ):
            predictions.append(
                {
                    "file_sha": records[index]["file_sha"],
                    "target": target,
                    "observed": actual,
                    "median_baseline_prediction": baseline_prediction,
                    "random_forest_prediction": model_prediction,
                }
            )

    report["scikit_learn_version"] = sklearn.__version__
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "model_metrics.json"
    report_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    predictions_path = output_dir / "test_predictions.csv"
    with predictions_path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(predictions[0]))
        writer.writeheader()
        writer.writerows(predictions)
    return report_path, predictions_path, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--skills-csv",
        type=Path,
        default=Path("outputs/phase1/skill_metrics.csv"),
    )
    parser.add_argument("--traditional-csv", type=Path)
    parser.add_argument("--jev-csv", type=Path)
    parser.add_argument("--jev-quality-csv", type=Path)
    parser.add_argument("--output-dir", type=Path, default=Path("outputs/model"))
    args = parser.parse_args()
    try:
        report_path, predictions_path, report = generate(
            args.skills_csv,
            args.output_dir,
            args.traditional_csv,
            args.jev_csv,
            args.jev_quality_csv,
        )
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(1, f"{error}\n")
    print(
        f"Evaluated {report['eligible_hashes']} hashes; saved "
        f"{report_path} and {predictions_path}"
    )


if __name__ == "__main__":
    main()
