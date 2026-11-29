# AI usage

AI may support implementation and repository documentation. The team authors the academic report without AI-generated prose.

## 2026-11-24 · Phase 0

- **Tool and scope.** Codex inspected the repository, consulted public challenge and dataset documentation, authored the repository scaffold and project documentation, and ran development checks.
- **Spec-driven work and context engineering.** The user’s Phase 0 brief set the acceptance criteria. The repository now carries its intent, requirements, roadmap, and agent instructions in dedicated files. Open methodology decisions remain visible.
- **Scoped delegation and independent review.** A separate Codex subagent reviewed the foundation read-only, repeated development and documentation checks, and identified an onboarding ambiguity that was corrected in the README.
- **Automated verification.** The lockfile and local Ruff and pytest commands provide repeatable checks. Outcomes are recorded in [PROJECT_LOG.md](PROJECT_LOG.md).
- **Human ownership.** The brief supplied the scope and report boundary. Major research design decisions remain pending team approval in [DECISIONS.md](DECISIONS.md).

## Planned practices

- Use scoped implementation delegation for bounded tasks with clear file ownership and acceptance checks.
- Create reusable agent skills once schema audits or provenance checks have stabilized into repeatable workflows.
- Ask a teammate to independently reproduce a pilot result. Record the commands and outcomes.
- Obtain human approval for major decisions on cohorts, operational definitions, and interpretation.

For future AI-assisted work, record the date, tool, purpose, affected files, checks or reviews, and any limitations. Credit human contributions using actual pull requests and review records.

## 2026-11-24 · Phase 1

- **Codex implementation.** The principal agent created the requested local branch, inspected official documentation, acquired and validated the pinned sample, wrote the profiler, figures, focused synthetic tests and technical records, and ran verification. It treated retrieved records as data and emitted aggregate results.
- **Scoped delegation.** Three Codex subagents independently audited schema and provenance, assessed metric feasibility and chronology, and investigated source-code comparison. They owned [DATA_DICTIONARY.md](DATA_DICTIONARY.md), [METRIC_FEASIBILITY.md](METRIC_FEASIBILITY.md), and [SOURCE_CODE_COHORT.md](SOURCE_CODE_COHORT.md), respectively. The schema and metric agents independently verified source data, including Git blob hashes. The cohort agent ran the candidate queries and checked the official access documentation.
- **Skill creation and exercise.** The principal agent loaded the bundled skill-creator instructions and created [gitskills-sample-validation](../.agents/skills/gitskills-sample-validation/SKILL.md) in the repository discovery directory. The bundled quick validator passed using PyYAML in a temporary uv environment. A separate reviewer explicitly loaded the repository skill from its file, ran checksum and SQLite validation, generated outputs independently, and checked denominators and relationships. Automatic skill discovery was not tested in a new Codex session.
- **Independent review.** A fourth subagent reviewed the acquisition, profiling, figures, method claims, and leakage risks read-only. It identified a clipped size title, a sibling query that included 75 zero-byte files, a direct NumPy import with only a transitive dependency, limited inline-code stripping, and an embedded NUL worth recording. The principal agent shortened the title, excluded zero-byte files, removed the direct dependency, documented the exact Markdown filter, and added the NUL count to JSON. The reviewer rechecked the fixes and reported no remaining material implementation findings.
- **Human ownership.** Team approval of candidate methods and comparator access is pending. The branch has no Phase 1 commits. The team owns the academic report and merge decision.

## 2026-11-24 · Phase 1 basic metrics export

- **Copilot SDK implementation.** Added a content-level export for verified size and exact-copy counts, plus focused synthetic tests and reproduction documentation. The CSV excludes raw skill text and its metadata records the pinned input revision and checksum.
- **Verification limits.** Workspace diagnostics reported no code errors. Pytest and Ruff could not be run because Python, uv, and the sample database were unavailable in this environment. No sample metrics were generated.

## 2026-11-24 · Phase 1 Jev pilot setup

- **Copilot SDK research and implementation.** Initially used OpenRouter documentation, then corrected the provider to Defapi after the user clarified their account and supplied the provider's Decisions endpoint and typed request/response examples. Updated the three-metric Jev pipeline, explicit send opt-in, resumable score output, focused synthetic tests, and reproduction notes. The project user approved using all hashes in the pinned public-skill sample as the pilot selection frame, removing the per-hash allowlist. No skill content or API credentials were sent by the assistant.
- **User-reported API attempts.** The earlier OpenRouter-configured command, run with a Defapi credential, returned HTTP 401; its request body may have reached OpenRouter. After the provider correction, Defapi returned a score response but local CSV persistence failed because the row schema omitted two provenance fields. No key or raw skill text is recorded here.
- **Research status.** The 0–4 rubric anchors and normalized 0–1 scores are exploratory candidates for team review. Human-label validation, language coverage, Defapi terms/data handling, and actual Defapi API run results remain outstanding.
## Issue 4 traditional metrics

Codex used the GitSkills sample validation skill to validate the pinned inputs
and regenerate the audit. A separate read-only reviewer independently reconciled
group, occurrence and history counts in SQLite and recommended explicit coverage
denominators, a visible first ECDF jump and clearer leakage limits. The main
agent applied those changes and ran focused checks and full regeneration.

## Issue 3 source comparison

Codex implemented the bounded pipeline and verified it with mocked repository
responses. A separate read-only reviewer reproduced the Phase 1 candidate
frame counts and flagged paired denominators, root licensing evidence, and
inventory labels. Codex addressed those findings and replayed the live pilot
from cache with two uncached failures retried.

## Issue 3 eligibility audit

Codex implemented the offline counterfactual audit, rendered the waterfall, and independently checked the current-frame totals with SQLite.

## Issue 3 expanded pilot

Codex implemented and tested the separate expanded mode. A read-only reviewer checked original selection parity and expanded eligibility and classified 12 sampled nonstandard paths. The review identified the empty Java invalid-front-matter stratum, addressed with a labeled deterministic fallback.

## Issue 3 full acquisition

Codex implemented manifest freezing, persistent batch and outcome records,
and repository-level paired estimates. A separate read-only reviewer reconciled
the live manifest against the pinned database and independently exercised
interruption and resume with synthetic results. The review identified
authentication failures and ordinary 403s as distinct from quota failures.
Codex updated their handling and added regression coverage for checkpoint
reuse, deferred retries and effect denominators.

Codex added unattended quota handling, safe stop and read-only monitoring,
verified the lifecycle with mocked tests, and prepared the second-Mac runbook.
## 2026-11-25 · Additional exploratory Jev rubrics

Copilot SDK implemented a separate resumable exporter for six user-selected
candidate dimensions: failure recovery, safety boundaries, state/repeatability,
navigability, cohesion, and modularity/composability. It reuses the established
Defapi endpoint/model conventions and pinned-sample selection while keeping
outputs separate from the original three-metric CSV. Added synthetic tests for
the six rubrics, response validation, output persistence, and resume behavior.
No skill text was sent to the API during implementation or validation. The new
dimensions remain exploratory pending team review; commands are documented in
[DATA_PROVENANCE.md](DATA_PROVENANCE.md).

## 2026-11-25 · Exploratory modeling implementation

Copilot SDK added the count-regression script, its synthetic test, the
scikit-learn dependency, and reproduction notes. The implementation compares a
random forest with a training-set median baseline for copy and repository
counts. Ruff and the full synthetic/project test suite passed. It then ran the
script against the available 13,000-row skill and Jev exports; commands,
checksums, and results are in [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md). The
database is not present in this workspace, and no new raw-data metrics were
generated. The split and model remain exploratory pending team approval.

## 2026-11-25 · Regression with six additional Jev metrics

Copilot SDK extended the regression input join to include the six new Jev
quality scores and inferred language, added synthetic coverage, and ran the
model on the existing full skill and Jev exports. All 32 project tests passed.
Repeat model outputs were byte-identical after setting the forest to serial
execution. No new Jev API calls or skill-text submissions were made. The
held-out comparison and limitations are recorded in
[EXPERIMENT_LOG.md](EXPERIMENT_LOG.md).

## 2026-11-27 · Regression dataset handoff

Codex organized existing derived CSVs and verified source equality and join
keys without regenerating acquisition or analysis outputs.

## 2026-11-29 · PR #15 integration

Codex reviewed the regression changes, merged current main into the PR branch,
and retained both contributions to this log. It updated the README command to
use the centralized traditional predictors, checked the 13,000-hash joins and
reuse counts, and ran the locked tests and Ruff checks. The model source and
checked-in datasets and exports matched their respective parent commits.

## 2026-11-29 · Popularity regression pipeline

Cursor Cloud agent implemented a separate exploratory copy-count regression
comparing feature groups A–H (traditional, NLP, popularity, and combined
repository metadata) without modifying Leo's existing model module or prior
result paths. It acquired the pinned SQLite sample locally, selected earliest
repositories with deterministic tie-breaks, used a repository-grouped holdout,
wrote synthetic tests, generated consolidated CSV/figure outputs under
`outputs/popularity-regression/`, and recorded the run in
[EXPERIMENT_LOG.md](EXPERIMENT_LOG.md). No new scraping or model-API calls were
made.

After coordinator review of metrics, the same agent computed all-occurrence
train/test repository overlap without rerunning models, preserved compact
results under [`docs/artifacts/popularity-regression/`](artifacts/popularity-regression/),
updated limitations, and opened a PR for review.

## 2026-11-29 · Binary reuse classification companion

Cursor Cloud agent added a lightweight binary classification pipeline
(`copy_count = 1` vs `> 1`) reusing the regression analysis frame, feature
groups A–H, and grouped holdout. It wrote synthetic tests, produced metrics and
figures under `outputs/popularity-classification/`, preserved compact artifacts
in [`docs/artifacts/popularity-classification/`](artifacts/popularity-classification/),
and updated [EXPERIMENT_LOG.md](EXPERIMENT_LOG.md). Prior regression outputs were
not modified. After review, the classification results were committed and pushed
to PR #16.

## 2026-11-29 · Repository star-count regression

Cursor Cloud agent implemented a separate repository-level stars regression
from aggregated skill features and non-popularity metadata, excluding stars and
forks as predictors. It added synthetic tests, generated metrics/figures under
`outputs/stars-regression/`, preserved compact artifacts in
[`docs/artifacts/stars-regression/`](artifacts/stars-regression/), and updated
[EXPERIMENT_LOG.md](EXPERIMENT_LOG.md). Previous copy-count experiments were not
modified. After approval, stars artifacts and a verified
[RESEARCH_RESULTS.md](RESEARCH_RESULTS.md) handoff were committed to PR #16.
Source-comparison median paired differences in the handoff were corrected from
the 100-repository checkpoint to the full 2,873-pair acquisition frame.
