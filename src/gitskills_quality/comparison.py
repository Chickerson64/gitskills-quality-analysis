"""Run the bounded same-tree GitSkills comparison pilot."""

import argparse
import base64
import hashlib
import json
import os
import subprocess
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from statistics import median
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

from gitskills_quality.explore import timestamp, write_csv
from gitskills_quality.figures import chart, save
from gitskills_quality.sample import DATABASE_SHA256, open_database, validate_database
from gitskills_quality.traditional import content_metrics, describe

EXTENSIONS = {".py": "Python", ".js": "JavaScript", ".ts": "TypeScript"}
CAP = 128 * 1024
METRICS = (
    "bytes",
    "physical_lines",
    "nonblank_lines",
    "age_days",
    "path_touches",
    "tree_matches",
)
SEED = "issue3-v1"


def rank(*values):
    return hashlib.sha256(json.dumps([SEED, *values]).encode()).hexdigest()


EXPANDED_EXTENSIONS = {
    **EXTENSIONS,
    ".sh": "Shell",
    ".bash": "Shell",
    ".rs": "Rust",
    ".go": "Go",
    ".cs": "C#",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".hpp": "C++",
    ".hh": "C++",
    ".hxx": "C++",
    ".java": "Java",
}
EXTRA_EXCLUSIONS = {
    "third_party",
    "third-party",
    "target",
    "obj",
    "bin",
    "bower_components",
}


def extensions(expanded):
    return EXPANDED_EXTENSIONS if expanded else EXTENSIONS


def candidate_rows(db, expanded=False):
    for row in db.execute(
        """
        SELECT a.repo_full_name AS repo, a.path, a.file_sha, a.discovered_at,
               r.language, r.license, r.stars, r.forks, r.created_at,
               a.location_class, p.frontmatter_valid,
               CAST(p.content AS BLOB) AS content
        FROM artifacts a JOIN repos r ON r.full_name = a.repo_full_name
        JOIN artifacts p ON p.file_sha = a.file_sha AND p.dedup_primary = 1
        WHERE r.metadata_fetched = 1 AND r.is_fork = 0
          AND r.license IN ('MIT','Apache-2.0','BSD-2-Clause','BSD-3-Clause','ISC')
          AND a.filename = 'SKILL.md'
          AND (? OR (a.location_class IN ('canonical','skills-dir') AND p.frontmatter_valid = 1))
          AND LENGTH(CAST(p.content AS BLOB)) BETWEEN 1 AND ?
        """,
        (expanded, CAP),
    ):
        if row["language"] in extensions(expanded).values():
            yield dict(row)


def select(db, expanded=False):
    strata = {}
    for row in candidate_rows(db, expanded):
        strata.setdefault(row["language"], []).append(row)
    selected = []
    for _, rows in sorted(strata.items()):
        ordered = sorted(
            rows, key=lambda r: (rank(r["repo"]), rank(r["repo"], r["path"]))
        )
        seen = set()
        # Deliberately stress both relaxed rules in the expanded pilot.
        screens = (
            (
                lambda r: r["location_class"] not in ("canonical", "skills-dir"),
                lambda r: r["frontmatter_valid"] != 1,
            )
            if expanded
            else (lambda r: True,) * 6
        )
        for index, screen in enumerate(screens):
            row = next(
                (r for r in ordered if r["repo"] not in seen and screen(r)), None
            )
            target = (
                ("nonstandard", "invalid_frontmatter")[index]
                if expanded
                else "original"
            )
            if row is None and expanded:
                row = next((r for r in ordered if r["repo"] not in seen), None)
                target = f"{target}_unavailable_fallback"
            if row is not None:
                selected.append({**row, "expanded": expanded, "pilot_target": target})
                seen.add(row["repo"])
    return selected


class AcquisitionError(Exception):
    pass


class API:
    def __init__(self, cache, token, *, budget=300, fallback_caches=()):
        self.cache = cache
        self.cache.mkdir(parents=True, exist_ok=True)
        self.token = token
        self.budget = budget
        self.fallback_caches = fallback_caches
        self.rate = {}
        self.primary_reset_required = False
        self.counts = Counter()
        self.lock = threading.Lock()
        self.stop = False
        self.stop_reason = None

    def record_rate(self, headers):
        with self.lock:
            for key in ("X-RateLimit-Remaining", "X-RateLimit-Reset", "Retry-After"):
                if headers.get(key) is not None:
                    self.rate[key] = headers[key]
            self.primary_reset_required |= headers.get("X-RateLimit-Remaining") == "0"
            if self.primary_reset_required or headers.get("Retry-After"):
                self.stop = True
                self.stop_reason = "quota"

    def get(self, endpoint, **params):
        url = "https://api.github.com/" + endpoint + "?" + urlencode(params)
        path = self.cache / (hashlib.sha256(url.encode()).hexdigest() + ".json")
        with self.lock:
            for cached in (path, *(root / path.name for root in self.fallback_caches)):
                if cached.exists():
                    self.counts["cache_hits"] += 1
                    return json.loads(cached.read_bytes())
            if self.stop or self.counts["requests"] >= self.budget:
                raise AcquisitionError("request_budget_or_rate_limit")
            self.counts["requests"] += 1
        request = Request(
            url,
            headers={
                "Authorization": "Bearer " + self.token,
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )
        try:
            with urlopen(request, timeout=25) as response:
                raw = response.read(24 * 1024 * 1024 + 1)
                self.record_rate(response.headers)
                if len(raw) > 24 * 1024 * 1024:
                    raise AcquisitionError("response_size_cap")
                result = {
                    "data": json.loads(raw),
                    "more": 'rel="next"' in response.headers.get("Link", ""),
                    "observed_at": datetime.now(UTC).isoformat(),
                }
            with self.lock:
                self.counts["response_bytes"] += len(raw)
                self.counts["http_200"] += 1
            temp = path.with_suffix(f".{threading.get_ident()}.tmp")
            temp.write_text(json.dumps(result))
            temp.replace(path)
            return result
        except HTTPError as error:
            self.record_rate(error.headers)
            quota = error.code == 429 or (
                error.code == 403
                and (
                    error.headers.get("X-RateLimit-Remaining") == "0"
                    or bool(error.headers.get("Retry-After"))
                    or b"rate limit" in error.read(8192).lower()
                )
            )
            with self.lock:
                self.counts[f"http_{error.code}"] += 1
                if quota or error.code == 401:
                    self.stop = True
                    self.stop_reason = "quota" if quota else "authentication"
            status = "request_budget_or_rate_limit" if quota else f"http_{error.code}"
            raise AcquisitionError(status) from error
        except (URLError, TimeoutError) as error:
            raise AcquisitionError("network_error") from error


def regular(entry):
    return entry["type"] == "blob" and entry["mode"] in ("100644", "100755")


def inventory(entries, expanded=False):
    roots = {
        Path(e["path"]).parent for e in entries if Path(e["path"]).name == "SKILL.md"
    }
    for entry in entries:
        path = Path(entry["path"])
        if (
            path.suffix in extensions(expanded)
            and regular(entry)
            and not (
                expanded
                and (
                    any(part.lower() in EXTRA_EXCLUSIONS for part in path.parts[:-1])
                    or path.name.lower().endswith(
                        (
                            ".g.cs",
                            ".g.i.cs",
                            ".designer.cs",
                            ".generated.cs",
                            ".pb.go",
                            "_generated.go",
                            "_gen.go",
                        )
                    )
                )
            )
            and not any(
                part.lower()
                in {"vendor", "node_modules", "dist", "build", "generated", ".venv"}
                for part in path.parts[:-1]
            )
            and not any(
                parent != Path(".") and parent in roots for parent in path.parents
            )
            and not path.name.endswith((".min.js", ".d.ts"))
        ):
            yield entry


def history(api, endpoint, revision, path, anchor):
    try:
        result = api.get(endpoint + "/commits", sha=revision, path=path, per_page=100)
        dates = [timestamp(c["commit"]["committer"]["date"]) for c in result["data"]]
        if result["more"]:
            status = "over_100"
        elif not dates or any(d is None or d > anchor for d in dates):
            status = "empty_or_invalid"
        else:
            return {
                "history_status": "observed",
                "age_days": (anchor - min(dates)).total_seconds() / 86400,
                "path_touches": len(dates),
            }
    except AcquisitionError as error:
        status = str(error)
    return {"history_status": status, "age_days": None, "path_touches": None}


def acquire(api, skill):
    repo = skill["repo"]
    endpoint = "repos/" + quote(repo, safe="/")
    row = {
        key: skill[key]
        for key in (
            "repo",
            "language",
            "license",
            "stars",
            "forks",
            "created_at",
            "discovered_at",
        )
    }
    expanded = skill.get("expanded", False)
    row.update(
        pilot_target=skill.get("pilot_target"),
        location_class=skill.get("location_class"),
        frontmatter_valid=skill.get("frontmatter_valid"),
    )
    discovery = timestamp(skill["discovered_at"])
    created = timestamp(skill["created_at"])
    row["repository_age_days"] = (
        (discovery - created).total_seconds() / 86400
        if created and created <= discovery
        else None
    )
    row.update(
        skill_path=skill["path"],
        expected_blob=skill["file_sha"],
        contributors=None,
        total_source_lines=None,
    )
    stage = "metadata"
    files = []
    try:
        meta = api.get(endpoint)
        if meta["data"].get("private"):
            raise AcquisitionError("repository_private")
        row.update(
            default_branch=meta["data"]["default_branch"],
            acquired_at=meta["observed_at"],
        )
        stage = "revision"
        result = api.get(
            endpoint + "/commits",
            sha=row["default_branch"],
            until=skill["discovered_at"],
            per_page=1,
        )["data"]
        if not result:
            raise AcquisitionError("no_revision")
        commit = result[0]
        revision = commit["sha"]
        anchor = timestamp(commit["commit"]["committer"]["date"])
        if anchor is None or anchor > discovery:
            raise AcquisitionError("invalid_revision_date")
        tree = commit["commit"]["tree"]["sha"]
        row.update(revision=revision, tree=tree, revision_at=anchor.isoformat())
        stage = "tree"
        response = api.get(endpoint + "/git/trees/" + tree, recursive=1)["data"]
        if response["truncated"] or response["sha"] != tree:
            raise AcquisitionError("incomplete_or_wrong_tree")
        entries = [e for e in response["tree"] if regular(e)]
        stage = "skill_blob"
        if not any(
            e["path"] == skill["path"] and e["sha"] == skill["file_sha"]
            for e in entries
        ):
            raise AcquisitionError("skill_blob_mismatch")
        row["verified"] = True
        code = list(inventory(entries, expanded))
        skills = [e for e in entries if Path(e["path"]).name == "SKILL.md"]
        row.update(
            source_file_count=len(code),
            skill_file_count=len(skills),
            extension_counts=json.dumps(
                Counter(extensions(expanded)[Path(e["path"]).suffix] for e in code),
                sort_keys=True,
            ),
        )
        notices = [
            e
            for e in entries
            if Path(e["path"]).name.upper().startswith(("LICENSE", "COPYING", "NOTICE"))
        ]
        row["license_evidence"] = json.dumps(
            {e["path"]: e["sha"] for e in notices}, sort_keys=True
        )
        if not any(
            "/" not in e["path"]
            and e["path"].upper().startswith(("LICENSE", "COPYING"))
            for e in notices
        ):
            raise AcquisitionError("no_root_license_evidence")
        counts = Counter(e["sha"] for e in entries)
        stage = "file_metrics"

        def metrics(path, sha, raw, kind):
            return {
                "repo": repo,
                "revision": revision,
                "path": path,
                "blob": sha,
                **content_metrics(raw, sha),
                "tree_matches": counts[sha],
                **history(api, endpoint, revision, path, anchor),
                "kind": kind,
                "location_class": skill.get("location_class")
                if kind == "skill"
                else None,
                "frontmatter_valid": skill.get("frontmatter_valid")
                if kind == "skill"
                else None,
                "file_status": "observed",
            }

        files.append(
            metrics(skill["path"], skill["file_sha"], skill["content"], "skill")
        )
        eligible = [
            e
            for e in code
            if 0 < e.get("size", 0) <= CAP
            and extensions(expanded)[Path(e["path"]).suffix] == skill["language"]
        ]
        row["eligible_source_paths"] = len(eligible)
        for entry in sorted(eligible, key=lambda e: rank(repo, e["path"]))[:5]:
            path, sha = entry["path"], entry["sha"]
            try:
                blob = api.get(endpoint + "/git/blobs/" + sha)["data"]
                if blob["encoding"] != "base64":
                    raise AcquisitionError("unsupported_encoding")
                raw = base64.b64decode("".join(blob["content"].split()), validate=True)
                if len(raw) != entry["size"] or b"\0" in raw:
                    raise AcquisitionError("size_mismatch_or_binary")
                files.append(metrics(path, sha, raw, "source"))
            except (AcquisitionError, ValueError) as error:
                files.append(
                    {
                        "repo": repo,
                        "revision": revision,
                        "path": path,
                        "blob": sha,
                        "kind": "source",
                        "file_status": str(error)
                        if isinstance(error, AcquisitionError)
                        else "invalid_blob_or_utf8",
                    }
                )
        row["status"] = (
            "measured"
            if any(
                f["kind"] == "source" and f["file_status"] == "observed" for f in files
            )
            else "no_measured_source"
        )
    except AcquisitionError as error:
        row["status"] = f"{stage}:{error}"
    if row.get("eligible_source_paths") is not None:
        measured = [
            f["physical_lines"]
            for f in files
            if f["kind"] == "source" and f["file_status"] == "observed"
        ]
        row["measured_source_files"] = len(measured)
        row["sampled_source_lines"] = sum(measured) if measured else None
    return row, files


def report(output, results, counts):
    output.mkdir(parents=True, exist_ok=True)
    repos = [repo for repo, _ in results]
    files = [row for _, rows in results for row in rows]
    cohorts = {
        kind: [r for r in files if r["kind"] == kind] for kind in ("skill", "source")
    }
    paired = []
    for repo, rows in results:
        for metric in METRICS:
            skill = next((r.get(metric) for r in rows if r["kind"] == "skill"), None)
            code = [
                r[metric]
                for r in rows
                if r["kind"] == "source" and r.get(metric) is not None
            ]
            if skill is not None and code:
                paired.append(
                    {
                        "repo": repo["repo"],
                        "language": repo["language"],
                        "metric": metric,
                        "skill": skill,
                        "source_median": median(code),
                        "source_n": len(code),
                        "skill_minus_source": skill - median(code),
                    }
                )
    for name, rows, required in (
        ("repositories", repos, ("repo", "status")),
        ("skills", cohorts["skill"], ("repo", "revision", "path", "blob", *METRICS)),
        (
            "source_files",
            cohorts["source"],
            ("repo", "revision", "path", "blob", *METRICS),
        ),
        (
            "paired",
            paired,
            (
                "repo",
                "language",
                "metric",
                "skill",
                "source_median",
                "source_n",
                "skill_minus_source",
            ),
        ),
    ):
        fields = list(dict.fromkeys([*required, *(key for row in rows for key in row)]))
        write_csv(output / f"{name}.csv", rows, fields)
    stats = {
        metric: {
            kind: describe([{metric: r.get(metric)} for r in rows], metric)
            for kind, rows in cohorts.items()
        }
        for metric in METRICS
    }
    for metric in METRICS:
        values_by_kind = {
            kind: sorted(r[metric] for r in rows if r.get(metric) is not None)
            for kind, rows in cohorts.items()
        }
        if not any(values_by_kind.values()):
            continue
        figure, axis = chart(
            metric.replace("_", " ").capitalize(),
            "Verified repository snapshots · eligible file observations",
        )
        for kind, values in values_by_kind.items():
            if values:
                axis.step(
                    [values[0], *values],
                    [100 * i / len(values) for i in range(len(values) + 1)],
                    where="post",
                    label=f"{kind} (n={len(values)})",
                )
        axis.set_xscale("symlog", linthresh=1)
        axis.set_ylabel("Cumulative %")
        axis.legend()
        save(output, metric, figure, "Source files are clustered within repositories.")
    differences = {(r["repo"], r["metric"]): r["skill_minus_source"] for r in paired}
    summary = {
        "measured_repositories": sum(r["status"] == "measured" for r in repos),
        "source_status": dict(Counter(r["file_status"] for r in cohorts["source"])),
        "seed": SEED,
        "database_sha256": DATABASE_SHA256,
        "api": dict(counts),
        "attempted": len(repos),
        "verified": sum(bool(r.get("verified")) for r in repos),
        "by_language": {
            lang: dict(Counter(r["status"] for r in repos if r["language"] == lang))
            for lang in sorted({r["language"] for r in repos})
        },
        "statistics": stats,
        "paired_differences": {
            metric: describe(
                [
                    {"skill_minus_source": differences.get((r["repo"], metric))}
                    for r in repos
                ],
                "skill_minus_source",
            )
            for metric in METRICS
        },
    }
    (output / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--expanded", action="store_true")
    parser.add_argument("--cache", type=Path, default=Path("data/issue3-cache"))
    parser.add_argument(
        "--database", type=Path, default=Path("data/agent_skills_sample.db")
    )
    args = parser.parse_args()
    validate_database(args.database)
    with closing(open_database(args.database)) as db:
        selected = select(db, args.expanded)
    token = (
        os.environ.get("GH_TOKEN")
        or subprocess.check_output(["gh", "auth", "token"], text=True).strip()
    )
    api = API(args.cache, token)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda skill: acquire(api, skill), selected))
    output = args.output or Path(
        "outputs/issue3-expanded" if args.expanded else "outputs/issue3"
    )
    report(output, results, api.counts)


if __name__ == "__main__":
    main()
