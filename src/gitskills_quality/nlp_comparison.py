"""Verify saved synthetic pilot artifacts and render Jev/Laya comparisons."""

import argparse
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from gitskills_quality.nlp_models import estimate_jev_cost_usd
from gitskills_quality.nlp_pilot import write_json
from gitskills_quality.nlp_sensitivity import compare_variants, summarize

SPLITS = ("development", "frozen_check")
LABELS = {
    "original": "Original",
    "concrete": "Concrete",
    "reversed": "Reversed",
    "normalized": "Normalized",
    "original_joint": "Original joint",
}
MODELS = ("Laya", "Jev")


def load_artifact(path):
    raw = path.read_bytes()
    artifact = json.loads(raw)
    rows = {}
    for row in artifact["cases"]:
        key = tuple(row[field] for field in ("split", "pair", "variant", "side"))
        if (
            key in rows
            or hashlib.sha256(row["text"].encode()).hexdigest() != row["input_sha256"]
        ):
            raise ValueError(
                f"{path.name} contains a duplicate case or incorrect input hash"
            )
        rows[key] = row
    return artifact, rows, hashlib.sha256(raw).hexdigest()


def verify_and_compare(paths):
    plan, expected, plan_sha = load_artifact(paths["plan"])
    if plan["model"] is not None or len(expected) != 180:
        raise ValueError("Expected the frozen, unscored 180-case plan")
    working = {}
    report = {"plan_sha256": plan_sha, "models": {}, "agreement": {}}
    for name in MODELS:
        artifact, rows, sha = load_artifact(paths[name])
        if rows.keys() != expected.keys():
            raise ValueError(f"{name} does not contain the complete matched schedule")
        for key, row in rows.items():
            for field in (
                "text",
                "input_sha256",
                "construct",
                "questions",
                "payload_questions",
            ):
                if row[field] != expected[key][field]:
                    raise ValueError(f"{name} differs from plan on {key} {field}")
            if ("answer" in row) == ("error" in row):
                raise ValueError(f"{name} has an ambiguous outcome on {key}")
            if not math.isfinite(row["seconds"]) or row["seconds"] < 0:
                raise ValueError(f"{name} has invalid timing on {key}")
            if "answer" in row:
                answer = row["answer"]
                if type(answer["choice"]) is not int or answer["choice"] not in (
                    0,
                    1,
                    2,
                ):
                    raise ValueError(f"{name} has an invalid choice on {key}")
                if "probabilities" in answer:
                    p = answer["probabilities"]
                    if (
                        len(p) != 3
                        or not all(0 <= x <= 1 for x in p)
                        or not math.isclose(sum(p), 1, abs_tol=0.002)
                    ):
                        raise ValueError(f"{name} has invalid probabilities on {key}")
                    expectation = sum(i * x for i, x in enumerate(p)) / sum(p)
                    if not math.isclose(
                        expectation, answer["ordinal_expectation"], abs_tol=1e-8
                    ):
                        raise ValueError(
                            f"{name} has an inconsistent probability expectation on {key}"
                        )
        values = list(rows.values())
        timings = sorted(row["seconds"] for row in values)
        observed = summarize(values)
        contrasts = compare_variants(values)
        # JSON stringifies integer keys in histograms.
        if (
            json.loads(json.dumps(observed)) != artifact["summary"]
            or contrasts != artifact["matched_variant_changes"]
        ):
            raise ValueError(f"{name} stored summaries do not match case-level results")
        meters = [
            row["provider_input_tokens"]
            for row in values
            if row.get("provider_input_tokens") is not None
        ]
        if any(type(value) is not int or value < 0 for value in meters):
            raise ValueError("Invalid provider token meter")
        answers = {key: row["answer"] for key, row in rows.items() if "answer" in row}
        working[name] = answers
        results = {
            "artifact_sha256": sha,
            "model": artifact["model"],
            "scheduled": len(rows),
            "successful": len(answers),
            "errors": Counter(row["error"] for row in values if "error" in row),
            "probability_coverage": sum("probabilities" in a for a in answers.values()),
            "median_seconds": median(timings),
            "p95_seconds": timings[math.ceil(0.95 * len(timings)) - 1],
            "total_call_seconds": sum(timings),
            "metered_calls": len(meters),
            "metered_input_tokens": sum(meters) if meters else None,
            "metered_price_usd": estimate_jev_cost_usd(sum(meters)) if meters else None,
            "matched_variant_changes": contrasts,
            "direction_and_distributions": observed,
        }
        if (
            name == "Jev"
            and len(meters) == len(rows)
            and not math.isclose(
                results["metered_price_usd"],
                artifact["jev_metered_or_reserved_usd"],
                abs_tol=1e-10,
            )
        ):
            raise ValueError("Jev metered cost does not reconcile")
        report["models"][name] = results
    for split in SPLITS:
        report["agreement"][split] = {}
        for variant in LABELS:
            shared = [
                key
                for key in expected
                if key[0] == split
                and key[2] == variant
                and all(key in answers for answers in working.values())
            ]
            report["agreement"][split][variant] = {
                "matched": len(shared),
                "equal_choice": sum(
                    working["Laya"][key]["choice"] == working["Jev"][key]["choice"]
                    for key in shared
                ),
            }
    return report


def save(figure, output):
    FigureCanvasAgg(figure)
    for extension in ("png", "svg"):
        figure.savefig(output.with_suffix(f".{extension}"), dpi=180, facecolor="white")


def render(report, output):
    displayed = ("original", "concrete", "reversed", "normalized")
    figure = Figure(figsize=(11, 6.6), layout="constrained")
    figure.suptitle(
        "Jev and Laya respond differently to synthetic instruction changes",
        fontweight="bold",
        fontsize=16,
    )
    for index, split in enumerate(SPLITS):
        for j, (field, title) in enumerate(
            (
                ("choice_direction", "Selected rating"),
                ("expectation_direction", "Probability-weighted rank"),
            )
        ):
            ax = figure.add_subplot(2, 2, index * 2 + j + 1)
            ax.set_title(
                f"{'Development' if index == 0 else 'Frozen synthetic check'} · {title}",
                loc="left",
                fontsize=10,
            )
            for i, rubric in enumerate(displayed):
                for offset, model in ((-0.19, "Laya"), (0.19, "Jev")):
                    counts = report["models"][model]["direction_and_distributions"][
                        rubric
                    ][split][field]
                    left = 0
                    for direction, color, label in (
                        (1, "#007c78", "Expected direction"),
                        (0, "#cbd5e1", "Tie"),
                        (-1, "#ba5435", "Opposite direction"),
                    ):
                        n = counts.get(direction, 0)
                        ax.barh(
                            i + offset,
                            n,
                            left=left,
                            height=0.32,
                            color=color,
                            label=label if i == 0 and model == "Laya" else None,
                        )
                        if n:
                            ax.text(
                                left + n / 2,
                                i + offset,
                                str(n),
                                ha="center",
                                va="center",
                                fontsize=8,
                                color="#172d3e" if direction == 0 else "white",
                            )
                        left += n
            ax.set_yticks(range(len(displayed)), [LABELS[key] for key in displayed])
            ax.invert_yaxis()
            ax.set_xlim(0, 12 if index == 0 else 6)
            ax.set_xlabel("Synthetic pairs · Laya upper bar, Jev lower bar", fontsize=9)
            ax.spines[["top", "right"]].set_visible(False)
            if index == j == 0:
                ax.legend(
                    loc="lower center",
                    bbox_to_anchor=(0.5, -0.35),
                    ncol=3,
                    frameon=False,
                    fontsize=8,
                )
    save(figure, output / "directional-sensitivity")

    figure = Figure(figsize=(10.8, 4.2), layout="constrained")
    figure.suptitle(
        "How often the same instruction received a different rating",
        fontweight="bold",
        fontsize=15,
    )
    contrasts = {
        "original_vs_concrete": "Rubric wording",
        "original_vs_original_joint": "Single vs. joint questions",
        "concrete_vs_reversed": "Option order",
        "concrete_vs_normalized": "Markdown normalization",
    }
    for index, split in enumerate(SPLITS):
        ax = figure.add_subplot(1, 2, index + 1)
        ax.set_title(
            "Development cases" if index == 0 else "Frozen synthetic checks", loc="left"
        )
        for i, contrast in enumerate(contrasts):
            for offset, model, color in (
                (-0.18, "Laya", "#315c85"),
                (0.18, "Jev", "#007c78"),
            ):
                result = report["models"][model]["matched_variant_changes"][contrast][
                    split
                ]
                width = 100 * result["changed"] / result["paired"]
                ax.barh(
                    i + offset,
                    width,
                    height=0.31,
                    color=color,
                    label=model if i == 0 else None,
                )
                ax.text(
                    width + 2,
                    i + offset,
                    f"{result['changed']}/{result['paired']}",
                    va="center",
                    fontsize=9,
                )
        ax.set_yticks(range(len(contrasts)), list(contrasts.values()))
        ax.invert_yaxis()
        ax.set_xlim(0, 105)
        ax.set_xlabel("Cases that changed (%)")
        ax.spines[["top", "right"]].set_visible(False)
        ax.legend(loc="lower right", frameon=False)
    save(figure, output / "rating-stability")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path("outputs/issue7"))
    args = parser.parse_args()
    report = verify_and_compare(
        {
            "plan": args.directory / "sensitivity-plan.json",
            "Laya": args.directory / "sensitivity-laya-final.json",
            "Jev": args.directory / "sensitivity-jev.json",
        }
    )
    output = args.directory / "comparison"
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "summary.json", report)
    render(report, output)


if __name__ == "__main__":
    main()
