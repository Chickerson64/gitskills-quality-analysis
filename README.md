# GitSkills Quality Analysis

CSU CS440 Group 18 is studying agent skills for the MSR 2027 GitSkills Mining Challenge. We ask which software engineering measures transfer to skills and which observable indicators relate to reuse or later edits. Reuse and edits are proxies, not direct measures of quality.

## Progress

Phase 1 profiled the pinned official sample. It contains 29,786 file occurrences, 13,000 distinct contents, and 11,841 repositories. We found 3,378 content groups with multiple occurrences. Usable current-path history is available for 3,010 representative paths. The sample does not establish a baseline and follow-up window for measuring subsequent edits.

The sample audit and reproducible figures are documented in [exploratory results](docs/EXPLORATION.md). Acquisition, revision pin, checksums, and commands are in [data provenance](docs/DATA_PROVENANCE.md). Research choices remain subject to team approval.

## Roadmap

- **Phase 0, Foundation:** complete.
- **Phase 1, Dataset feasibility:** sample audit ready for team review.
- **Phase 2, Pilot:** approve metric definitions and cohorts, then test bounded size, copy, language, and comparison measures.
- **Phase 3, Analysis:** run approved analyses and sensitivity checks, then reproduce a result independently.
- **Phase 4, Handoff:** prepare technical results for the team-authored report and submission.

See [PLAN.md](PLAN.md) for milestones and [DECISIONS.md](docs/DECISIONS.md) for approval gates. The README and context documents state scope, requirements, decisions, and milestones. The data dictionary and feasibility records hold technical findings. Project, experiment, and AI usage logs track completed work and verification. GitHub issues track the work: [Traditional Skill Metrics](https://github.com/Chickerson64/gitskills-quality-analysis/issues/4), [NLP Metrics & Validation](https://github.com/Chickerson64/gitskills-quality-analysis/issues/7), [Source Code Comparison](https://github.com/Chickerson64/gitskills-quality-analysis/issues/3), [Statistical Modeling & Evaluation](https://github.com/Chickerson64/gitskills-quality-analysis/issues/5), [Integration, Testing & Research Review](https://github.com/Chickerson64/gitskills-quality-analysis/issues/6), [Visualizations & Portfolio Polish](https://github.com/Chickerson64/gitskills-quality-analysis/issues/8), and [Report, Presentation & Submission](https://github.com/Chickerson64/gitskills-quality-analysis/issues/9). The private [GitSkills Research Roadmap project board](https://github.com/users/Chickerson64/projects/1) tracks this work.

## Setup

Install Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/), then from the repository root run:

```sh
uv sync --locked --python 3.13
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

To retrieve and profile the sample, follow the [acquisition commands](docs/DATA_PROVENANCE.md). Raw data and generated outputs stay in ignored `data/` and `outputs/` directories.

## Exploratory count-regression pilot

The [model command](src/gitskills_quality/model.py) compares a random-forest
regressor with a training-set median baseline for observed `copy_count` and
`repository_count`. It uses one row per distinct hash, content size/line/body
measures, and—when supplied—front-matter validity and the three provisional
Jev scores. The six additional Jev quality scores are included with
`--jev-quality-csv`. Use the checked-in
[traditional predictors](datasets/skills/blob_predictors.csv) for front-matter
validity and the original skill export for the model's character counts and
reuse targets. See the [dataset guide](datasets/README.md) for the shared
`file_sha` keys and outcome definitions.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.model \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --output-dir outputs/model/with-centralized-predictors
```

The optional inputs may be omitted. Results are written to `model_metrics.json`
and `test_predictions.csv`; the JSON records input checksums, features, split,
model settings, and held-out MAE, RMSE, and R². The default random hash-level
holdout is exploratory, not team-approved. It prevents the same exact hash
from appearing in both partitions, but repositories and related skills can
still overlap. Counts are snapshot reuse proxies, not quality labels or
time-ordered forecasts. Retrospective path age and touch counts are excluded
because history is incomplete and not consistently anchored before the
outcomes. See [metric feasibility](docs/METRIC_FEASIBILITY.md) and
[decisions](docs/DECISIONS.md) for pending research approvals.

## Project context

[INTENT.md](INTENT.md) and [SPEC.md](SPEC.md) define the research questions and requirements. [PLAN.md](PLAN.md) tracks phases. [AGENTS.md](AGENTS.md) and [CONTRIBUTING.md](CONTRIBUTING.md) describe repository work. Technical evidence is kept in [docs/](docs/), including the data dictionary, feasibility records, decisions, source register, and project, experiment, and AI usage logs. The academic report is written by the team.
