# Phase 1 sample exploration

The pinned SQLite sample contains **29,786 file occurrences**, **13,000 exact Git blob groups**, **11,841 repositories**, **10,786 recorded owners**, **47,829 sibling entries**, and **7 mining-run records**. An occurrence is a repository–path pair. The exploratory document-level summaries use the one flagged representative per blob. The repository distribution describes repositories present in this sample and counts only retained occurrences.

| Observed measure | Unit and denominator | Result |
| --- | --- | --- |
| Exact copies | 13,000 blob groups, counting all occurrences per group | 9,622 singletons, 3,378 groups with multiple occurrences, 2,854 across multiple repositories. Median 1, p90 4, p99 20, maximum 188 occurrences. |
| Copy weighting | 29,786 file occurrences | 20,164 occurrences in multi-occurrence groups, including 16,786 occurrences beyond the first in each group. |
| Repository concentration | 11,841 repositories | Median 1, p90 2, p99 18, maximum 2,952 sampled occurrences per repository. |
| Full skill size | 13,000 representative documents | Median 5,181.5 UTF-8 bytes, p90 15,810, maximum 213,562. Median 117 physical lines. |
| Parsed body size | 13,000 populated representative `body_chars` fields | Median 4,493 characters, p90 14,645, maximum 211,535. One stored body length is zero. |
| History | 13,000 representative paths and 16,786 other occurrences | 3,010 representatives (23.2%) have usable summaries. Coverage is 1,755/1,762 canonical, 813/7,416 under a skills directory, 442/3,822 other. No non-representative has a summary. |
| Repository metadata | 11,841 repository rows | Language missing for 728, license missing for 6,331, stars missing for 37. Top recorded primary languages are Python (3,862), TypeScript (2,706), and JavaScript (1,186). |
| Document language estimate | 13,000 representative documents | 10,935 labeled English, 307 simplified Chinese, 177 German, 173 Japanese, and 897 unclassified. This is a heuristic result. |
| Front matter | 13,000 representatives | 11,291 pass the source's front-matter flag and 1,709 do not. The flag describes parsing, with eligibility for a formal skill still to be decided. |

Quantiles use nearest rank for p90 and p99 and the ordinary median. File size counts the complete stored UTF-8 text. Lines are newline-delimited, with a final unterminated line counted. Document language is estimated separately from repository language using locked `langdetect` with seed 0, a minimum of 200 alphabetic characters in the filtered text, the first 2,000 filtered characters, and a top score of at least 0.90. The filter removes delimited front matter, fenced and indented blocks, simple single-backtick spans, and common link targets. Mixed-language content and residual Markdown or code can affect assignments. Scores lack calibration on this corpus and are unsuitable as final readability eligibility without an audit.

## Data quality and time coverage

- The repository and sibling joins have zero orphans. Every group has one flagged representative. All 13,016 stored texts reproduced their Git blob hashes. The provider also stored text on 16 non-representatives, and 13 sibling entries join to non-representatives. One stored text contains an embedded NUL, and 378 occurrence filenames differ from exact-case `SKILL.md`. Plain SQLite text length truncates at NUL. See the [data dictionary](DATA_DICTIONARY.md).
- Discovery runs from July 9 through July 20, 2026 UTC. There are eight distinct discovery timestamps, and 29,780 rows match a mining-run start. The sample contains a batch-level discovery timestamp and no linked baseline commit, continuous collection period, or known per-path follow-up end.
- Of 3,010 usable current-path summaries, 982 have more than one commit. The earliest first commit is April 14, 2025 UTC. A total of 150 last-commit and 29 first-commit dates are later than recorded discovery, and 26 last-commit dates are later than the latest recorded mining-run finish. Those counts cannot establish subsequent edits to the sampled text. See the [metric feasibility matrix](METRIC_FEASIBILITY.md).

## Generated figures and tables

Run the [profile command](DATA_PROVENANCE.md#reproduce-from-the-repository-root) to create the following files under `outputs/phase1/`. Each figure is generated as PNG and SVG.

| Figure stem | Display and machine-readable data |
| --- | --- |
| `copy_count` | Power-of-two occurrence buckets with log-scaled group counts. `copy_count.csv` holds exact frequencies and `copy_repository_spread.csv` holds repository spread. |
| `skill_size` | Empirical cumulative distribution of complete UTF-8 byte sizes with a log-scaled size axis. `size_bytes_utf8.csv` and three other `size_*.csv` files hold exact frequencies. |
| `history_coverage` | Coverage percentages with counts and denominators by representative location and other occurrences. `history_coverage.csv` includes coverage status and location. |
| `missing_data` | Selected metadata with field-level missing rates and denominators. `missing_data.csv` reports SQL NULL and ASCII-whitespace-only text counts by field and unit. |

`profile.json` contains audit totals, language counts, timestamp ranges, and distribution summaries. `schema.json` contains declared columns, primary-key positions, foreign keys, and indexes. The two `repository_*.csv` files hold exact repository frequency tables. The outputs contain aggregates and schema only.

## Proposed Phase 2 objectives

1. Obtain team approval for pilot scope, units, license and language rules, and proxy definitions. Keep size and exact snapshot copies as the first measurable candidates.
2. Run a bounded same-repository comparator pilot and log how often a historical revision containing a matching skill blob can be verified. Compare eligible source files with shared size and current-path history definitions. Record coverage and selection effects before expanding. [Cohort feasibility](SOURCE_CODE_COHORT.md)
3. Audit language and prose extraction against a small human-labeled set before scoring readability, clarity, or specificity. Pilot post-baseline edits only where reconstructable baseline and follow-up conditions pass.
