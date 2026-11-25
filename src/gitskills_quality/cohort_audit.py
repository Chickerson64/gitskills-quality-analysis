"""Audit Issue 3's repository selection on the pinned SQLite sample."""

import argparse
import json
from collections import Counter
from contextlib import closing
from pathlib import Path

from gitskills_quality.comparison import CAP, EXTENSIONS
from gitskills_quality.explore import write_csv
from gitskills_quality.figures import TEAL, chart, save
from gitskills_quality.sample import DATABASE_SHA256, open_database, validate_database

FILTERS = (
    "metadata",
    "nonfork",
    "license",
    "language",
    "exact_filename",
    "standard_location",
    "representative_join",
    "valid_frontmatter",
    "content_size",
)
ADDITIONAL_LANGUAGES = {"Shell", "Rust", "Go", "C#", "C++", "Java"}
SCENARIOS = {
    "current": (),
    "no_frontmatter": ("valid_frontmatter",),
    "any_location": ("standard_location",),
    "neither": ("valid_frontmatter", "standard_location"),
    "expanded_languages": ("language",),
    "expanded_combined": ("language", "valid_frontmatter", "standard_location"),
    "all_recorded_languages": ("language",),
    "broader_combined": ("language", "valid_frontmatter", "standard_location"),
}
SQL = """
SELECT r.full_name AS repo, r.language AS recorded_language,
       CASE WHEN TRIM(COALESCE(r.license,'')) = '' THEN 'missing'
            WHEN r.license IN ('MIT','Apache-2.0','BSD-2-Clause','BSD-3-Clause','ISC')
            THEN 'allowed' ELSE 'ineligible' END AS license_status,
       r.metadata_fetched = 1 AS metadata, r.is_fork = 0 AS nonfork,
       a.file_sha, a.path, a.filename = 'SKILL.md' AS exact_filename,
       a.location_class IN ('canonical','skills-dir') AS standard_location,
       p.file_sha IS NOT NULL AS representative_join,
       p.frontmatter_valid = 1 AS valid_frontmatter,
       LENGTH(CAST(p.content AS BLOB)) BETWEEN 1 AND ? AS content_size
FROM repos r LEFT JOIN artifacts a ON a.repo_full_name = r.full_name
LEFT JOIN artifacts p ON p.file_sha = a.file_sha AND p.dedup_primary = 1
"""


def eligible(rows, required):
    return [r for r in rows if r["path"] is not None and all(r[k] for k in required)]


def audit(db, output):
    rows = [dict(r) for r in db.execute(SQL, (CAP,))]
    for row in rows:
        row["language"] = row["recorded_language"] in EXTENSIONS.values()
        row["license"] = row["license_status"] == "allowed"
    repos = {r["repo"]: r for r in rows}
    total = len(repos)
    full = len({r["repo"] for r in eligible(rows, FILTERS)})
    filters = []
    for i, key in enumerate(FILTERS):
        independent = len({r["repo"] for r in eligible(rows, (key,))})
        cumulative = len({r["repo"] for r in eligible(rows, FILTERS[: i + 1])})
        without = len({r["repo"] for r in eligible(rows, set(FILTERS) - {key})})
        filters.append(
            dict(
                filter=key,
                independent=independent,
                percent=100 * independent / total,
                cumulative=cumulative,
                solely_excluded=without - full,
                recovered=without - full,
            )
        )
    cohorts = []
    languages = []
    for scenario, removed in SCENARIOS.items():
        selected = eligible(rows, set(FILTERS) - set(removed))
        if scenario in {"expanded_languages", "expanded_combined"}:
            allowed = set(EXTENSIONS.values()) | ADDITIONAL_LANGUAGES
            selected = [r for r in selected if r["recorded_language"] in allowed]
        by_repo = {
            r["repo"]: r for r in selected if (r["recorded_language"] or "").strip()
        }
        selected = [r for r in selected if r["repo"] in by_repo]
        cohorts.append(
            dict(
                cohort=scenario,
                repositories=len(by_repo),
                unique_skills=len({r["file_sha"] for r in selected}),
                occurrences=len(selected),
            )
        )
        counts = Counter(r["recorded_language"] for r in by_repo.values())
        for language, count in counts.most_common():
            subset = [r for r in selected if r["recorded_language"] == language]
            languages.append(
                dict(
                    cohort=scenario,
                    language=language,
                    repositories=count,
                    unique_skills=len({r["file_sha"] for r in subset}),
                    occurrences=len(subset),
                )
            )
    others = {r["repo"]: r for r in eligible(rows, set(FILTERS) - {"license"})}
    licenses = [
        dict(
            status=status,
            all_repositories=sum(r["license_status"] == status for r in repos.values()),
            passes_other_filters=sum(
                r["license_status"] == status for r in others.values()
            ),
        )
        for status in ("allowed", "missing", "ineligible")
    ]
    output.mkdir(parents=True, exist_ok=True)
    for name, records in (
        ("filters", filters),
        ("cohorts", cohorts),
        ("languages", languages),
        ("licenses", licenses),
    ):
        write_csv(output / f"{name}.csv", records, list(records[0]))
    (output / "audit.json").write_text(
        json.dumps(
            dict(
                database_sha256=DATABASE_SHA256,
                total=total,
                filters=filters,
                cohorts=cohorts,
                languages=languages,
                licenses=licenses,
            ),
            indent=2,
        )
        + "\n"
    )
    figure, axis = chart(
        "Repository eligibility waterfall",
        f"Pinned GitSkills sample · {total:,} repositories",
        height=6.5,
        left=0.30,
    )
    labels = ["Starting frame", *(r["filter"].replace("_", " ") for r in filters)]
    values = [total, *(r["cumulative"] for r in filters)]
    loss = [0, *(before - after for before, after in zip(values, values[1:]))]
    axis.barh(labels, values, color=TEAL, label="Remaining")
    axis.barh(labels, loss, left=values, color="#c8d6de", label="Removed at step")
    for i, (value, removed) in enumerate(zip(values, loss)):
        axis.text(
            value + removed + total * 0.012, i, f"{value:,}", va="center", fontsize=9
        )
    axis.set_xlim(0, total * 1.13)
    axis.invert_yaxis()
    axis.legend(loc="lower right")
    save(
        output,
        "eligibility_waterfall",
        figure,
        "Filters apply to the same occurrence within each repository.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--database", type=Path, default=Path("data/agent_skills_sample.db")
    )
    parser.add_argument(
        "--output", type=Path, default=Path("outputs/issue3-eligibility")
    )
    args = parser.parse_args()
    validate_database(args.database)
    with closing(open_database(args.database)) as db:
        audit(db, args.output)


if __name__ == "__main__":
    main()
