# Issue 3 offline eligibility audit

This audit covers all 11,841 repositories in the pinned GitSkills sample.
An independent filter passes if any occurrence in the repository satisfies
that rule. Cumulative and leave-one-out counts require a **single occurrence**
to satisfy all active occurrence rules. The final two columns coincide because
both measure the difference from the full filter set. Percentages use the full
11,841 repository denominator. The waterfall follows the order below.

| Filter | Independent | % | Cumulative | Solely excluded | Recovered if removed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Metadata fetched | 11,841 | 100.00 | 11,841 | 0 | 0 |
| Recorded nonfork | 11,804 | 99.69 | 11,804 | 0 | 0 |
| License allowlist | 4,492 | 37.94 | 4,492 | 3,532 | 3,532 |
| Python, JavaScript or TypeScript | 7,754 | 65.48 | 2,946 | 1,177 | 1,177 |
| Exact filename SKILL.md | 11,726 | 99.03 | 2,917 | 12 | 12 |
| Standard location | 9,367 | 79.11 | 2,242 | 633 | 633 |
| Representative blob join | 11,841 | 100.00 | 2,242 | 0 | 0 |
| Valid representative front matter | 10,975 | 92.69 | 2,108 | 134 | 134 |
| Representative content 1–131,072 bytes | 11,839 | 99.98 | 2,108 | 0 | 0 |

The 37 repositories outside the nonfork rule have unknown fork status. The
language leave-one-out count includes missing labels. The broader cohorts
require a recorded language.

![Repository eligibility waterfall](artifacts/issue3-eligibility/eligibility_waterfall.png)

## Counterfactual cohorts

Unique skills are distinct Git blob hashes across qualifying occurrences.
An occurrence is a repository and path. Per-language unique counts may overlap.

| Cohort | Repositories | Unique skills | Occurrences |
| --- | ---: | ---: | ---: |
| Current | 2,108 | 2,483 | 4,041 |
| Remove front matter requirement | 2,242 | 2,675 | 4,290 |
| Remove location requirement | 2,741 | 3,551 | 5,865 |
| Remove both | 2,917 | 3,864 | 6,281 |
| Expand to nine languages | 2,758 | 3,103 | 4,818 |
| Nine languages and remove both | 3,743 | 4,653 | 7,302 |
| All nonblank recorded labels | 3,117 | 3,423 | 5,348 |
| All nonblank recorded labels and remove both | 4,189 | 5,291 | 8,586 |

The nine-language option adds Shell, Rust, Go, C#, C++ and Java. The combined
option spans Python 1,463, TypeScript 978, JavaScript 476, Shell 366, Rust 168,
Go 147, C# 88, C++ 32 and Java 25 repositories. All-label scenarios provide
an upper sensitivity bound that includes labels such as HTML and Markdown.
Full language distributions for every scenario are in the [audit JSON](artifacts/issue3-eligibility/audit.json).

| License state | All repositories | Pass all other current filters |
| --- | ---: | ---: |
| Allowlisted | 4,492 | 2,108 |
| Missing or blank | 6,331 | 3,029 |
| Recorded outside allowlist | 1,018 | 503 |

A recorded license outside the pilot allowlist is ineligible under this
protocol. Repository labels alone cannot establish rights for specific files.

## Scope and recommendation

These are pre-acquisition frame sizes. The seed ranking and six-per-stratum
quota are sampling steps. Pinned-tree recovery, skill blob match, license
evidence, code path and extension rules, file size, blob integrity, UTF-8 and
history eligibility depend on historical responses. The pinned sample cannot
support all-repository pass, sole-exclusion or recovery counts for those rules.
The existing 18-repository results remain the evidence for acquisition yield.

For expansion, propose the 3,743-repository frame, subject to team approval.
Keep exact filenames, the size cap, nonfork and license screens, and historical
blob verification. Record front matter and location as strata and audit
nonstandard paths for false positives before sampling at scale. Define and
validate file classifiers and exclusions for the six added languages first.
Keep the current 2,108-repository frame as a sensitivity comparison. Missing
licenses warrant a separate provenance review rather than automatic inclusion.

## Reproduction

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.cohort_audit
```

This validates the pinned database and writes the waterfall, comparison CSV,
filter CSV, license CSV, language CSV and JSON under `outputs/issue3-eligibility`.
A separate read-only SQL query reproduced the current-frame counts.
