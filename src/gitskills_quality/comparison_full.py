"""Freeze, acquire and summarize the full expanded GitSkills comparator frame."""

import argparse
import csv
import fcntl
import hashlib
import json
import os
import random
import subprocess
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from statistics import mean, median

from gitskills_quality.comparison import (
    API,
    METRICS,
    acquire,
    candidate_rows,
    rank,
    report,
)
from gitskills_quality.explore import write_csv
from gitskills_quality.sample import DATABASE_SHA256, open_database, validate_database

TARGET = 3743
MILESTONES = (100, 500, 1000, 2000, TARGET)
TRANSIENT = {
    "network_error",
    "request_budget_or_rate_limit",
    "http_401",
    "http_429",
    "http_500",
    "http_502",
    "http_503",
    "http_504",
}


def atomic_json(path, value):
    text = json.dumps(value, indent=2, sort_keys=True) + "\n"
    temp = path.with_suffix(".tmp")
    temp.write_text(text)
    temp.replace(path)


def freeze(db):
    original = {(r["repo"], r["path"]) for r in candidate_rows(db)}
    original_repos = {repo for repo, _ in original}
    selected = {}
    for row in candidate_rows(db, True):
        repo = row["repo"]
        if repo not in selected or rank(repo, row["path"]) < rank(
            repo, selected[repo]["path"]
        ):
            selected[repo] = row
    if len(selected) != TARGET or len(original_repos) != 2108:
        raise ValueError("Pinned cohort counts differ from the reviewed frame")
    rows = sorted(selected.values(), key=lambda row: rank(row["repo"]))
    manifest = {
        "protocol": "issue3-full-v1",
        "database_sha256": DATABASE_SHA256,
        "repositories": [
            {
                **{k: v for k, v in row.items() if k != "content"},
                "expanded": True,
                "original_repo": row["repo"] in original_repos,
                "original_occurrence": (row["repo"], row["path"]) in original,
            }
            for row in rows
        ],
    }
    return manifest, selected


def transient(result):
    repo, files = result
    statuses = [repo["status"].split(":")[-1]]
    for row in files:
        statuses.extend(row.get(k) for k in ("file_status", "history_status"))
    return any(status in TRANSIENT for status in statuses)


def inference(path, rows, repos):
    by_metric = defaultdict(dict)
    for row in rows:
        by_metric[row["metric"]][row["repo"]] = row
    groups = {
        "overall": lambda r: True,
        "original_eligible_occurrence": lambda r: r["original_occurrence"],
        "original_repository": lambda r: r["original_repo"],
        "valid_frontmatter": lambda r: r["frontmatter_valid"] == 1,
        "invalid_or_missing_frontmatter": lambda r: r["frontmatter_valid"] != 1,
    }
    for field in ("language", "location_class"):
        for value in sorted({r[field] for r in repos}):
            groups[f"{field}:{value}"] = lambda r, f=field, v=value: r[f] == v
    results = []
    rng = random.Random(2027)
    for group, include in groups.items():
        members = [r for r in repos if include(r)]
        for metric in METRICS:
            pairs = [
                by_metric[metric][r["repo"]]
                for r in members
                if r["repo"] in by_metric[metric]
            ]
            values = [float(row["skill_minus_source"]) for row in pairs]
            n = len(values)
            interval = (None, None)
            if n >= 2:
                draws = sorted(mean(rng.choices(values, k=n)) for _ in range(500))
                interval = (draws[12], draws[487])
            results.append(
                dict(
                    group=group,
                    metric=metric,
                    attempts=len(members),
                    paired=n,
                    median_skill=median(float(row["skill"]) for row in pairs)
                    if n
                    else None,
                    median_repository_source=median(
                        float(row["source_median"]) for row in pairs
                    )
                    if n
                    else None,
                    paired_mean_difference=mean(values) if n else None,
                    ci_low=interval[0],
                    ci_high=interval[1],
                    proportion_skill_larger=sum(v > 0 for v in values) / n
                    if n
                    else None,
                )
            )
    write_csv(path, results, list(results[0]))


def publish(output, results, counts):
    report(output, results, counts)
    with (output / "paired.csv").open(newline="") as stream:
        inference(
            output / "effects.csv",
            list(csv.DictReader(stream)),
            [r for r, _ in results],
        )
    contents = {}
    for _, files in results:
        for row in files:
            if row["file_status"] == "observed":
                contents[row["blob"]] = {
                    k: row[k]
                    for k in ("blob", "bytes", "physical_lines", "nonblank_lines")
                }
    write_csv(
        output / "contents.csv",
        contents.values(),
        ["blob", "bytes", "physical_lines", "nonblank_lines"],
    )


def run(args):
    validate_database(args.database)
    state = args.state
    state.mkdir(parents=True, exist_ok=True)
    args.output.mkdir(parents=True, exist_ok=True)
    with (state / "run.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (state / "STOP").exists():
            print("STOP marker present. Remove it to resume.", flush=True)
            return
        drive(args, getattr(args, "unattended", False))


def wait_until(state, deadline):
    """Wait in short intervals so the stop marker also works during cooldown."""
    while not (state / "STOP").exists():
        remaining = deadline - time.time()
        if remaining <= 0:
            return True
        time.sleep(min(remaining, 10))
    return False


def drive(args, unattended):
    state = args.state
    idle_retries = 0
    previous = state / "progress.json"
    progress = json.loads(previous.read_text()) if previous.exists() else {}
    while not (state / "STOP").exists():
        resume_after = progress.get("resume_after")
        if resume_after:
            deadline = datetime.fromisoformat(resume_after).timestamp()
            if deadline > time.time():
                print(f"Quota cooldown active until {resume_after}", flush=True)
                if not unattended or not wait_until(state, deadline):
                    return
        before = progress.get("completed", 0)
        progress = run_session(args)
        if not unattended or progress["outcome"] not in {
            "quota",
            "session_budget",
            "deferred_requests",
        }:
            return
        if progress["outcome"] == "quota":
            continue
        idle_retries = idle_retries + 1 if progress["completed"] <= before else 0
        if idle_retries >= 5:
            print(
                "Five sessions without progress. Inspect deferred records before restarting.",
                flush=True,
            )
            return
        delay = (
            min(600, 30 * 2**idle_retries)
            if progress["outcome"] == "deferred_requests"
            else 1
        )
        if not wait_until(state, time.time() + delay):
            return


def run_session(args):
    state = args.state
    with closing(open_database(args.database)) as db:
        manifest, selected = freeze(db)
        reuse = [
            dict(r)
            for r in db.execute("""
            SELECT file_sha AS blob, COUNT(*) AS occurrences,
                   COUNT(DISTINCT repo_full_name) AS repositories
            FROM artifacts GROUP BY file_sha ORDER BY file_sha
        """)
        ]
    write_csv(args.output / "reuse_full_sample.csv", reuse, list(reuse[0]))
    path = state / "manifest.json"
    if path.exists() and json.loads(path.read_text()) != manifest:
        raise ValueError("Frozen manifest differs from current protocol")
    if not path.exists():
        atomic_json(path, manifest)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    candidates = manifest["repositories"]
    batches = state / "batches"
    batches.mkdir(exist_ok=True)
    for start in range(0, TARGET, 100):
        path = batches / f"{start + 1:04}.json"
        batch = {
            "manifest_sha256": digest,
            "start": start + 1,
            "repositories": [r["repo"] for r in candidates[start : start + 100]],
        }
        if path.exists() and json.loads(path.read_text()) != batch:
            raise ValueError("Batch manifest differs from frozen order")
        if not path.exists():
            atomic_json(path, batch)
    checkpoints = state / "checkpoints"
    checkpoints.mkdir(exist_ok=True)
    token = (
        os.environ.get("GH_TOKEN")
        or subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    )
    api = API(
        state / "cache",
        token,
        budget=args.budget,
        fallback_caches=(
            Path("data/issue3-expanded-cache"),
            Path("data/issue3-cache"),
        ),
    )
    started = datetime.now(UTC).isoformat()
    outcome = "complete"
    results = []

    def fetch(candidate):
        record = {**candidate, "content": selected[candidate["repo"]]["content"]}
        repo, files = acquire(api, record)
        flags = {k: candidate[k] for k in ("original_repo", "original_occurrence")}
        return {**repo, **flags}, [{**row, **flags} for row in files]

    def checkpoint(index, candidate):
        path = checkpoints / f"{index:04}.json"
        if not path.exists():
            return None
        payload = json.loads(path.read_text())
        if (
            payload["manifest_sha256"] != digest
            or payload["result"][0]["repo"] != candidate["repo"]
        ):
            raise ValueError("Checkpoint does not match frozen manifest")
        return payload["result"]

    def pause_until():
        delay = float(api.rate.get("Retry-After", 0))
        if api.primary_reset_required:
            delay = max(
                delay, float(api.rate.get("X-RateLimit-Reset", 0)) - time.time()
            )
        return datetime.fromtimestamp(time.time() + max(delay, 60), UTC).isoformat()

    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            for start in range(0, TARGET, 4):
                if (state / "STOP").exists():
                    outcome = "operator_stop"
                    break
                chunk = list(enumerate(candidates[start : start + 4], start + 1))
                futures = {}
                for index, candidate in chunk:
                    existing = checkpoint(index, candidate)
                    if existing is None:
                        if api.stop or api.counts["requests"] >= args.budget:
                            break
                        futures[index] = pool.submit(fetch, candidate)
                    else:
                        futures[index] = existing
                for index, candidate in chunk:
                    item = futures.get(index)
                    if isinstance(item, list):
                        continue
                    if item is None:
                        break
                    result = item.result()
                    if transient(result):
                        attempts = state / "deferred"
                        attempts.mkdir(exist_ok=True)
                        atomic_json(
                            attempts / f"{index:04}.json",
                            {
                                "observed_at": datetime.now(UTC).isoformat(),
                                "result": result,
                            },
                        )
                    else:
                        atomic_json(
                            checkpoints / f"{index:04}.json",
                            {"manifest_sha256": digest, "result": result},
                        )
                completed = list(checkpoints.glob("*.json"))
                for milestone in MILESTONES:
                    if (
                        len(completed) >= milestone
                        and not (
                            args.output / f"{milestone:04}" / "effects.csv"
                        ).exists()
                    ):
                        prefix = [
                            checkpoint(i, c)
                            for i, c in enumerate(candidates[:milestone], 1)
                        ]
                        if all(r is not None for r in prefix):
                            publish(args.output / f"{milestone:04}", prefix, api.counts)
                if api.stop or api.counts["requests"] >= args.budget:
                    outcome = api.stop_reason or "session_budget"
                    break
    except BaseException:
        outcome = "interrupted_or_error"
        raise
    finally:
        results = [
            r
            for i, c in enumerate(candidates, 1)
            if (r := checkpoint(i, c)) is not None
        ]
        if outcome == "complete" and len(results) < TARGET:
            outcome = "deferred_requests"
        progress = {
            "manifest_sha256": digest,
            "target": TARGET,
            "completed": len(results),
            "session_api": dict(api.counts),
            "rate_headers": api.rate,
            "outcome": outcome,
            "resume_after": pause_until() if outcome == "quota" else None,
        }
        atomic_json(state / "progress.json", progress)
        sessions = state / "sessions"
        sessions.mkdir(exist_ok=True)
        atomic_json(sessions / (started.replace(":", "-") + ".json"), progress)
        if results:
            publish(args.output / "latest", results, api.counts)
        print(json.dumps(progress), flush=True)

    return progress


def status(state):
    """Print saved outcomes without making API requests or changing state."""
    lock_path = state / "run.lock"
    active = False
    if lock_path.exists():
        with lock_path.open() as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                active = True
    outcomes = [
        json.loads(path.read_text())["result"][0]["status"]
        for path in (state / "checkpoints").glob("*.json")
    ]
    saved = state / "progress.json"
    last = json.loads(saved.read_text()) if saved.exists() else {}
    print(
        json.dumps(
            {
                "runner": "active" if active else "idle",
                "stop_requested": (state / "STOP").exists(),
                "completed": len(outcomes),
                "paired": outcomes.count("measured"),
                "remaining": TARGET - len(outcomes),
                "last_session": last.get("outcome"),
                "last_session_quota_remaining": last.get("rate_headers", {}).get(
                    "X-RateLimit-Remaining"
                ),
                "resume_after": last.get("resume_after"),
            },
            indent=2,
        )
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--state", type=Path, default=Path("data/issue3-full"))
    parser.add_argument("--output", type=Path, default=Path("outputs/issue3-full"))
    parser.add_argument(
        "--database", type=Path, default=Path("data/agent_skills_sample.db")
    )
    parser.add_argument("--budget", type=int, default=1500)
    parser.add_argument(
        "--unattended",
        action="store_true",
        help="Resume automatically through quota and session limits",
    )
    parser.add_argument(
        "--status", action="store_true", help="Read local checkpoints without acquiring"
    )
    args = parser.parse_args()
    if args.status:
        status(args.state)
        return
    if args.budget < 1:
        parser.error("--budget must be positive")
    try:
        run(args)
    except BlockingIOError:
        parser.exit(1, "Acquisition already holds the lock for this state directory.\n")


if __name__ == "__main__":
    main()
