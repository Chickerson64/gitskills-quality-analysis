import base64
import hashlib
from datetime import UTC, datetime

from gitskills_quality.comparison import acquire, history, report


def blob(raw):
    return hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()


def test_pinned_tree_pilot(tmp_path):
    skill = b"# Skill\n"
    code = b"pass\n\n"
    date = "2026-07-10T00:00:00Z"
    commit = {
        "sha": "revision",
        "commit": {"committer": {"date": date}, "tree": {"sha": "tree"}},
    }

    def entry(path, raw):
        return {
            "path": path,
            "sha": blob(raw),
            "mode": "100644",
            "type": "blob",
            "size": len(raw),
        }

    class Fixture:
        def get(self, route, **params):
            endpoint = route.removeprefix("repos/test/repo")
            if params.get("path"):
                assert params["sha"] == "revision"
            data = {
                "": {"default_branch": "main"},
                "/commits": [commit],
                "/git/trees/tree": {
                    "sha": "tree",
                    "truncated": False,
                    "tree": [
                        entry(".agents/skill/SKILL.md", skill),
                        entry("LICENSE", b"MIT"),
                        entry("a.py", code),
                        entry("b.py", code),
                        entry("vendor/v.py", code),
                        entry(".agents/skill/run.py", code),
                    ],
                },
                "/git/blobs/" + blob(code): {
                    "encoding": "base64",
                    "content": base64.b64encode(code).decode(),
                },
            }
            return {"data": data[endpoint], "observed_at": date, "more": False}

    candidate = dict(
        repo="test/repo",
        path=".agents/skill/SKILL.md",
        file_sha=blob(skill),
        content=skill,
        discovered_at=date,
        created_at=date,
        language="Python",
        license="MIT",
        stars=0,
        forks=0,
    )
    repo, rows = acquire(Fixture(), candidate)
    assert repo["status"] == "measured"
    assert repo["source_file_count"] == 2
    assert {r["path"] for r in rows} == {candidate["path"], "a.py", "b.py"}
    assert all(r["path_touches"] == 1 for r in rows)
    assert all(r["tree_matches"] == 4 for r in rows if r["kind"] == "source")
    report(tmp_path, [(repo, rows)], {})
    assert (tmp_path / "paired.csv").exists()
    assert (tmp_path / "bytes.svg").exists()
    rejected, rows = acquire(Fixture(), {**candidate, "file_sha": "0" * 40})
    assert rejected["status"] == "skill_blob:skill_blob_mismatch"
    assert not rows


def test_paginated_history_is_missing():
    class Fixture:
        def get(self, *args, **kwargs):
            return {"data": [], "more": True}

    result = history(
        Fixture(), "repos/test/repo", "revision", "a.py", datetime.now(UTC)
    )
    assert result == {
        "history_status": "over_100",
        "age_days": None,
        "path_touches": None,
    }


def test_cache_replay_and_budget(tmp_path):
    import json

    import pytest

    from gitskills_quality.comparison import API, AcquisitionError

    url = "https://api.github.com/repos/example/project?"
    cached = {"data": {"default_branch": "main"}, "more": False}
    (tmp_path / (hashlib.sha256(url.encode()).hexdigest() + ".json")).write_text(
        json.dumps(cached)
    )
    api = API(tmp_path, "unused")
    api.stop = True
    assert api.get("repos/example/project") == cached
    assert api.counts["cache_hits"] == 1
    with pytest.raises(AcquisitionError, match="request_budget_or_rate_limit"):
        api.get("repos/example/other")
    assert api.counts["requests"] == 0


def test_expanded_inventory_language_and_exclusions():
    from gitskills_quality.comparison import EXPANDED_EXTENSIONS, inventory

    good = [
        "run.sh",
        "run.bash",
        "lib.rs",
        "main.go",
        "Program.cs",
        "main.cc",
        "header.hpp",
        "Main.java",
        "index.ts",
        "script.js",
        "main.py",
    ]
    rejected = [
        "ambiguous.h",
        "foo.pb.go",
        "Form.Designer.cs",
        "types.d.ts",
        "app.min.js",
        "third_party/lib.rs",
        "target/gen.rs",
        "skill/run.sh",
    ]
    entries = [
        {"path": path, "type": "blob", "mode": "100644"}
        for path in [*good, *rejected, "skill/SKILL.md"]
    ]
    entries.append({"path": "link.go", "type": "blob", "mode": "120000"})
    assert {e["path"] for e in inventory(entries, True)} == set(good)
    assert {e["path"] for e in inventory(entries)} == {
        "index.ts",
        "script.js",
        "main.py",
    }
    assert len(set(EXPANDED_EXTENSIONS.values())) == 9
