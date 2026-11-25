# Decisions

| Date | Status | Decision and rationale |
| --- | --- | --- |
| 2026-11-24 | Confirmed project scope | Focus on GitSkills RQs 4.1 and 4.2. Phase 0 covers repository setup. The team authors the academic report. |
| 2026-11-24 | Adopted for foundation | Use Python 3.13, uv, pytest, and Ruff. A single interpreter minor and locked development dependencies make setup repeatable. A source tree and import test keep the starting point small. |
| 2026-11-24 | Adopted for foundation | Use topic branches, scoped PRs, independent review, and local checks. Store local datasets under `data/` and generated results under `outputs/`. |
| 2026-11-24 | Pending team decision | Select the analysis units, source-code comparison cohort, measurable proxies, and pilot methods after the feasibility checks in [PLAN.md](../PLAN.md). |

Add the approval reference, alternatives considered, and downstream implications when recording major research decisions.

## Phase 1 evidence and review gates

| Status | Item |
| --- | --- |
| Implemented for exploratory reproducibility | Pin the official sample ZIP and DB, verify both SHA-256 digests, and profile them under [DATA_PROVENANCE.md](DATA_PROVENANCE.md). The exploratory distributions use distinct blobs, file occurrences, or repositories as explicitly labeled. |
| Feasibility finding | Current-path history summaries support retrospective coverage and commit counts. A subsequent-edit outcome needs a verified baseline blob and revision plus an observable follow-up window. [Metric feasibility](METRIC_FEASIBILITY.md) |
| Pending team approval | Choose scope and exclusions for skill definitions, cohort and license policy, file and repository weighting, language and prose rules, and shared definitions of size, age, churn, and clone coverage. [Source-code cohort](SOURCE_CODE_COHORT.md) |
| Pending team approval | Choose copy outcome denominator, exposure treatment, baseline and follow-up protocol, inference groups, and handling of unavailable histories. Approve any expansion in dataset scale separately. [Metric feasibility](METRIC_FEASIBILITY.md) |

## Issue 7 · Stage A

Pending team approval as of 2026-11-25. Pilot English prose with Flesch and separate clarity and specificity cues, validated against independent human ratings. Confirm rubric, eligibility, thresholds, and whether the proposal meant the Laya checkpoint. Any Laya comparison is optional and local. [NLP methodology](NLP_METHODOLOGY.md)

## Issue 7 · Stage B

- **Requested for the bounded pilot.** Evaluate transparent baselines plus Jev and Laya using agreement, repeat consistency, perturbation sensitivity, coverage, runtime and cost. Supersedes Stage A's proposed human annotation. Report candidate indicators without claims of human validity.
- **Pending approval.** Hosted data handling and spending, any change to the frozen pilot, and broader evaluation. [Stage B methodology](NLP_METHODOLOGY.md)

## Issue 7 · Stage B.1

- **Observed.** Laya's choices changed with rubric wording, option order and Markdown normalization. Distributions from the original and concrete rubrics varied, with limited directional consistency in the frozen synthetic checks.
- **Proposed.** Run the matched synthetic-only Jev protocol with a maximum planning budget of USD 0.10 after explicit approval. Freeze rubrics and obtain independently authored held-out cases before any broader evaluation. Any hosted evaluation of mined text requires separate rights and data-handling approval. [Protocol](NLP_METHODOLOGY.md#stage-b1--rubric-sensitivity)

- **Executed with user authorization.** The matched Jev run covered 180 synthetic requests. No mined text was needed to perform the comparison.
- **Recommended, pending team decision.** Hold real-data scoring. Use a frozen rubric and independently authored synthetic checks to test Jev's directional signal and its stability under irrelevant changes. Require separate clearance for any licensed real-text subset. [Matched comparison](NLP_METHODOLOGY.md#matched-jev-and-laya-comparison)

## Issue 7 · Stage B.2

- **Frozen for this evaluation.** Concrete single-question rubric, fixed A/B/C order, normalized probability-weighted rank, and separate directional and neutral-change gates. The gate applies independently to each construct and output representation.
- **Observed.** Current Laya configuration passed no real-data advancement gate. Keep its outputs exploratory. Retain traditional readability and transparent cue counts as descriptive baselines.
- **Pending.** Approve the new synthetic Jev schedule if desired. Only consider a separately authorized real-data feasibility pilot for those Jev probability-rank constructs that pass the frozen screen. Preserve discrete choices as diagnostics unless they satisfy their own gate. Synthetic success establishes neither real-world validity nor calibration. [Frozen screen](NLP_METHODOLOGY.md#stage-b2--frozen-synthetic-evaluation)

- **Observed after the authorized final Jev run.** Jev discrete specificity was the sole construct and representation to pass the frozen gate. Weighted specificity failed neutral stability. The synthetic rubric evaluation is closed.
- **Pending team approval.** Advance Jev discrete specificity to a bounded feasibility pilot only after clearing its exact source-licensed payload manifest, account settings, and spend. Keep weighted ranks exploratory and local transparent baselines descriptive. [Feasibility plan](NLP_METHODOLOGY.md#proposed-real-data-feasibility-plan)

## Issue 7 pause

Paused at the completed Stage B.2 synthetic comparison. Jev discrete specificity is a proposed real-data feasibility candidate. Team approval of the exact cleared input manifest, data handling and budget remains outstanding. The issue is open. [Resume record](NLP_METHODOLOGY.md#issue-7-pause-and-resume)
