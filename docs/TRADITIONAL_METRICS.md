# Traditional metrics pilot

These definitions describe the pinned sample. Modeling and comparator choices
remain pending team approval.

| Output | Unit and definition |
| --- | --- |
| `blob_predictors.csv` | One row per Git blob SHA. Recompute the Git blob hash from the archived UTF-8 bytes before measuring. Count whole-file bytes, LF-delimited physical lines (CRLF counts as one break, no phantom line after a terminal LF, lone CR is not a break), and lines with text after Unicode whitespace stripping. Includes front matter, prose and code. The upstream front matter validity flag is a structural indicator. |
| `reuse_outcomes.csv` | One row per SHA. Count occurrences and distinct repositories across the entire observed group. Additional occurrences equal group size minus one. Exact duplicate groups have at least two occurrences. No original or direction of reuse is identified. |
| `occurrence_history.csv` | One row per exact repository and path, joinable to the blob by SHA. Age is fractional days from the first collected current-path commit to discovery when both history endpoints and count are valid and the first is no later than discovery. Collected path touches use the positive upstream commit count, including introduction when captured. A separate field keeps that count only if both endpoints are no later than discovery. |
| `history_coverage.csv`, `summary.json` | History status counts by location and representative flag, with stratum denominators, plus aggregate coverage and min, median and max by metric. Exact duplicate occurrence coverage divides occurrences in non-singleton groups by all selected occurrences. |
| PNG and SVG figures | Cumulative distributions for bytes, group size, approximate path age and collected path touches, with eligible counts and symmetric log axes. |

Blank numeric cells mean unknown or excluded by eligibility. Discovery records
search timing and does not establish a baseline revision. The age estimate
describes the current path, with history potentially affected by renames or
collection limits. Collected counts can include events after discovery.
The endpoint screen alone cannot validate a predictor cutoff. Actual line
churn needs per-commit diffs, and subsequent edits need a verified baseline
and an observable follow-up window. Neither is exported. History is selectively
collected and belongs to its occurrence. Do not propagate it across identical blobs.

Keep reuse columns out of the predictor matrix when modeling reuse. Use hashes,
repositories and paths as linkage or grouping keys. Review repository and hash
overlap before defining evaluation splits. Reuse counts reflect the sampled
snapshot rather than demonstrated quality.

## Reproduce

Acquire and validate the pinned database via [data provenance](DATA_PROVENANCE.md).
Run from the repository root:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.traditional --limit-blobs 64 --output-dir outputs/issue4-pilot
PYTHONPATH=src uv run --locked python -m gitskills_quality.traditional --output-dir outputs/issue4
PYTHONPATH=src uv run --locked python -m gitskills_quality.traditional --output-dir outputs/issue4-repeat
diff -qr outputs/issue4 outputs/issue4-repeat
```

The limit takes the first 64 hashes in lexical order and retains every occurrence
of each. This is a calculation check, with 146 occurrences and 19 usable histories.
The full sample yielded:

| Finding | Result |
| --- | ---: |
| Blob size and structure coverage | 13,000 / 13,000 |
| Median size | 5,181.5 bytes, 117 physical lines, 88 nonblank lines |
| Valid front matter | 11,291 / 13,000 |
| Duplicated groups and cross-repository groups | 3,378 and 2,854 |
| Exact duplicate occurrence coverage | 20,164 / 29,786 (67.70%) |
| Collected history | 3,010 / 29,786 overall, 3,010 / 13,000 representatives |
| Approximate age | 2,981 eligible, median 75.17 days |
| Collected path touches | 3,010 eligible, median 1, range 1–70 |
| Touch counts with endpoints by discovery | 2,860 eligible, median 1 |
| Last endpoint after discovery | 150, including 29 with first endpoint also after discovery |

Compact machine-readable results and selected vector figures are preserved in
[`docs/artifacts/issue4/`](artifacts/issue4/). The multi-megabyte row-level
feature tables and raster previews remain reproducible under ignored
`outputs/issue4/` and are omitted from version control.

## Issue 3 coordination

Propose identical raw byte and line rules and exact full-file hash grouping for
eligible code files, with a separately declared search universe and denominator.
Align path history query semantics and observation anchors before comparing age
or touch counts. Compare folder and front matter structure only if a defensible
counterpart exists. Confirm cohort, exclusions, licensing, weighting, temporal
anchors, dependency-aware splits and outcome definitions with the team.

## Issue 5 dependency

Issue 5 depends on predictor definitions, unit of analysis, outcome separation,
missingness and group-aware evaluation choices. The predictor export contains
blob size and structure only. Keep reuse outcomes in their separate table.
Statistical models and predictor/outcome associations await team approval of
the research design, exposure rules and comparison population.
