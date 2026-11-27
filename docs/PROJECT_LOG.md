# Project log

## 2026-11-24 · Phase 0 foundation

- Inspected the initial repository, which contained a README and a Python ignore template. Expanded both for the research project.
- Verified the challenge questions and consulted the sample and full dataset documentation. Recorded source roles and collection caveats in [SOURCES.md](SOURCES.md).
- Added the project context, team workflow, traceability logs, and a locked Python workspace. Dataset acquisition and research experiments remain for later phases.

### Verification

- Created a fresh virtual environment using `uv sync --locked` with Python 3.13.18. The sandbox could not resolve PyPI, so resolution and installation used cached PyPI artifacts in offline mode.
- Ruff lint and format checks passed. Pytest passed the single import smoke test.
- `git diff --check` passed. `git check-ignore` confirmed representative dataset, output, environment, credentials, and cache paths.
- Verified the lockfile and local Markdown links. A separate read-only Codex reviewer repeated the checks, reviewed the scope and sources, and flagged that setup and pytest use the source tree differently. The README now explains both.

## 2026-11-24 · Phase 1 sample exploration

- Created `codex/phase-1-dataset-exploration` from the checked-out Phase 0 foundation. The local `main` did not yet contain that foundation. The requested branch command used the existing Phase 0 work as its base.
- Delivered the pinned acquisition and validation workflow, exploratory profile, data dictionary, metric feasibility matrix, comparator screen, and replayable validation skill. See [EXPLORATION.md](EXPLORATION.md) and [DECISIONS.md](DECISIONS.md).
- Focused `uv run --locked pytest tests/test_phase1_sample.py` passed four tests. The full `uv run --locked pytest` passed five. `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, and `git diff --check` passed. The ZIP, DB, and generated outputs were confirmed Git-ignored. The [experiment log](EXPERIMENT_LOG.md) records acquisition, regeneration, and rerun commands. The [AI usage log](AI_USAGE.md) records the independent review.
- Team approval, collaborator replication, and the historical comparator and follow-up pilots remain open.

## 2026-11-24 · Team coordination setup

- Updated the README as the project entry point with Phase 1 progress, setup, roadmap, document roles, and links to seven broad unassigned GitHub issues.
- Created issues #3–#9 for traditional metrics, NLP validation, comparison cohort, statistical evaluation, integration and review, visuals, and final submission work.
- The private [GitSkills Research Roadmap project board](https://github.com/users/Chickerson64/projects/1) was created manually and is linked to the repository. This resolves the earlier blocker: the workspace CLI continued to report an invalid token after the reported refresh, and the available connector lacked Project operations.
- Local files remain uncommitted. No push was made.

- 2026-11-24 follow-up: linked the verified project URL in README and PLAN. No issues were added, and no commit or push was made.

## 2026-11-24 · Phase 1 basic metrics export

- Added a command that exports one row per distinct content hash with verified document-size measures and observed occurrence and repository counts. The CSV excludes source text; a JSON sidecar records the sample revision, checksum, unit, and definitions. See [DATA_PROVENANCE.md](DATA_PROVENANCE.md).
- Workspace diagnostics reported no code errors. The focused pytest suite and Ruff checks could not run because Python and uv were unavailable; the pinned database is also absent from this workspace, so the export was not generated.

## 2026-11-24 · Phase 1 Jev pilot setup

- Added a provisional Defapi Decisions API pipeline that selects up to 25 distinct hashes from the pinned sample by default, asks Jev for activation clarity, instruction actionability, and prose readability scores, and writes score-only CSV output with run metadata. A `--send` flag is required for external requests; the Defapi API key is read from the environment, and interrupted runs can resume. Rubric definitions and run instructions are in [DATA_PROVENANCE.md](DATA_PROVENANCE.md) and [METRIC_FEASIBILITY.md](METRIC_FEASIBILITY.md).
- The project user approved using the full pinned public-skill sample as the pilot selection frame, so the per-hash allowlist was removed. The default 25-hash sample and explicit `--send` requirement remain; full-sample submission requires `--all --send`. The provider was corrected from OpenRouter to Defapi after the user clarified their account. A Defapi response was received, but local CSV persistence failed because two row fields were absent from the CSV schema; the fix adds those fields and supports resuming its header-only output. Added synthetic tests for full-sample selection, Defapi request schema, score normalization, response parsing, CSV schema alignment, and resumable output. Workspace diagnostics found no code errors, but automated tests were not run in this session.
## Issue 4 traditional metrics

Delivered the descriptive pilot and sample-scale pipeline on the Issue 4 branch.
[Definitions and results](TRADITIONAL_METRICS.md) record the proposed Issue 3
measurement alignment and remaining team decisions.

## Issue 3 source comparison

Ran the authorized 18-repository pilot. The cohort record documents 15
verified skill blobs and 12 paired repositories. Expansion and adoption of
the research design remain team decisions. [Pilot record](SOURCE_CODE_COHORT.md#issue-3-acquisition-pilot)

## Issue 3 eligibility review

Completed the [offline frame audit](COHORT_ELIGIBILITY_AUDIT.md). The broader cohort remains a team decision.

The reviewed nine-language pilot is complete. Full-frame acquisition planning remains open. [Expanded results](SOURCE_CODE_COHORT.md#expanded-results-and-acquisition-budget)

Full Issue 3 acquisition started from the frozen nine-language manifest.
See the [acquisition record](SOURCE_CODE_COHORT.md#full-nine-language-acquisition)
for milestone outputs, interpretation and the Codex resume procedure.

The team finalized the 3,743-repository scope. The [Mac migration runbook](ISSUE3_MAC_MIGRATION.md)
is ready for cutover after the implementation is published.

## 2026-11-27 · Regression datasets

Published a central dataset handoff for Leo with the Issue #4 predictors,
reuse outcomes and history, plus the final Issue #3 comparison tables.
Verified source equality, row counts and join keys. The Issue #7 pilot did
not produce a predictor CSV. [Dataset inventory](../datasets/README.md).
