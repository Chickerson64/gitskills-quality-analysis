# GitSkills Quality Analysis

CSU CS440 Group 18 is studying agent skills for the MSR 2027 GitSkills Mining Challenge. We ask whether we can create metrics using Typesafe AI's System One model Jev, and how they relate to skill copy count and repository stars

Github Link: https://github.com/Chickerson64/gitskills-quality-analysis.git 

## Setup

Install Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/), then from the repository root run:

```sh
uv sync --locked --python 3.13
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

## Project context

[INTENT.md](INTENT.md) and [SPEC.md](SPEC.md) define the research questions and requirements. [PLAN.md](PLAN.md) tracks phases. [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) describe repository work. Technical evidence is kept in [docs/](docs/), including the data dictionary, feasibility records, decisions, source register, and project, experiment, and AI usage logs. The academic report is written by the team.

## Reproducible run guide

Run commands from the repository root unless a command explicitly says otherwise.
The repository does not include the large raw SQLite database or raw skill text.
The pinned acquisition command below recreates `data/agent_skills_sample.db` and
its archive. Several derived CSVs and compact reports are also checked in under
`datasets/` and `docs/artifacts/`; use the dataset guide to identify joins and
outcome columns.

### 1. Environment and pinned sample

```sh
uv sync --locked --python 3.13
PYTHONPATH=src uv run --locked python -m gitskills_quality.sample
PYTHONPATH=src uv run --locked python -m gitskills_quality.sample --validate-only
```

The first command downloads the revision-pinned ZIP, extracts the SQLite database,
and verifies archive/database sizes and SHA-256 hashes. The second command only
validates files already in `data/`. Acquisition and validation require no API key;
see [data provenance](docs/DATA_PROVENANCE.md) for the exact revision and checksums.

### 2. Offline Phase 1 exports

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.explore --output-dir outputs/phase1
PYTHONPATH=src uv run --locked python -m gitskills_quality.basic_metrics --output-dir outputs/phase1
PYTHONPATH=src uv run --locked python -m gitskills_quality.traditional --output-dir outputs/issue4
PYTHONPATH=src uv run --locked python -m gitskills_quality.cohort_audit --output outputs/issue3-eligibility
```

These commands profile the SQLite schema and content, write basic per-hash metrics,
compute traditional/reuse/history measures, and audit repository eligibility.
They do not send skill text to an external service.

### 3. Exploratory Jev exports

Note: Jev outputs are provided in the repository in the [outputs/](outputs/) folder so it is not required to pay for API credits if you do not want to recompute them

Jev preflights do not send text. Sending text is opt-in and requires
`DEFAPI_API_KEY`; review the privacy, terms, and data-handling limitations before
using `--send`.

```sh
read -rsp "Defapi API key: " DEFAPI_API_KEY
printf '\n'
export DEFAPI_API_KEY

PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_metrics --send --output-dir outputs/phase1/jev-defapi-pilot
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_metrics --all --send --output-dir outputs/phase1/jev-defapi-full
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_quality_metrics --send --output-dir outputs/phase1/jev-quality-pilot
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_quality_metrics --all --send --output-dir outputs/phase1/jev-quality-full
```

The default is a deterministic 25-hash preflight. `--all --send` is the explicit
full-sample run. Use `--resume --send` only with the same database, selection,
rubric version, seed, and output directory.

### 4. Modeling and comparison experiments

The main inputs are `outputs/phase1/skill_metrics.csv`,
`datasets/skills/blob_predictors.csv`, and the full Jev CSVs listed below.
When data and API exports are recreated, run:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.model \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --output-dir outputs/model/with-centralized-predictors

PYTHONPATH=src uv run --locked python -m gitskills_quality.popularity_regression \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --database data/agent_skills_sample.db \
  --output-dir outputs/popularity-regression

PYTHONPATH=src uv run --locked python -m gitskills_quality.popularity_classification \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --database data/agent_skills_sample.db \
  --output-dir outputs/popularity-classification

PYTHONPATH=src uv run --locked python -m gitskills_quality.stars_regression \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --database data/agent_skills_sample.db \
  --output-dir outputs/stars-regression
```

The source-comparison pilots require GitHub CLI authentication and network
access. The bounded runner is:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison \
  --output outputs/issue3-reviewed --cache data/issue3-cache
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison --expanded \
  --output outputs/issue3-expanded --cache data/issue3-expanded-cache
```

The full resumable run is:

```sh
UV_CACHE_DIR=/tmp/gitskills-phase1-uv MPLCONFIGDIR=/tmp/gitskills-phase1-mpl \
  PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison_full \
  --state data/issue3-full --output outputs/issue3-full --budget 1500
```

Use `--status` to inspect checkpoints without network acquisition. Repeat the
same state and output paths to resume; see [the source comparison protocol](docs/SOURCE_CODE_COHORT.md)
and [the Mac resume runbook](docs/ISSUE3_MAC_MIGRATION.md).

### 5. Verification

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

The tests use fixtures and mocks where external APIs or the raw database would
otherwise be needed. `git diff --check` is an additional useful repository check.

## Source-file guide

| Module | Run form | What it computes or produces |
|---|---|---|
| `sample.py` | `python -m gitskills_quality.sample` | Downloads or validates the pinned ZIP/SQLite files and verifies their exact size and SHA-256. |
| `explore.py` | `python -m gitskills_quality.explore` | Audits schema, joins, copy groups, content, history coverage, missing fields, repository metadata, distributions, and Phase 1 figures. |
| `basic_metrics.py` | `python -m gitskills_quality.basic_metrics` | Exports one row per distinct Git blob for bytes, characters, line counts, copy/repository counts, and upstream body size. |
| `figures.py` | Imported by `explore.py` | Renders the PNG/SVG Phase 1 copy, size, history, and missing-data figures. It has no standalone CLI. |
| `traditional.py` | `python -m gitskills_quality.traditional` | Computes blob size/front matter, exact reuse, repository count, path age/touch, and history coverage; supports a bounded `--limit-blobs` pilot. |
| `cohort_audit.py` | `python -m gitskills_quality.cohort_audit` | Applies repository eligibility filters and compares alternative cohorts, languages, licenses, and a repository-level eligibility waterfall. |
| `comparison.py` | `python -m gitskills_quality.comparison` | Runs the bounded same-tree GitHub source comparison; pairs skill files with median sampled source-file metrics in eligible repositories. |
| `comparison_full.py` | `python -m gitskills_quality.comparison_full` | Freezes and resumes full source acquisition, checkpoints GitHub/API outcomes, and aggregates paired metrics and effects at milestones. |
| `jev_metrics.py` | `python -m gitskills_quality.jev_metrics` | Preflights or sends representative skill text to Defapi for three 0–4 Jev rubric scores and resumable 0–1 CSV outputs. |
| `jev_quality_metrics.py` | `python -m gitskills_quality.jev_quality_metrics` | Reuses the pinned Jev selection/API conventions for six exploratory quality dimensions. |
| `model.py` | `python -m gitskills_quality.model` | Joins skill/traditional/Jev predictors and evaluates a median baseline versus random forest for copy and repository counts. |
| `popularity_regression.py` | `python -m gitskills_quality.popularity_regression` | Compares A–H feature groups in an exploratory copy-count regression with earliest-repository grouped holdout and permutation importance. |
| `popularity_classification.py` | `python -m gitskills_quality.popularity_classification` | Predicts singleton versus reused skill (`copy_count = 1` versus `> 1`) on the regression companion analysis frame. |
| `stars_regression.py` | `python -m gitskills_quality.stars_regression` | Predicts repository stars from aggregated skill features and non-popularity repository metadata, excluding stars/forks from predictors. |
| `__init__.py` | Imported as a package | Package marker only; it contains no standalone computation or CLI. |

The code modules write only aggregate metadata or row-level derived metrics unless
a named command says otherwise. Raw skill text is kept in the pinned SQLite
sample and should not be copied to generated CSVs or version control.
