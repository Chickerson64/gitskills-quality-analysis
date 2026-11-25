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

| Status | Issue 4 item |
| --- | --- |
| Implemented for descriptive pilot | Measure verified whole-file size, front matter structure, snapshot exact reuse and conditional path history. Export reuse separately. See [definitions](TRADITIONAL_METRICS.md). |
| Pending team approval | Adopt comparator eligibility, denominators and anchors with Issue 3. Approve modeling units, splits and history eligibility before inference. |
