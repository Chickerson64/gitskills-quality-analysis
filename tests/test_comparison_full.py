import csv

from gitskills_quality.comparison_full import atomic_json, inference, transient


def test_transient_at_each_acquisition_level():
    assert transient(({"status": "tree:http_503"}, []))
    assert transient(({"status": "measured"}, [{"file_status": "http_429"}]))
    assert transient(({"status": "measured"}, [{"history_status": "network_error"}]))
    assert not transient(({"status": "metadata:http_404"}, []))


def test_atomic_replace_and_pair_denominator(tmp_path):
    target = tmp_path / "checkpoint.json"
    atomic_json(target, {"generation": 1})
    atomic_json(target, {"generation": 2})
    assert "2" in target.read_text()
    assert list(tmp_path.iterdir()) == [target]
    repos = [
        dict(
            repo=repo,
            language="Go",
            location_class="other",
            original_repo=False,
            original_occurrence=False,
            frontmatter_valid=0,
        )
        for repo in ("a", "b")
    ]
    effects = tmp_path / "effects.csv"
    inference(
        effects,
        [
            dict(
                metric="bytes",
                repo="a",
                skill_minus_source=5,
                skill=10,
                source_median=5,
            )
        ],
        repos,
    )
    with effects.open() as stream:
        row = next(csv.DictReader(stream))
    assert (row["attempts"], row["paired"], row["paired_mean_difference"]) == (
        "2",
        "1",
        "5.0",
    )
    assert not row["ci_low"]


def test_resume_skips_completed_and_retries_deferred(tmp_path, monkeypatch):
    from argparse import Namespace
    from collections import Counter
    from contextlib import nullcontext

    from gitskills_quality import comparison_full as full

    rows = [
        {"repo": name, "original_repo": False, "original_occurrence": False}
        for name in ("a", "b")
    ]
    calls = Counter()

    def fetch(_api, candidate):
        repo = candidate["repo"]
        calls[repo] += 1
        status = (
            "metadata:network_error" if repo == "b" and calls[repo] == 1 else "measured"
        )
        return {"repo": repo, "status": status}, []

    class Database(nullcontext):
        def close(self):
            pass

        def execute(self, _sql):
            return [{"blob": "test", "occurrences": 1, "repositories": 1}]

    monkeypatch.setattr(full, "TARGET", 2)
    monkeypatch.setattr(full, "MILESTONES", ())
    monkeypatch.setattr(full, "validate_database", lambda _: None)
    monkeypatch.setattr(full, "open_database", lambda _: Database())
    monkeypatch.setattr(
        full,
        "freeze",
        lambda _: (
            {"repositories": rows},
            {r["repo"]: {"content": b"fixture"} for r in rows},
        ),
    )
    monkeypatch.setattr(full, "acquire", fetch)
    monkeypatch.setattr(full, "publish", lambda *_: None)
    monkeypatch.setenv("GH_TOKEN", "fixture")
    args = Namespace(
        state=tmp_path / "state", output=tmp_path / "output", database=None, budget=10
    )
    full.run(args)
    full.run(args)
    full.run(args)
    assert calls == {"a": 1, "b": 2}
    assert len(list((args.state / "checkpoints").glob("*.json"))) == 2


def test_unattended_waits_for_persisted_reset_and_keeps_lock(tmp_path, monkeypatch):
    import fcntl
    from argparse import Namespace

    import pytest

    from gitskills_quality import comparison_full as full

    state = tmp_path / "state"
    state.mkdir()
    full.atomic_json(
        state / "progress.json",
        {
            "completed": 7,
            "resume_after": "2099-01-01T00:00:00+00:00",
        },
    )
    events = []

    def wait(_state, deadline):
        with (state / "run.lock").open() as other:
            with pytest.raises(BlockingIOError):
                fcntl.flock(other, fcntl.LOCK_EX | fcntl.LOCK_NB)
        events.append("quota_wait" if deadline > 4_000_000_000 else "budget_wait")
        return True

    outcomes = iter(
        [
            {"completed": 9, "outcome": "session_budget"},
            {"completed": 12, "outcome": "authentication"},
        ]
    )

    def session(_args):
        events.append("session")
        return next(outcomes)

    monkeypatch.setattr(full, "validate_database", lambda _: None)
    monkeypatch.setattr(full, "run_session", session)
    monkeypatch.setattr(full, "wait_until", wait)
    full.run(
        Namespace(
            state=state, output=tmp_path / "output", database=None, unattended=True
        )
    )
    assert events == ["quota_wait", "session", "budget_wait", "session"]


def test_stop_marker_skips_wait_and_acquisition(tmp_path):
    from gitskills_quality.comparison_full import wait_until

    (tmp_path / "STOP").touch()
    assert not wait_until(tmp_path, 5_000_000_000)
