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

## Issue 7 Stage B.1

The bounded local rubric comparison is complete. Wording, option position and Markdown transformations changed Laya choices, and score probabilities provided variation with mixed directional results. The matched synthetic Jev plan awaits explicit approval. [Experiment log](EXPERIMENT_LOG.md)

The authorized synthetic Jev run and offline matched comparison are complete. Both models completed every planned evaluation. Jev had stronger directional probability results on these cases, with discrete ties remaining common on frozen checks. Real-data scoring remains a team decision. [Matched comparison](NLP_METHODOLOGY.md#matched-jev-and-laya-comparison)

Stage B.2 local screening is complete. The frozen 24-pair suite separated directional edits from neutral changes. Laya passed no construct gate. The matched synthetic Jev plan is prepared for a separate authorization decision. [Experiment log](EXPERIMENT_LOG.md)

The final Stage B.2 matched comparison is complete. Jev discrete specificity alone met the frozen gate. The next proposed step is a bounded real-data feasibility pilot subject to rights and spending approval. [Final result](NLP_METHODOLOGY.md#final-stage-b2-outcome)

## Issue 7 pause

Paused after the final synthetic comparison. Aggregate numerical evidence and two comparison figures are available in [issue 7 artifacts](artifacts/issue7/). The [resume record](NLP_METHODOLOGY.md#issue-7-pause-and-resume) describes unresolved decisions and next steps.
