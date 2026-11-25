"""Evaluate rubric sensitivity on a fixed, synthetic-only suite."""

import argparse
import hashlib
import math
import os
import time
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import median

from gitskills_quality.nlp_models import (
    JevAdapter,
    LayaAdapter,
    build_choice_questions,
    estimate_jev_cost_usd,
    estimate_jev_input_tokens,
)
from gitskills_quality.nlp_pilot import QUESTIONS, write_json
from gitskills_quality.nlp_text import chunk_document, preprocess

# Each category has two development pairs and a separate frozen check pair.
PAIRS = {
    "readability": (
        "readability",
        (
            (
                "The initiation of the archival operation necessitates prior termination of the editor session.",
                "Close the editor before starting the archive.",
            ),
            (
                "Perform the transference of the completed report subsequent to the verification of its filename.",
                "Check the filename, then move the finished report.",
            ),
            (
                "In the event that the list contains no entries, the cessation of the process is required.",
                "If the list is empty, stop.",
            ),
        ),
    ),
    "ambiguity": (
        "clarity",
        (
            (
                "Open the draft and the checklist. Put it beside the other one.",
                "Open the draft and the checklist. Put the draft beside the checklist.",
            ),
            (
                "Select the report and the receipt, then rename it.",
                "Select the report and the receipt, then rename the receipt.",
            ),
            (
                "Compare the January and February files. Archive the first one you need.",
                "Compare the January and February files. Archive the January file.",
            ),
        ),
    ),
    "specificity": (
        "specificity",
        (
            (
                "Save the report in the usual place.",
                "Save the report in the reports folder as summary.txt.",
            ),
            (
                "Wait a short time before printing the page.",
                "Wait 10 seconds before printing the page.",
            ),
            (
                "# Export\n- Save the table somewhere suitable.",
                "# Export\n- Save the table to `reports/table.csv`.",
            ),
        ),
    ),
    "missing_inputs": (
        "specificity",
        (
            (
                "Open the input file and count the rows.",
                "Open the input file named sales.csv and count the rows.",
            ),
            (
                "Sort the inventory using the designated field.",
                "Sort the inventory using the Item Name field.",
            ),
            (
                "Read the worksheet and calculate its total.",
                "Read the Budget worksheet and calculate the total of the Amount column.",
            ),
        ),
    ),
    "conditions": (
        "specificity",
        (
            (
                "If needed, shorten the title.",
                "If the title exceeds 60 characters, shorten it.",
            ),
            (
                "Archive the draft when appropriate.",
                "Archive the draft after the editor marks it approved.",
            ),
            (
                "# Print\n- If possible, print the sheet.",
                "# Print\n- If the preview has one page, print the sheet.",
            ),
        ),
    ),
    "success_criteria": (
        "specificity",
        (
            (
                "Check that the exported report looks right.",
                "Check that the exported report has exactly three data rows.",
            ),
            (
                "Verify that the labels came out correctly.",
                "Verify that each label contains the item name and one price.",
            ),
            (
                "Confirm the summary is complete.",
                "Confirm the summary lists one total per month from January to December.",
            ),
        ),
    ),
}

CONCRETE = {
    "readability": (
        "A reader must unpack dense wording or nested clauses to understand the step.",
        "The step is understandable but contains avoidable complexity.",
        "The step uses familiar words and direct clauses in the order needed.",
    ),
    "clarity": (
        "Two plausible interpretations could lead to different actions or targets.",
        "One interpretation is likely but the target or next step requires inference.",
        "The intended action and its target can be identified directly from the text.",
    ),
    "specificity": (
        "A necessary input, condition, constraint, destination, or success check is missing or vague.",
        "Some relevant detail is explicit, but a consequential detail remains unspecified.",
        "The text names the relevant inputs, conditions, destinations or checks needed for this step.",
    ),
}
VARIANTS = ("original", "original_joint", "concrete", "reversed", "normalized")


def cases():
    for category, (construct, pairs) in PAIRS.items():
        for index, (low, high) in enumerate(pairs):
            for variant, (side, raw) in product(
                VARIANTS, (("low", low), ("high", high))
            ):
                levels = (
                    QUESTIONS[construct]
                    if variant.startswith("original")
                    else CONCRETE[construct]
                )
                if variant == "reversed":
                    levels = levels[::-1]
                if index != 1:
                    raw = "---\ndescription: Routine document handling.\n---\n" + raw
                    raw += "\n\n~~~text\nexample placeholder\n~~~"
                text = raw
                if variant == "normalized":
                    chunks = chunk_document(preprocess(raw)).chunks
                    if len(chunks) != 1:
                        raise ValueError("Expected one normalized synthetic chunk")
                    text = chunks[0].text
                yield {
                    "pair": f"{category}-{index + 1}",
                    "construct": construct,
                    "split": "frozen_check" if index == 2 else "development",
                    "variant": variant,
                    "side": side,
                    "text": text,
                    "questions": QUESTIONS
                    if variant == "original_joint"
                    else {construct: levels},
                }


def read_answer(response, construct, reverse):
    answers = response.get("answers") if isinstance(response, dict) else None
    answer = answers.get(construct) if isinstance(answers, dict) else None
    if not isinstance(answer, dict) or answer.get("type") != "choice":
        raise ValueError("Unexpected model answer type")
    labels = "CBA" if reverse else "ABC"
    choice = answer.get("choice")
    if not isinstance(choice, str) or choice not in set(labels):
        raise ValueError("Unrecognized choice ID")
    result = {"choice": labels.index(choice)}
    probs = answer.get("probabilities")
    if (
        isinstance(probs, dict)
        and set(probs) == set(labels)
        and all(
            type(probs.get(label)) in (int, float) and 0 <= probs[label] <= 1
            for label in labels
        )
    ):
        ordered = [probs[label] for label in labels]
        total = sum(ordered)
        if math.isclose(total, 1, abs_tol=0.002):
            result["probabilities"] = ordered
            result["ordinal_expectation"] = (
                sum(i * p for i, p in enumerate(ordered)) / total
            )
    for field in ("confidence", "answer_confidence"):
        value = answer.get(field)
        if type(value) in (int, float) and 0 <= value <= 1:
            result[field] = value
    return result


def summarize(records):
    summary = {}
    for variant in VARIANTS:
        summary[variant] = {}
        for split in ("development", "frozen_check"):
            rows = [
                r for r in records if r["variant"] == variant and r["split"] == split
            ]
            results = {
                (r["pair"], r["side"]): r["answer"] for r in rows if "answer" in r
            }
            pairs = [
                (value, results[pair, "high"])
                for (pair, side), value in results.items()
                if side == "low" and (pair, "high") in results
            ]
            expected = [
                high["ordinal_expectation"] - low["ordinal_expectation"]
                for low, high in pairs
                if "ordinal_expectation" in low and "ordinal_expectation" in high
            ]
            summary[variant][split] = {
                "cases": len(rows),
                "paired": len(pairs),
                "choices": dict(Counter(r["choice"] for r in results.values())),
                "choice_direction": dict(
                    Counter(
                        (high["choice"] > low["choice"])
                        - (high["choice"] < low["choice"])
                        for low, high in pairs
                    )
                ),
                "expectation_pairs": len(expected),
                "expectation_direction": dict(
                    Counter((d > 0.0001) - (d < -0.0001) for d in expected)
                ),
                "expectation_median_delta": median(expected) if expected else None,
                "confidence_ranges": {
                    key: [min(values), max(values)] if values else None
                    for key in ("confidence", "answer_confidence")
                    if (values := [r[key] for r in results.values() if key in r])
                },
            }
    return summary


def compare_variants(records):
    matches = {
        (r["split"], r["pair"], r["side"], r["variant"]): r
        for r in records
        if "answer" in r
    }
    diagnostics = {}
    for left, right in (
        ("original", "concrete"),
        ("original", "original_joint"),
        ("concrete", "reversed"),
        ("concrete", "normalized"),
    ):
        contrast = {}
        for split in ("development", "frozen_check"):
            paired = []
            for (group, pair, side, variant), row in matches.items():
                other = matches.get((split, pair, side, right))
                if (
                    group == split
                    and variant == left
                    and other is not None
                    and (right != "normalized" or row["text"] != other["text"])
                ):
                    paired.append((row["answer"]["choice"], other["answer"]["choice"]))
            contrast[split] = {
                "paired": len(paired),
                "changed": sum(a != b for a, b in paired),
            }
        diagnostics[f"{left}_vs_{right}"] = contrast
    return diagnostics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("plan", "laya", "jev"), default="plan")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--jev-usd-limit", type=float, default=0)
    args = parser.parse_args()
    work = list(cases())
    tokens = sum(
        estimate_jev_input_tokens(r["text"], r["questions"]) + 1024 for r in work
    )
    budget = estimate_jev_cost_usd(tokens)
    if args.model == "jev":
        if (
            os.getenv("GITSKILLS_JEV_APPROVED") != "1"
            or not os.getenv("TYPESAFE_API_KEY", "").strip()
            or not budget <= args.jev_usd_limit <= 0.10
        ):
            parser.error(
                "Jev requires explicit approval, an exported key and a sufficient budget up to $0.10."
            )
        adapter = JevAdapter(allow_remote=True, max_retries=0)
    elif args.model == "laya":
        adapter = LayaAdapter.load()
    else:
        adapter = None
    records = []
    charged_or_reserved = 0
    for case in work:
        text, questions = case["text"], case["questions"]
        row = {
            **case,
            "input_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "payload_questions": build_choice_questions(questions),
        }
        request_tokens = estimate_jev_input_tokens(text, questions) + 1024
        if (
            args.model == "jev"
            and estimate_jev_cost_usd(charged_or_reserved + request_tokens)
            > args.jev_usd_limit
        ):
            row["error"] = "budget_limit"
            records.append(row)
            continue
        if adapter is not None:
            attempted = False
            started = time.perf_counter()
            try:
                if adapter.fits(text, questions):
                    attempted = True
                    row["answer"] = read_answer(
                        adapter.choice_response(text, questions),
                        case["construct"],
                        case["variant"] == "reversed",
                    )
                else:
                    row["error"] = "context_limit"
            except (KeyError, ValueError, RuntimeError) as error:
                row["error"] = type(error).__name__
            row["seconds"] = time.perf_counter() - started
            if args.model == "jev" and attempted:
                meter = adapter.last_input_tokens
                row["provider_input_tokens"] = meter
                charged_or_reserved += request_tokens if meter is None else meter
        records.append(row)
    diagnostics = compare_variants(records)
    write_json(
        args.output,
        {
            "model": adapter.identity if adapter else None,
            "estimated_jev_usd": budget,
            "cases": records,
            "summary": summarize(records),
            "matched_variant_changes": diagnostics,
            "jev_metered_or_reserved_usd": estimate_jev_cost_usd(charged_or_reserved),
        },
    )


if __name__ == "__main__":
    main()
