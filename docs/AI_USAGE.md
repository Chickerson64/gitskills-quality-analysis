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

## 2026-11-25 · Issue 7 Stage A

Codex read the issue and team proposal, inspected aggregate structural cues on 12 local sample documents, and drafted a methodology proposal. Two scoped research agents checked published readability, specificity and linguistic feature evidence. A separate read-only reviewer checked model claims, sampling and validation design. Review corrections aligned ratings with metric units, made action selection independent of extractors, restricted optional Laya evaluation to labeled action units, and added the model card's negative benchmark results. No model runs or annotations were produced. [Stage A methodology](NLP_METHODOLOGY.md)

## Issue 7 Stage B

Codex implemented the bounded runner and analysis. Scoped agents implemented preprocessing and transparent metrics, implemented and mocked the two model adapters, and independently tested installation and inference on Apple Silicon. A read-only review of the tracked implementation found issues with heading parsing, synthetic eligibility and chunk IDs, adapter identity, numeric summaries of missingness reasons, direct runner authorization, and timing or cache interpretation. Addressed the findings with code changes and focused checks. The independent reviewer reached its usage limit before a final review pass. No human ratings were collected, and the hosted API remained unused. [Methodology and commands](NLP_METHODOLOGY.md)

## Issue 7 Stage B.1

Codex authored synthetic perturbations, implemented the matched sensitivity runner, and ran the offline Laya and dry Jev plans. A fresh read-only reviewer rechecked the Stage B authorization, caching, timing, indexes and weighting, and identified fixes for Flesch missingness, cache budget placement, normalization controls, response validation, and exact matched contrasts. The reviewer confirmed the fixes with mocked requests. The final local check also verified null readability components for language-ineligible documents. The synthetic variants are diagnostic inputs, with no human annotation or proxy tuning.

The user executed the authorized synthetic Jev run. Codex verified the saved artifacts, wrote and ran an offline comparison script, produced and inspected two figures, and updated the research records. The recommendation uses synthetic diagnostics and keeps the development and frozen checks separate. Codex did not call the hosted API during this comparison. [Experiment log](EXPERIMENT_LOG.md)

## Issue 7 Stage B.2

A separate authoring agent started without inherited conversation and reported that it did not read earlier outputs. It supplied all 24 synthetic pairs. Codex froze the plan and acceptance criteria, implemented the runner, and ran the offline Laya evaluation and dry Jev plan. A different read-only reviewer verified completeness, recalculated results and identified edge cases in tolerance and artifact matching. No human ratings, corpus scoring, or hosted calls were performed.

The user ran the final authorized synthetic Jev schedule. Codex verified both saved artifacts, recomputed the frozen metrics and agreement offline, and drafted the gated real-data feasibility plan. This comparison used no additional hosted calls or annotation and made no changes to the frozen thresholds.

## Issue 7 pause handoff

Codex prepared the pause and resume record and copied existing aggregate outputs and figures into shareable project artifacts. No new experiment or hosted request was initiated.
