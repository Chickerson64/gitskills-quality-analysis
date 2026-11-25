import json
from types import SimpleNamespace

import pytest

from gitskills_quality.nlp_pilot import (
    QUESTIONS,
    analyze,
    cached_score,
    validate_scores,
    weighted_scores,
    write_json,
)


def test_cache_repeats_and_atomic_output(tmp_path):
    executions = []

    def score(state, questions):
        executions.append((state, questions))
        return dict.fromkeys(QUESTIONS, 1)

    model = SimpleNamespace(score=score)
    assert cached_score(model, "pin", "some prose", 0, tmp_path)[1] is False
    assert cached_score(model, "pin", "some prose", 0, tmp_path)[1] is True
    assert cached_score(model, "pin", "some prose", 1, tmp_path)[1] is False
    assert len(executions) == 2
    assert "some prose" not in "".join(p.read_text() for p in tmp_path.iterdir())
    path = tmp_path / "result.json"
    write_json(path, {"schema_version": 1})
    assert json.loads(path.read_text()) == {"schema_version": 1}


def test_paired_counts_and_weighted_summary():
    rows = [
        {
            "model": "laya",
            "repeat": repeat,
            "chunk": index,
            "words": words,
            "scores": dict.fromkeys(QUESTIONS, value),
            "status": "ok",
            "seconds": 0,
        }
        for repeat, index, words, value in [(0, 1, 3, 2), (0, 2, 1, 0), (1, 1, 3, 2)]
    ]
    assert weighted_scores(rows[:2]) == dict.fromkeys(QUESTIONS, 1.5)
    paired = analyze(
        [{"id": "blob", "population": "sample", "reason": None, "attempts": rows}]
    )["sample"]["paired"]
    assert paired[0]["paired_chunks"] == 1
    assert paired[0]["exact_matches"] == dict.fromkeys(QUESTIONS, 1)
    with pytest.raises(ValueError):
        validate_scores(dict.fromkeys(QUESTIONS, True))


def test_remote_runner_requires_approval_before_creating_adapter(monkeypatch):
    from gitskills_quality.nlp_pilot import run_pilot

    monkeypatch.delenv("GITSKILLS_JEV_APPROVED", raising=False)
    with pytest.raises(PermissionError):
        run_pilot(SimpleNamespace(jev=True, jev_usd_limit=1), None, None)


def test_synthetic_delta_uses_first_chunk():
    records = [
        {
            "id": f"clarity_{label}",
            "population": "synthetic",
            "reason": None,
            "attempts": [
                {
                    "model": "laya",
                    "repeat": 0,
                    "chunk": 1,
                    "status": "ok",
                    "seconds": 0,
                    "scores": dict.fromkeys(QUESTIONS, score),
                }
            ],
        }
        for label, score in [("low", 0), ("high", 2)]
    ]
    assert analyze(records)["synthetic"]["high_minus_low"] == [
        {"model": "laya", "repeat": 0, "construct": "clarity", "delta": 2}
    ]


def test_budget_hook_runs_only_on_cache_miss(tmp_path):
    calls = []
    adapter = SimpleNamespace(score=lambda *_: dict.fromkeys(QUESTIONS, 0))
    for _ in range(2):
        cached_score(
            adapter,
            "pin",
            "state",
            0,
            tmp_path,
            before_live=lambda: calls.append("reserved"),
        )
    assert calls == ["reserved"]
