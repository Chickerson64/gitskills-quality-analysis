# Experiment log

No research experiments were run in Phase 0. Development checks are recorded in [PROJECT_LOG.md](PROJECT_LOG.md).

For each future run, record:

- Run date, identifier, operator, purpose, and research question.
- Code revision, environment, input revisions and checksums, and cohort.
- Reproduction command, parameters, random seed if used, and output paths.
- Observed outcome, missingness or exclusions, deviations, and limitations.
- Links to applicable decisions and review or replication evidence.

## 2026-11-24 · P1-01 · Sample acquisition and profile

Codex ran the Phase 1 exploratory audit for RQs 4.1 and 4.2 from the uncommitted `codex/phase-1-dataset-exploration` working tree, based on foundation commit `c404bda`. The pinned release and both SHA-256 values are in [DATA_PROVENANCE.md](DATA_PROVENANCE.md). The environment used Python 3.13.18, the project uv lockfile, Matplotlib 3.11.2, and langdetect 1.0.9 with seed 0.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.sample --data-dir data/reacquisition-check
cmp data/agent_skills_sample.zip data/reacquisition-check/agent_skills_sample.zip
cmp data/agent_skills_sample.db data/reacquisition-check/agent_skills_sample.db
PYTHONPATH=src uv run --locked python -m gitskills_quality.sample --validate-only
PYTHONPATH=src uv run --locked python -m gitskills_quality.explore --output-dir outputs/phase1
PYTHONPATH=src uv run --locked python -m gitskills_quality.explore --output-dir outputs/phase1-recheck
diff -qr outputs/phase1 outputs/phase1-recheck
```

The initial raw download used curl against the same pinned URL. A clean-directory rerun of the acquisition command downloaded the archive and both `cmp` checks passed. SHA-256 and SQLite integrity validation passed. Network access for retrieval needed sandbox escalation. The managed shell used writable temporary locations for `UV_CACHE_DIR` and `MPLCONFIGDIR`.

The profile reproduced 29,786 occurrences, 13,000 content groups, 11,841 repositories, zero logical join orphans, and 3,010 usable histories. It verified all 13,016 stored texts by Git blob hash and found 150 last-commit timestamps later than occurrence discovery. Two runs produced 20 byte-identical files, including JSON, CSV, PNG, and SVG. The review agent reproduced the profile in an isolated temporary location. The [exploratory record](EXPLORATION.md) defines units, exclusions, and figures.

## 2026-11-25 · P1-03 · Jev endpoint authentication attempt

The user ran the initial Jev `--send` command while the script targeted OpenRouter, but their credential was from Defapi. The OpenRouter request returned HTTP 401 and produced no scored result. The request body contained the first selected skill; the 401 response does not establish whether OpenRouter received or retained it. A separate key check sent to OpenRouter also returned 401. This was an invalid provider-mismatch attempt, not a Jev measurement. The code was subsequently switched to Defapi; the next user-reported attempt is logged in P1-04. The credential and skill text are not recorded here.

## 2026-11-25 · P1-04 · Defapi response persistence failure

The user ran `--send` after the Defapi endpoint correction. The API returned a score response, but `csv.DictWriter` rejected `rubric_sha256` and `language_estimator` because those fields were absent from the CSV header. No score row was persisted; the first selected skill will need to be submitted again when resuming, which may incur another API charge. The fix adds both fields to the schema and upgrades a header-only CSV from the previous schema. No credential, task response, or skill text is recorded here.

## 2026-11-24 · P1-02 · Feasibility checks

Read-only `sqlite3` queries in the [metric feasibility record](METRIC_FEASIBILITY.md) reproduced chronology and coverage. The [cohort screen](SOURCE_CODE_COHORT.md) reproduced 966 Python, 775 TypeScript, and 367 JavaScript candidate repositories. The corrected sibling query found 3,876 nonempty-text files matching the three extensions across 805 repositories. These are available candidate counts under the documented filters. Historical revision recovery and longitudinal edit coverage remain unmeasured. No comparator files were downloaded for this screen.

## Issue 4 traditional metrics

Validated both pinned sample digests and SQLite integrity, then regenerated the
Phase 1 audit under `outputs/issue4-audit`. The 64-blob pilot preceded the full
13,000-blob run. See [commands and results](TRADITIONAL_METRICS.md#reproduce).
Two full runs produced identical CSV, JSON, PNG and SVG files.

## Issue 3 same-tree pilot

The GitHub connector fetched Issue #3, direct REST returned HTTP 200, the
authenticated CLI reported 4,979 core requests remaining, and Git remote HEAD
resolved. Shell probes and acquisition used network-enabled execution. The
[cohort record](SOURCE_CODE_COHORT.md#issue-3-acquisition-pilot) gives the run
command, response counts, coverage, and reported results.

## Issue 3 offline eligibility audit

The [audit record](COHORT_ELIGIBILITY_AUDIT.md) gives the reproduction command, counts, and waterfall. The current frame reconciled to an independent SQL query. No network requests were used.

## Issue 3 nine-language pilot

The [expanded protocol and results](SOURCE_CODE_COHORT.md#nine-language-expansion-pilot) record the exact command, 18 attempts, 17 verified trees, 15 pairs, and 213 requests. The previous pilot cache and outputs were preserved.

## Issue 3 full nine-language acquisition

Froze 3,743 repositories in 38 persistent batches. The manifest SHA-256 is
`771d02b03760aed27e73a47c33131e1d9fd9a021cc65638c804f2b4d3af748ba`.
Started live acquisition using the [full runner and resume command](SOURCE_CODE_COHORT.md#full-nine-language-acquisition).
Local checkpoint files record terminal outcomes, with separate deferred records
and per-session API counts. Synthetic resume tests confirmed idempotence.

The first 100 repository outcomes yielded 87 verified skill trees, 77
paired repositories, and 354 measured source files. At that checkpoint the
session recorded 819 live requests, 260 compatible cache hits, and 45,733,428
successful response bytes. The [100-repository summary](artifacts/issue3-full-0100/summary.json)
preserves the aggregate result. Acquisition continued beyond the checkpoint.

## Issue 3 unattended migration preparation

Added unattended resumption and a local status command. Mocked verification
covered a persisted quota cooldown, lock retention while waiting, automatic
continuation after a request budget, authentication stop and the operator
stop marker. The [migration runbook](ISSUE3_MAC_MIGRATION.md) records the
transfer and restart sequence. The live Codex run remained active during
preparation.

## Remote Mac cutover preparation

The source runner had recorded 303 terminal outcomes and was stalled while
checking skill-folder ancestry in a large cached tree. The worker stack
showed repeated path membership comparisons. Changed the exclusion check to
look up each candidate's ancestors in the existing set. Restarted with the
same frozen manifest and checkpoints. The unattended runner advanced past
the stalled checkpoint.

The existing Courtside Drive folder was located via the authenticated
connector. Cutover is pending a destination-controlled public encryption
recipient. Keep acquisition on the source until the encrypted transfer can
be completed. No archive or key material belongs in Git.

## 2026-11-25 · Regression with six additional Jev metrics

Ran the regression with the original three Jev scores and the six new Jev
quality scores. The inputs were the pinned-sample skill metrics (13,000 hashes,
SHA-256 `4f21e5d53514bb98bef51acd0495bc6e9c10e500c2af9ace79b2b886b7f38568`),
the original Jev scores (13,000 hashes, SHA-256
`75a11ebd80119eae434d405367618cb63d3c9da27046b031bcc6dc14a0411b6b`), and the
quality scores (13,000 hashes, SHA-256
`5de4cf998a5c67c84335f2b9b62e7c695f5b1fc459254dd091113f5305596d7d`). Both
Jev CSVs matched every hash in the skill metrics input. The Python 3.13.18
environment used scikit-learn 1.9.1; the working tree was based on `6d3f292`
with uncommitted changes.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.model \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --output-dir outputs/model/pilot-2026-11-25-with-quality
```

The seed-17 random distinct-hash split was unchanged from the prior model run:
10,400 training and 2,600 test hashes. Features were the five size/line/body
measures, three original Jev scores, six new Jev scores, and inferred language.
The random forest used 200 trees, minimum leaf size 2, seed 17, and serial
execution (`n_jobs=1`) to make predictions byte-reproducible.
For `copy_count`, median baseline MAE/RMSE/R² were 1.1873/6.2198/-0.0378;
random forest results were 2.0106/6.1517/-0.0152. For `repository_count`,
baseline metrics were 0.7473/4.0128/-0.0359 and random forest results were
1.2853/3.9575/-0.0076. The forest had higher MAE than the median baseline on
both outcomes, but slightly lower RMSE. Compared with the prior forest using
only the three original Jev scores, adding the six scores modestly lowered
both forest MAE and RMSE; this single split does not establish that the six
scores generalize or provide validated quality signals.

Outputs are in ignored
`outputs/model/pilot-2026-11-25-with-quality/model_metrics.json` and
`test_predictions.csv`. This remains a contemporaneous exploratory association:
copy and repository counts are reuse proxies, not direct quality labels, and
the random hash split can leave related skills or repositories in both sets.
No new Jev API requests were made for this model run.
A second run with the same inputs produced byte-identical metrics JSON and
prediction CSV.

## 2026-11-29 · PR #15 integration check

Verified the regression head `b1cdf33` integrated with main `3f255c4`.
Ran the README model command with `uv run --locked --no-sync` after
`uv sync --locked`, using a fresh temporary output directory. The three
original skill and Jev inputs matched the checksums recorded above. The
centralized `datasets/skills/blob_predictors.csv` input had SHA-256
`38d1025848903d859c1260f797f47c6eb6f756e904c7088d23c1afa3e3f9e62c`.
All 13,000 hashes joined one-to-one across the model inputs and centralized
reuse outcomes. Shared size and line measures and both modeled reuse counts
agreed. The CLI produced 2,600 held-out predictions per target and included
front-matter validity. Outputs stayed in the temporary directory and no new
Jev API requests were made. The full locked pytest suite passed all 32 tests.

## 2026-11-29 · Popularity vs skill-feature copy-count regression

Exploratory comparison of eight feature groups (A–H) predicting `copy_count`,
asking whether repository popularity explains reuse better than traditional or
NLP skill characteristics. Leo's `model.py` path and prior model outputs were
left unchanged. Implementation lives in
`src/gitskills_quality/popularity_regression.py` on branch
`cursor/popularity-regression-8d94`.

Inputs (no new scraping or API calls): pinned SQLite
`data/agent_skills_sample.db` (SHA-256
`683888c923a51952fb66f83f21351ed5bf1127ddddf380e517592ae27c367658`),
`outputs/phase1/skill_metrics.csv`
(`4f21e5d53514bb98bef51acd0495bc6e9c10e500c2af9ace79b2b886b7f38568`),
`datasets/skills/blob_predictors.csv`
(`38d1025848903d859c1260f797f47c6eb6f756e904c7088d23c1afa3e3f9e62c`),
`outputs/phase1/jev-defapi-full/jev_metrics.csv`
(`75a11ebd80119eae434d405367618cb63d3c9da27046b031bcc6dc14a0411b6b`),
and `outputs/phase1/jev-quality-full/jev_quality_metrics.csv`
(`5de4cf998a5c67c84335f2b9b62e7c695f5b1fc459254dd091113f5305596d7d`).

Repository predictors use the earliest observed occurrence per `file_sha`
(`discovered_at`, then `repo_full_name`, then `path`). Forty-three hashes with
incomplete repository metadata were excluded, leaving 12,957 skills and 7,743
distinct earliest repositories. `is_fork` was constant zero in that frame and
was omitted as a predictor. The evaluation sample is shared across groups A–H.
Split: `GroupShuffleSplit` on `earliest_repo`, seed 17, test fraction 0.2
(10,709 / 2,248 hashes; 6,194 / 1,549 earliest repos; zero shared earliest
repos). Targets: raw and `log1p` copy counts; MAE, RMSE, and R² always on the
original count scale. Models: DummyRegressor (median), LinearRegression, Ridge,
RandomForest, GradientBoosting.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.popularity_regression \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --database data/agent_skills_sample.db \
  --output-dir outputs/popularity-regression
```

Compact tracked artifacts are under
[`docs/artifacts/popularity-regression/`](artifacts/popularity-regression/)
(`results.csv`, `correlations.csv`, `standardized_coefficients.csv`,
`permutation_importance.csv`, `overlap_stats.json`, `report.json`, and
`figures/`). The multi-megabyte `analysis_frame.csv` stays under ignored
`outputs/popularity-regression/` only, matching the Issue 4 artifact convention.

Observed held-out pattern (objective summary, not a causal claim): median
DummyRegressor had the lowest MAE on every group (1.3390) because copy counts
are highly skewed (74.0% equal to 1; median 1; mean 2.29; max 188). Among
non-dummy models on the raw target, group G (repository metadata) had the best
MAE (Ridge 1.9832); stars/forks-only groups D–F were near zero R²; group H
Ridge had the highest R² (0.0137). Pearson correlations of stars and forks with
copy count were weak (0.013 and 0.011). Log1p training lowered MAE for tree
models but did not produce positive R².

All-occurrence repository overlap (post-hoc on the same split, no model
rerun): earliest-repo groups do not overlap, but 386 repositories still appear
in both partitions when all skill occurrences are considered (4.0% of 9,673
train repos; 15.4% of 2,509 test repos). 516/2,248 test skills and 2,809/10,709
train skills touch a shared repository. Partition dependence is therefore not
fully eliminated. Details are in `overlap_stats.json` and `report.json`
limitations. Full pytest: 34 passed; Ruff check passed.

## 2026-11-29 · Binary reuse classification companion

Companion binary task on the same analysis frame and grouped holdout as the
popularity regression: label 0 = `copy_count = 1`, label 1 = `copy_count > 1`.
Feature groups A–H and earliest-repository `GroupShuffleSplit` (seed 17) are
unchanged for comparability. Models: DummyClassifier (most_frequent),
LogisticRegression (`class_weight=balanced`), RandomForest
(`class_weight=balanced`), GradientBoosting (inverse-frequency sample weights).
No hyperparameter search and no new data collection. Prior regression artifacts
were left byte-identical.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.popularity_classification \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --database data/agent_skills_sample.db \
  --output-dir outputs/popularity-classification
```

Class balance: 3,368 positives / 9,589 negatives (26.0% positive) among 12,957
eligible hashes; test set 498/2,248 positives. Dummy most-frequent accuracy is
0.778 with balanced accuracy 0.500 and F1 0.000. Best non-dummy balanced
accuracy: group C GradientBoosting 0.593 (ROC-AUC 0.638, PR-AUC 0.334). Best
PR-AUC: group H GradientBoosting 0.372. Popularity-only groups D–F remain weak
on balanced accuracy (~0.56) despite high raw accuracy from majority-class
bias. All-occurrence repository overlap matches the regression split (386
shared repos). Tracked artifacts:
[`docs/artifacts/popularity-classification/`](artifacts/popularity-classification/).

## 2026-11-29 · Repository star-count regression

Separate exploratory experiment predicting GitHub `stars` at repository level
from aggregated skill features and non-popularity repository metadata. One row
per repository; skill numerics are means over distinct `file_sha` values in the
repository; `inferred_language` uses a deterministic mode. Predictors exclude
stars, forks, and other direct popularity indicators. Models: DummyRegressor,
LinearRegression, Ridge, RandomForest, GradientBoosting; targets raw and
`log1p`; metrics on the original star scale. Holdout: random repository split
(seed 17, 20% test) with zero shared repositories. Prior copy-count regression
and classification artifacts were left unchanged.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.stars_regression \
  --skills-csv outputs/phase1/skill_metrics.csv \
  --traditional-csv datasets/skills/blob_predictors.csv \
  --jev-csv outputs/phase1/jev-defapi-full/jev_metrics.csv \
  --jev-quality-csv outputs/phase1/jev-quality-full/jev_quality_metrics.csv \
  --database data/agent_skills_sample.db \
  --output-dir outputs/stars-regression
```

Eligible repositories: 11,746 (58 negative age and 37 incomplete metadata
excluded). Stars are highly skewed (54.2% zero; median 0; mean 235; max
196,579). Dummy median MAE = 171.6 on every raw group and beats all non-dummy
raw models. Log1p training brings non-dummy MAE near the dummy (~171.8–172.0)
with R² still ≈ 0. Shared skill hashes across partitions: 1,204 (11.1% of train
hashes; 36.3% of test hashes). Strongest correlation with stars among included
predictors is `repo_age_days` (Pearson 0.112; Spearman 0.267). Tracked artifacts:
[`docs/artifacts/stars-regression/`](artifacts/stars-regression/).
