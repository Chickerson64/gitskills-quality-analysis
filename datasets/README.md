# Regression datasets

For a blob-level regression, start with [traditional predictors](skills/blob_predictors.csv),
join [Leo's NLP predictors](https://github.com/Chickerson64/gitskills-quality-analysis/blob/main/outputs/phase1/jev-quality-full/jev_quality_metrics.csv)
and [reuse outcomes](skills/reuse_outcomes.csv) one-to-one on `file_sha`.
All three cover the same 13,000 skill blobs. Choose one reuse outcome as the
response and exclude the other reuse fields from the predictor matrix.

## Skill predictors and reuse outcomes

| Dataset | Rows | Features and join keys |
| --- | ---: | --- |
| [Traditional predictors](skills/blob_predictors.csv) | 13,000 | One row per `file_sha`. Whole-file bytes, physical lines, nonblank lines, and front matter validity. |
| [Reuse outcomes](skills/reuse_outcomes.csv) | 13,000 | One row per `file_sha`. Observed occurrence count, distinct repository count, additional occurrences after the first, and an exact-duplicate-group flag. These are snapshot reuse outcomes. |
| [Occurrence history](skills/occurrence_history.csv) | 29,786 | Keyed by `(repo_full_name, path)`, with `file_sha` for blob joins. Includes location class, representative flag, history status, approximate path age, collected path touches, and touches where both history endpoints are at or before discovery. Blank history is missing. Path touches measure recorded commits at the path. |
| [History coverage](skills/history_coverage.csv) | 15 | Diagnostic counts and stratum totals by `(location_class, representative, status)`. |

## NLP predictors

[Leo's Jev quality metrics CSV](https://github.com/Chickerson64/gitskills-quality-analysis/blob/main/outputs/phase1/jev-quality-full/jev_quality_metrics.csv)
stays at its original path on `main`. It has one row per `file_sha` and six
model-assessed rubric scores:

| Feature prefix | What the rubric assesses |
| --- | --- |
| `failure_recovery` | Guidance for diagnosing, recovering from, or escalating relevant failures. |
| `safety_boundaries` | How clearly the skill states safeguards for sensitive data, permissions, and risky side effects. |
| `state_repeatability` | How clearly the skill explains persistent state, rerun behavior, and cleanup. |
| `navigability` | How easily readers can find information using the document's structure and grouping. |
| `cohesion` | Whether the content supports one coherent purpose. |
| `modularity_composability` | Whether components have clear boundaries and dependencies that support independent use where useful. |

Use the `*_score_0_1` columns as candidate predictors. The `*_position_0_4`
columns give the same scores on the original scale. Confidence and rubric-level
probabilities are model diagnostics. Inferred language, rubric and model IDs,
request IDs, token counts, and cost document the scoring run. The scores assess
what the skill communicates. Actual runtime behavior was outside the rubric.

## Repository and source comparison

| Dataset | Rows | Features and join keys |
| --- | ---: | --- |
| [Repositories](comparison/repositories.csv) | 3,743 | Keyed by `repo`. Language, license, age, stars, forks, skill and eligible source inventory counts, sampled source lines, and acquisition status. Use `(repo, revision)` for snapshot joins. Contributors and full-repository source lines are unavailable. |
| [Measured skills](comparison/skills.csv) | 3,288 | Keyed by `(repo, revision, path)`. Blob, size, age, path touches, exact blob matches in the tree, front matter, and location. Bridge to occurrence history on `repo = repo_full_name`, `path`, and `blob = file_sha`. |
| [Sampled source files](comparison/source_files.csv) | 13,159 | Keyed by `(repo, revision, path)`. Blob, size, age, path touches, exact blob matches in the tree, and measurement status. Filter to observed files and aggregate by `(repo, revision)` before joining to measured skills. |
| [Paired comparisons](comparison/paired.csv) | 17,234 | Keyed by `(repo, metric)`. Skill value, repository median source value, source count, and their difference. |
| [Comparison effects](comparison/effects.csv) | 102 | Keyed by `(group, metric)`. Attempt and pair counts, group medians, mean paired differences, bootstrap intervals, and share of pairs with a larger skill value. |

Use comparison features in a separate sensitivity model. A skill blob can
appear in multiple repositories, and source metrics cover sampled files.
Preserve missing values and check observation timing before using repository
snapshot fields such as stars and forks.

See [sample provenance](../docs/DATA_PROVENANCE.md) and the
[source comparison protocol](../docs/SOURCE_CODE_COHORT.md) for licensing,
coverage, and metric definitions.
