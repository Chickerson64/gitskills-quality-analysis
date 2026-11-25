import json

import pytest

from gitskills_quality.nlp_final_synthetic import (
    CRITERIA,
    SUITE,
    agreement,
    build_plan,
    summarize,
)
from gitskills_quality.nlp_models import JevAdapter, LayaAdapter


def test_frozen_schedule_and_acceptance_gates():
    plan = build_plan(json.loads(SUITE.read_text()))
    assert len(plan) == 48
    assert all(len(case["payload_questions"]) == 1 for case in plan)
    results = []
    for case in plan:
        better = case["kind"] == "directional" and case["side"] == "second"
        results.append(
            {
                **case,
                "answer": {
                    "choice": int(better),
                    "ordinal_expectation": 1.25 if better else 1.0,
                },
            }
        )
    scores = summarize(plan, results)
    assert all(
        row["metrics"]["choice"]["pass"]
        and row["metrics"]["ordinal_expectation"]["pass"]
        for row in scores.values()
    )
    result = results.pop()
    assert not summarize(plan, results)[result["construct"]]["metrics"][
        "ordinal_expectation"
    ]["pass"]


def test_agreement_requires_identical_case_plan_and_complete_rows():
    plan = build_plan(json.loads(SUITE.read_text()))
    rows = [
        {**case, "answer": {"choice": 2, "ordinal_expectation": 1.8}} for case in plan
    ]
    artifact = {"plan": plan, "criteria": CRITERIA, "results": rows}
    left = {**artifact, "model": LayaAdapter.model + "|test"}
    right = {**artifact, "model": JevAdapter.model}
    stats = agreement(left, right)
    assert all(
        row
        == {
            "matched_choices": 16,
            "exact_choices": 16,
            "matched_ranks": 16,
            "median_absolute_rank_gap": 0.0,
        }
        for row in stats.values()
    )
    with pytest.raises(ValueError, match="duplicate"):
        agreement(left, {**right, "results": rows + rows[:1]})
    with pytest.raises(ValueError, match="frozen plan"):
        agreement(left, {**right, "plan": plan[::-1]})


def test_rank_tolerance_is_inclusive_at_float_boundaries():
    plan = build_plan(json.loads(SUITE.read_text()))
    rows = []
    for side in ("first", "second"):
        for case in plan:
            if case["side"] == side:
                rank = 1.1 if side == "first" else 1.2
                if case["kind"] == "neutral":
                    rank = 1.2 if side == "first" else 1.1
                rows.append(
                    {**case, "answer": {"choice": 1, "ordinal_expectation": rank}}
                )
    assert all(
        row["metrics"]["ordinal_expectation"]["pass"]
        for row in summarize(plan, rows).values()
    )
