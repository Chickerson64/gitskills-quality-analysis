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

## 2026-11-24 · P1-02 · Feasibility checks

Read-only `sqlite3` queries in the [metric feasibility record](METRIC_FEASIBILITY.md) reproduced chronology and coverage. The [cohort screen](SOURCE_CODE_COHORT.md) reproduced 966 Python, 775 TypeScript, and 367 JavaScript candidate repositories. The corrected sibling query found 3,876 nonempty-text files matching the three extensions across 805 repositories. These are available candidate counts under the documented filters. Historical revision recovery and longitudinal edit coverage remain unmeasured. No comparator files were downloaded for this screen.

## 2026-11-25 · Issue 7 Stage A input inspection

Read the pinned sample locally using Python 3.13 and a SQLite URI with `mode=ro`. Select representative hashes with `dedup_primary=1` and `body_chars` in half-open bands [0, 3000), [3000, 10000), and [10000, 1000000). Sort hashes by `file_sha` within each band. Use one `random.Random(7)` instance to sample four from each ordered band in ascending order. Inspect representative text behind each selected hash. Count documents with at least one regex cue, using case-insensitive multiline matching.

| Band | Heading | List | Fence | Inline code | Line-start directive | Conditional cue | Selected non-Latin characters |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Short | 3 | 3 | 2 | 3 | 1 | 2 | 1 |
| Medium | 4 | 4 | 3 | 3 | 3 | 4 | 0 |
| Long | 4 | 4 | 4 | 4 | 4 | 4 | 0 |

Heading and fence cues allow up to three leading spaces. List cues include Markdown bullet or numbered markers. Inline code uses paired single backticks on one line. Directive cues use a line start with optional list marker followed by Use, Run, Check, Ensure, Do, Never, Always, Pass, Set, or Return. Conditional cues match if, unless, or otherwise as words. Script ranges cover Cyrillic, kana, common CJK ideographs and Hangul syllables. No text, labels or model scores were exported. See the [methodology proposal](NLP_METHODOLOGY.md).

## Issue 7 Stage B · Bounded baseline and model pilot

Run the baseline and optional Laya commands in [NLP methodology](NLP_METHODOLOGY.md) on the official pinned SQLite sample. The report uses seed 7 and two repeat slots. The runner records sample membership, source line ranges, input checksums, exclusions, model and runtime versions, and summarized results. Local JSON artifacts are under ignored `outputs/issue7/`. No Jev traffic was sent.

The isolated environment used arm64 CPython 3.13.18 on Apple M5, 32 GB RAM, macOS 26.6, with the pinned English checkpoint and Laya 0.3.13. An offline synthetic smoke test observed warm latency around 0.14 s on CPU and 0.067 s on MPS, with peak process RSS about 2.76 GiB. MPS was exposed outside the managed sandbox in the approved offline smoke run. The bounded dataset pilot used CPU. The SDK warns about a temperature clamp for the 11-or-more-choice bucket. This pilot uses three choices.

The baseline covered 48 distinct skill documents. There were 36 with eligible English prose, 10 excluded as too short for the language screen, and 2 classified as non-English. Flesch was available for 24 documents (median 48.74). Twelve eligible English documents had insufficient complete prose for the Flesch floor. Use these denominators when interpreting the coverage of any later model comparisons.

Laya completed 182 calls on 91 scheduled chunks from all 36 eligible skills and 8 calls on four separate synthetic examples. Neither run used cached responses. Seven oversize blocks were omitted across the sample. Both repeats agreed on all three choices for every shared chunk. In repeat one, counts for labels 0/1/2 were 3/37/51 for readability, 0/0/91 for clarity, and 2/36/53 for specificity. The clarity and specificity perturbation pairs both had zero change on their intended label in both repeats. These observations show limited discrimination in this pilot and do not establish accuracy.

CPU startup took 2.08 s, the real-sample calls totaled 73.85 s and their median duration was 0.423 s. The outer macOS `time -l` utility reported 78.69 s elapsed and exited with a sandbox error on `kern.clockrate`. The JSON was written, parsed, and independently checked for schema fields, matched baseline records, and fresh attempts. Jev's byte-based estimate including request overhead was USD 0.02090 for the two-repeat schedule before retries, with USD 0 spent. Cross-model agreement is pending authorized Jev calls.

Verification passed with `uv run --locked ruff check .`, `uv run --locked ruff format --check .`, `uv run --locked pytest` (31 tests, including mocked Jev requests), and `git diff --check`. The baseline and Laya reports matched on document IDs, scheduled chunk hashes, readability and cue measurements.

## Issue 7 Stage B.1 · Rubric sensitivity

Used the Stage B pinned English Laya CPU environment and the synthetic-only runner documented in [NLP methodology](NLP_METHODOLOGY.md#stage-b1--rubric-sensitivity). Preserved the Stage B artifacts. The first follow-up run produced identical raw and normalized input bytes for all 36 states. Its zero normalization contrast was a no-op. The second used shared front matter and fence controls on 24 states and led to the final run in `outputs/issue7/sensitivity-laya-final.json`. It completed 180 requests in 19.26 seconds of measured call time, with no missing probability vectors. The dry Jev plan matched all 180 input digests and question payloads. No live Jev requests were sent.

The counts below are positive, tied, and negative paired changes in the choice for the improved instruction.

| Variant | Development, 12 pairs | Frozen synthetic check, 6 pairs |
| --- | --- | --- |
| Original, single or joint | 3 / 8 / 1 | 1 / 5 / 0 |
| Concrete | 4 / 6 / 2 | 2 / 4 / 0 |
| Concrete, reversed | 1 / 10 / 1 | 0 / 6 / 0 |
| Concrete, normalized | 3 / 6 / 3 | 2 / 3 / 1 |

Across both splits, choice ranks 0/1/2 occurred 2/19/15 times with the original rubric and 6/21/9 times with the concrete rubric. Original to concrete changed 15 of 36 matched choices. Concrete to reversed changed 12 of 36. Normalization changed 13 of 24 choices on byte-changing states. Original single to joint changed zero of 36 choices. Stage B's original clarity ceiling occurred at chunk level, before aggregation. In this follow-up, reversed concrete choices were all highest on the six ambiguity states while the nonreversed concrete clarity choices spanned all three ranks. This supports sensitivity to model presentation and task domain. It does not isolate the source of saturation on real prose.

Rank expectation broke all discrete ties for the original and concrete rubrics, but each moved in the expected direction on only 11 of 18 pairs, with 3 of 6 on each frozen check. Concrete raw confidence ranged from 0.0006 to 0.1201 and answer confidence from 0.3457 to 0.5728 across the two splits. The provider fields are reported as diagnostics. The probes cannot establish calibration, generalization, or a validated construct score.

### Stage B.1 · Authorized Jev result and offline comparison

The user executed the authorized synthetic-only Jev run in their terminal. Codex read its saved artifact and compared it with the final Laya artifact and frozen plan using `PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_comparison`. There were 180 unique, matched cases per model, 180 successful responses per model, no failures, and 180 valid probability vectors per model. All experiment inputs, question payloads and case identities matched the plan. The saved summaries recomputed from individual responses. JSON and PNG/SVG figures are in `outputs/issue7/comparison/`. This offline comparison made no additional paid calls.

Laya recorded 19.26 s of summed call time, with a 94 ms median and 186 ms p95. Jev recorded 24.37 s, with a 130 ms median and 170 ms p95. These are per-call durations from separate runs. Laya's cold load is outside this sum, and Jev timings include the network. Jev reported 75,326 input tokens across all 180 calls. At USD 0.042 per million input tokens, the metered cost estimate is USD 0.003163692, compared with a preflight estimate of USD 0.01246 and the approved ceiling of USD 0.10. The billing ledger was not part of this verification. [TypeSafe pricing](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost)

The split-specific sensitivity and distribution results are in the [matched comparison](NLP_METHODOLOGY.md#matched-jev-and-laya-comparison). Both figures were visually checked. Ruff lint, formatting, all 35 existing tests, and the Git whitespace check passed.

## Issue 7 Stage B.2 · Frozen synthetic screen

The 24-pair suite was authored by a separate subagent without inherited context or access to earlier outputs. The criteria and canonical plan were frozen before the first model run. The dry Jev and local Laya plans match all 48 inputs and questions. Laya returned 48 valid choices and probability vectors with no failures on the pinned Apple Silicon CPU environment. Calls totaled 4.20 s, with a median of 84 ms excluding startup.

| Construct | Probability rank, improved / neutral stable | Choice, improved / neutral stable | Laya choices 0/1/2 |
| --- | --- | --- | --- |
| Readability | 0/5 · 3/3 | 0/5 · 3/3 | 0 / 8 / 8 |
| Clarity | 2/5 · 2/3 | 2/5 · 2/3 | 13 / 1 / 2 |
| Specificity | 2/5 · 2/3 | 2/5 · 2/3 | 0 / 8 / 8 |

No Laya construct passed either gate. Readability had two discrete declines. Specificity had one decline under each measure. The Jev preflight estimate is USD 0.003058104 at the recorded published rate, against a proposed USD 0.10 maximum. This follow-up sent no Jev requests. Matched agreement is unavailable for this suite pending authorization and execution. Earlier comparison artifacts are preserved.

Independent review identified float-boundary handling and artifact matching gaps. The implementation now preserves inclusive tolerance at decimal thresholds and validates the fixed plan digest, result metadata and model identities. Recomputed Laya results matched the archived summaries without rescoring. Ruff lint, formatting, all 38 existing and new tests, and the whitespace check passed. [Commands and criteria](NLP_METHODOLOGY.md#stage-b2--frozen-synthetic-evaluation)

### Stage B.2 · Authorized Jev results and final comparison

The user completed the authorized synthetic experiment. Offline verification ran `PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_final_synthetic --compare outputs/issue7/b2/laya.json outputs/issue7/b2/jev.json --output outputs/issue7/b2/agreement.json`. All 48 unique states per model matched the frozen plan. Zero failures occurred and all 96 probability vectors were valid. Case-level summaries recomputed with the original thresholds.

Jev reported 18,118 input tokens over all 48 calls. The metered estimate at USD 0.042 per million input tokens was USD 0.000760956, below the USD 0.003058104 preflight estimate and the USD 0.10 ceiling. This is usage-derived, without a billing-ledger check. Summed call durations were 6.71 s Jev and 4.20 s Laya, with medians of 132 ms and 84 ms and nearest-rank p95 of 173 ms and 100 ms, respectively. These per-call times come from separate runs and omit local startup. [TypeSafe pricing](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost)

The only passing measure was Jev discrete specificity. Its weighted rank detected all five directional changes while failing neutral stability. Earlier artifacts were preserved. The [final outcome and next-stage plan](NLP_METHODOLOGY.md#final-stage-b2-outcome) record positive and negative results.

### Issue 7 evidence handoff

The existing Stage B.1 aggregate comparison and Stage B.2 model summaries and agreement are preserved in [shareable artifacts](artifacts/issue7/). These files derive from the previously recorded saved outputs. No new model evaluation was performed for this handoff.
