# GitSkills — research results handoff

Internal team notes • November 29, 2026 • Evidence and interpretation for the team-written report, not submission-ready report prose.

Numbers below were checked against tracked experiment artifacts under `docs/artifacts/` and `datasets/comparison/` on 2026-11-29. Where the draft handoff disagreed with those artifacts, the artifact values are used.

## Bottom line

- No strong predictors of exact skill copy count or repository star count were identified among the tested features and models.
- Stars and forks alone provided almost no predictive value for copy count.
- Binary classification of singleton versus repeated skill content showed modest signal, particularly from combined traditional and NLP features.
- These results concern observed reuse and repository popularity, not independently validated skill quality.

## 1. Data and experiments

Original GitSkills sample: 13,000 distinct skill hashes, 29,786 repository-path occurrences, 11,841 repositories. Copy count measures exact Git blob occurrences within the sample, not verified acts of copying or actual adoption.

| Experiment | Sample | Models / design |
|---|---:|---|
| Leo's original reuse regression | 13,000 skills | Median baseline and random forest; random hash holdout |
| Expanded copy-count regression | 12,957 skills | Eight feature groups; dummy, linear, Ridge, random forest, gradient boosting; raw and log1p targets |
| Binary reuse classification | 12,957 skills | Same feature groups and split; dummy, logistic regression, random forest, gradient boosting |
| Repository stars regression | 11,746 repos | Repository-level mean skill features; four feature groups; five regression models; raw and log1p targets |

Traditional features include size and line counts, structure/front matter; NLP features include model-assessed readability, actionability, clarity, recovery, safety boundaries, repeatability, navigability, cohesion and modularity. Repository features include stars, forks, age and language where applicable. Stars and forks were excluded as predictors of stars.

## 2. Copy-count regression

Leo's original results (PR #15, merged):

| Target | Model | MAE | RMSE | R² |
|---|---|---:|---:|---:|
| Copy count | Median baseline | 1.1873 | 6.2198 | -0.0378 |
| Copy count | Random forest | 2.0106 | 6.1517 | -0.0152 |
| Distinct repository count | Median baseline | 0.7473 | 4.0128 | -0.0359 |
| Distinct repository count | Random forest | 1.2853 | 3.9575 | -0.0076 |

Expanded experiment: 80 model/feature/target-transform evaluations. 9,589 of 12,957 skills (74%) occur once; median 1, mean 2.29, maximum 188, 90th percentile 4. Same sample and earliest-repository grouped split across groups.

| Feature group | Best non-dummy raw MAE model | MAE | RMSE | R² |
|---|---|---:|---:|---:|
| Traditional | Ridge | 2.0703 | 7.2112 | 0.0044 |
| NLP | Ridge | 2.1312 | 7.2216 | 0.0015 |
| Traditional + NLP | Gradient boosting | 2.0560 | 7.2783 | -0.0142 |
| Stars | Linear | 2.0991 | 7.2277 | -0.0002 |
| Forks | Linear | 2.1004 | 7.2281 | -0.0003 |
| Stars + forks | Linear | 2.0989 | 7.2276 | -0.0002 |
| Repository metadata | Ridge | 1.9832 | 7.2182 | 0.0024 |
| All features | Gradient boosting | 2.0119 | 7.2695 | -0.0118 |

- Median baseline MAE: **1.3390**, better than all tested models on MAE.
- Best raw R²: **0.0137**, all-feature Ridge (MAE 2.0208; RMSE 7.1775).
- Best reported log-target MAE: **1.541**, all-feature gradient boosting; log-target R² remained nonpositive.
- Selected Pearson correlations with copy count: readability 0.051, nonblank lines 0.049, physical lines 0.048, valid front matter 0.044, repository age -0.025, stars 0.013, forks 0.011.
- Selected Spearman correlations: valid front matter -0.122, readability 0.103, forks -0.100, actionability -0.076, nonblank lines 0.069.
- Interpretation: weak correlations and weak held-out prediction. The hypothesis that popularity alone predicts reuse better than skill characteristics was not supported by this run.

## 3. Binary reuse classification

Target: singleton (copy count = 1) versus repeated content (copy count > 1). Held-out majority baseline accuracy 0.778, balanced accuracy 0.500, F1 0. Positive prevalence on the held-out set is approximately 0.222 (overall sample positive rate 0.260), useful as the no-skill average-precision reference.

| Features | Reported best model | Balanced accuracy | F1 | ROC-AUC | PR-AUC |
|---|---|---:|---:|---:|---:|
| Traditional | Gradient boosting | 0.582 | 0.375 | 0.619 | 0.327 |
| NLP | Gradient boosting | 0.575 | 0.375 | 0.598 | 0.282 |
| Traditional + NLP | Gradient boosting | 0.593 | 0.388 | 0.638 | 0.334 |
| Stars/forks groups | Logistic regression | ~0.56 | ~0.26 | 0.59–0.62 | 0.33–0.34 |
| Repository metadata | Random forest | 0.563 | 0.275 | 0.575 | 0.307 |
| All features | Gradient boosting | 0.587 | 0.349 | 0.628 | 0.372 |

- Combined traditional and NLP features had the best reported ROC-AUC; all features had the best reported PR-AUC.
- Some signal for repeated content, but modest absolute discrimination; not evidence of reliable prediction or validated quality assessment.
- No multiclass experiment pursued.

## 4. Repository stars regression

- 11,746 repositories; 54% zero stars, median 0, mean approximately 235, maximum approximately 197,000.
- Skill-level numeric features averaged over distinct hashes in each repository; language summarized by mode.
- Median dummy MAE **171.6**; non-dummy raw models approximately 390–425 MAE.
- Log-target models approximately 171.8–172.0 MAE on original scale; reported R² approximately -0.005.
- Strongest reported correlation: repository age (Pearson 0.112; Spearman 0.267).
- No model showed a meaningful improvement over the median baseline on MAE. Skill metrics are weak predictors of whole-repository popularity in this setup.

## 5. Source-code comparison (separate research question)

Previously verified local acquisition: 3,743 attempted repositories, 2,873 successfully paired repositories, 13,154 measured source files. Compare skills against the median sampled source file in the same repository/revision. These descriptive results are separate from the predictive experiments.

Verified against `datasets/comparison/effects.csv` and `datasets/comparison/paired.csv` (overall complete pairs). Median values are medians of per-repository skill-minus-source differences, not the earlier 100-repository checkpoint medians.

| Metric | Median paired difference (skill minus source) | Mean paired difference |
|---|---:|---:|
| Bytes | +1,070 | +1,836 |
| Physical lines | +5 | +11.66 |
| Nonblank lines | -8 | -8.67 |
| Approximate path age (days) | 0 | -38.11 |
| Collected path touches | 0 | +0.23 |
| Within-tree exact blob matches | 0 | +0.05 |

History metrics use 2,871 pairs; other metrics use 2,873. Sampled source files are not whole-repository measurements. These results are from the prior local acquisition review, not newly reproduced for this predictive-modeling handoff.

Correction note: a draft handoff used checkpoint medians of +1,068 bytes, +11 physical lines, and −3 nonblank lines from the first 100-repository summary. The full 2,873-pair frame above replaces those medians.

## 6. Interpretation and limitations — discussion notes

Possible explanations to discuss, not established causal findings:

- Skill subject matter, breadth of applicability and demand for the problem being solved may influence reuse more than file structure or writing quality. Not directly measured.
- Quality and usefulness of the underlying software, developer reputation and project visibility may influence repository stars. Not directly measured.
- Stars measure interest in an entire repository rather than the quality of its individual skills.
- Exact hash counts miss modified copies, private/local adoption and skills not included in the sample. Earliest observed repository is not proven to be the original author/source.
- Highly skewed outcomes make exact count prediction difficult; the median baseline is especially strong on MAE.
- Single evaluation splits; no independent reproduction or uncertainty analysis sufficient to establish generalization. Copy-count split had zero shared earliest repositories but 386 shared repositories across all occurrences. Stars split had zero shared repositories but 1,204 shared skill hashes (36.3% of test hashes).
- NLP rubric scores are model assessments, not validated human quality labels or runtime performance measures. Snapshot associations are not forecasts or causal effects.
- Subject-matter tagging / semantic clustering and independently validated quality labels are future work. No claim that subject classification is impossible; it was not attempted in this experiment and would require additional time and validation.

Suggested conclusion to convey in the team's own words: no strong predictors among the tested feature sets for the two count outcomes; modest binary classification signal; insufficient evidence to treat either reuse count or stars as a direct measure of skill quality. Avoid claiming that no predictors exist or that all correlations are statistically insignificant.

## 7. Evidence and repository status

- Leo's merged work: https://github.com/Chickerson64/gitskills-quality-analysis/pull/15
- Expanded modeling: https://github.com/Chickerson64/gitskills-quality-analysis/pull/16
- `docs/artifacts/popularity-regression/` — results, correlations, coefficients, importance, figures, overlap checks.
- `docs/artifacts/popularity-classification/` — results, importance, figures, overlap checks.
- `docs/artifacts/stars-regression/` — results, correlations, importance, figures, overlap checks.
- `docs/EXPERIMENT_LOG.md` and `docs/AI_USAGE.md` — experiment provenance and AI usage.

Status: predictive experiment numbers above match the tracked artifacts for copy-count regression, binary classification, and stars regression. Source-comparison paired medians were corrected to the full acquisition frame. No new experiments were run for this handoff verification. Team should confirm final CI and review before merge and before using these notes in the academic report.
