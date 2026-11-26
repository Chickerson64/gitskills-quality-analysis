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
