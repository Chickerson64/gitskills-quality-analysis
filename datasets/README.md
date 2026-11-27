# Regression datasets

These are derived CSV snapshots from the pinned GitSkills sample and the
completed source comparison. Analysis code continues to use its existing
output paths. Use the tables below as the shared copies for regression.

## Skill predictors and outcomes (Issue #4)

| File | Rows | grain and keys |
| --- | ---: | --- |
| [blob_predictors.csv](skills/blob_predictors.csv) | 13,000 | One skill blob per `file_sha`. Bytes, physical lines, nonblank lines and front matter validity. |
| [reuse_outcomes.csv](skills/reuse_outcomes.csv) | 13,000 | One response row per `file_sha`. Join one-to-one to predictors. Select one reuse outcome and keep the other reuse fields out of predictors. |
| [occurrence_history.csv](skills/occurrence_history.csv) | 29,786 | One repository path per `(repo_full_name, path)`, with `file_sha` for blob joins. Age and touches are nullable. Path touches do not measure line churn or subsequent edits. |
| [history_coverage.csv](skills/history_coverage.csv) | 15 | Aggregate coverage by `(location_class, representative, status)`, not a regression input. |

## Repository and source comparison (Issue #3)

| File | Rows | grain and keys |
| --- | ---: | --- |
| [repositories.csv](comparison/repositories.csv) | 3,743 | One attempted repository per `repo`. Includes acquisition status and the pinned `revision` where available. |
| [skills.csv](comparison/skills.csv) | 3,288 | One measured skill per `(repo, revision, path)`. Bridge to Issue #4 history with `repo = repo_full_name`, `path`, and `blob = file_sha`. |
| [source_files.csv](comparison/source_files.csv) | 13,159 | One sampled source file per `(repo, revision, path)`, including five failed measurements. Filter to observed files and aggregate by `(repo, revision)` before joining to skills. |
| [paired.csv](comparison/paired.csv) | 17,234 | One difference per `(repo, metric)`. Contains 2,873 paired repositories, with 2,871 pairs for age and path touches. |
| [effects.csv](comparison/effects.csv) | 102 | Aggregate results by `(group, metric)`, with bootstrap intervals. |

Use the comparison as a sensitivity analysis on a selected subset. The same
skill blob can have multiple repository contexts. Preserve missing values.
Repository stars and forks are snapshot covariates, so confirm timing before
including them in a predictive model. Source line totals cover sampled files.

Issue #3's `reuse_full_sample.csv` repeats the core counts in Issue #4's
`reuse_outcomes.csv`. Its `contents.csv` projects blob and size columns
already present in the file tables. Use those existing columns for blob-level
comparison without another dataset copy.

## NLP (Issue #7)

There is no existing Issue #7 predictor CSV. Local pilot JSON includes 48
sample records keyed by blob SHA (`id = file_sha`), with Flesch scores on 24.
It is a pilot and does not provide a full-cohort predictor table. Synthetic
evaluations are not regression inputs.

The CSVs contain derived measures and repository metadata from the
[pinned GitSkills sample](../docs/DATA_PROVENANCE.md) and the
[Issue #3 comparison](../docs/SOURCE_CODE_COHORT.md). The local inputs were
`outputs/issue4/` and `outputs/issue3-full/3743/`. See the provenance
record for licensing and attribution.
