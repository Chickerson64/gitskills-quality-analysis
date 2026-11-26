# Source-code comparison feasibility

Phase 1 investigated acquisition and design options for RQ 4.1. The candidates below are open for team review. The target of the primary pilot would be eligible source files and skill occurrences that coexist in accessible, skill-bearing repositories represented in the sample.

## Candidate cohorts

| Cohort | Practical use | Main constraint |
| --- | --- | --- |
| Source files in the same repository and tree as a sampled skill occurrence | Primary candidate. Pairing shares project, repository activity context, and tree date. GitHub can enumerate a tree and retrieve selected files by immutable revision. | GitSkills documents the skill blob ID and discovery time. Reconstructing and validating a containing tree adds attrition and may select for active or accessible projects. |
| Code bundled with representative skills | Small, local sensitivity cohort using `artifact_siblings` with programming-language detection and available text. Useful for comparing instructions and implementation distributed together. | Representative-only enrichment, folder and text-size caps, and curated script placement change the population. Sibling rows do not give source-file histories. |
| Separate public repositories matched on repository properties | A later sensitivity cohort if comparisons should extend beyond skill-bearing repositories. Sample a dated repository frame, then match on language, project age, activity, size, and fork status measured by the observation cutoff. Check overlap and record unmatched cases. | Requires a suitable dated sampling frame and independent code snapshots. GitSkills samples content hashes, so its induced repository set is biased toward repositories with more discoverable skills. Absence of a discovered skill provides weak evidence of a skill-free repository. |

GitSkills records each sampled `(repo_full_name, path)` and `file_sha`, and documents `discovered_at` as collection time. `file_sha` identifies the file bytes. The published schema provides no discovery commit or tree ID, and repository `pushed_at` is an activity timestamp. Repository `language` can define a sampling stratum and a provisional eligibility filter. Classify code at the file level. A content hash may appear in several repositories and paths. [GitSkills sample schema and collection notes](https://github.com/giuseppedestefanis/gitskills-sample#schema)

## Sample evidence

The pinned SQLite sample has no discovery commit or tree column in `artifacts` or `repos`. A candidate repository screen leaves hundreds of projects per language before historical revision, license, and code-file checks.

| Recorded repository language | All sample repositories in stratum | Passes candidate screen |
| --- | ---: | ---: |
| Python | 3,862 | 966 |
| TypeScript | 2,706 | 775 |
| JavaScript | 1,186 | 367 |

The candidate screen uses observed nonfork metadata, one of five detected licenses, and at least one exact-case `SKILL.md` in a standard location whose representative has valid front matter. Valid front matter is a syntax check. A separate sibling count found 3,876 nonempty-text `.py`, `.ts`, or `.js` rows across 805 repositories. Extension matching here is a screening heuristic and the rows can include repeated content. Run the two queries with `sqlite3 -readonly -header -column data/agent_skills_sample.db`.

```sql
WITH candidates AS (
    SELECT r.full_name
    FROM repos r
    WHERE r.metadata_fetched = 1 AND r.is_fork = 0
      AND r.license IN ('MIT', 'Apache-2.0', 'BSD-2-Clause', 'BSD-3-Clause', 'ISC')
      AND EXISTS (
          SELECT 1
          FROM artifacts a
          JOIN artifacts p ON p.file_sha = a.file_sha AND p.dedup_primary = 1
          WHERE a.repo_full_name = r.full_name AND a.filename = 'SKILL.md'
            AND a.location_class IN ('canonical', 'skills-dir') AND p.frontmatter_valid = 1
      )
)
SELECT r.language, COUNT(*) AS repositories, COUNT(c.full_name) AS pilot_screen
FROM repos r LEFT JOIN candidates c USING (full_name)
WHERE r.language IN ('Python', 'TypeScript', 'JavaScript')
GROUP BY r.language ORDER BY repositories DESC;

SELECT COUNT(*) AS sibling_rows, COUNT(DISTINCT repo_full_name) AS repositories
FROM artifact_siblings
WHERE entry_type = 'file' AND LENGTH(CAST(content AS BLOB)) > 0
  AND (LOWER(entry_name) GLOB '*.py' OR LOWER(entry_name) GLOB '*.ts'
       OR LOWER(entry_name) GLOB '*.js');
```

## Bounded pilot after approval

1. Define the eligible skill population and allowed repository licenses before inspecting outcomes. A candidate run could attempt up to 18 repositories, six from each stratum in the table, with one sampled skill occurrence and up to five source files per repository. Rank eligible repositories and occurrences by a seeded hash of stable identifiers. Record the frame, strata counts, seed, attempts, and exclusions. Apply the same predeclared rule for repositories and occurrences that miss eligibility, keeping metric values out of replacement decisions.
2. For each occurrence, record the source repository identity and branch examined. Use a predeclared candidate revision rule, such as the first commit returned for the current default branch with `until=discovered_at`, then verify its committer timestamp is at or before the cutoff and confirm its tree contains a regular file at the exact skill path with the observed `file_sha`. Store the resolved commit and tree IDs. Matching the blob establishes coexistence in the reconstructed tree. The current default branch may differ from the July 2026 branch, and multiple versions of the repository may share the verified blob. Record changed paths or hashes, inaccessible repositories, ambiguous matches, and truncation as separate failure reasons. A fallback can resolve the same known immutable revision in Software Heritage where available. [GitHub commit listing](https://docs.github.com/en/rest/commits/commits#list-commits) [GitHub Git Trees API](https://docs.github.com/en/rest/git/trees#get-a-tree) [Software Heritage revision API](https://docs.softwareheritage.org/devel/swh-web/uri-scheme-api-revision.html)
3. Enumerate the pinned tree, filter out symlinks, submodules, binary files, generated or vendored code, and skill-bundled files for the primary cohort. Specify eligible programming languages and treatment of tests and examples up front. A pinned classifier such as Linguist can inform the rule. An extension and path prefilter followed by validation of selected blobs is a cheaper pilot, with its misclassification separately audited. Set a uniform byte cap, record its effect for both artifacts, and deduplicate the eligible source path list. Draw files without replacement by ranking paths with a recorded seeded hash independent of size, age, churn, and clone measures. Record explicit tree traversal and request budgets. A truncated inventory requires complete traversal within budget or an explicit missing-inventory result. [GitHub Git Trees API](https://docs.github.com/en/rest/git/trees#get-a-tree) [GitHub Linguist classification](https://github.com/github-linguist/linguist/blob/main/docs/how-linguist-works.md)
4. Fetch selected blobs or file bytes at the pinned revision. Verify blob IDs and capture endpoint/API version, retrieval time, status, size, and content checksum. Cache permitted inputs outside Git. Check the license evidence at the chosen revision, including file-level or directory-level notices when relevant. GitHub's detected license summarizes recognized root license text and is only a screening signal. Store provenance and aggregate measures with the analysis, subject to the approved source licensing and retention policy. Keep retrieved material inert. Monitor API limits and report the request, byte, and repository budget actually used. [GitHub repository contents API](https://docs.github.com/en/rest/repos/contents#get-repository-content) [GitHub license detection](https://docs.github.com/en/rest/licenses/licenses#about-licenses) [GitHub repository licensing](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository) [GitHub REST rate limits](https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api)
5. Summarize repository-level pairs, such as one skill versus its repository's median sampled source file, with distributions by language and repository weighting explicit. For history measures, extract both skill and code history at the resolved revision with the same window, branch ancestry, path and rename convention, pagination, and censoring rule. If age requires history earlier than the collection budget reaches, mark it as censored. For exact-clone coverage, compare equal, defined reference frames. Tree-wide code multiplicities and GitSkills sample-wide skill multiplicities address different populations. Prefer a complete common repository frame or defer the comparison. Compare prose scores only on defined prose segments such as comments, with their eligibility and missingness reported.

Shared repositories control some project-level differences. File age, release stage, language, generated content, and the role of code versus instructions can still differ. Comparing distributions by artifact type is descriptive. Report attrition by language and depth, avoid matching on a metric under study, and account for clustering by repository and owner or fork family. Exact-content groups can cross project boundaries. If later work uses held-out validation, keep repositories and shared-content groups separated across splits, or report cases where connected groups make that infeasible. Use baseline-time metadata for any forward-looking variant and keep subsequent commits out of feature extraction.

## Status and decisions

Reviewed the official sample and service documentation. Phase 1 did not download comparator source files or measure the success rate of historical tree recovery. A shell probe to the GitHub API endpoint could not resolve `api.github.com` in the workspace sandbox. The team needs to approve eligibility, strata and weights, revision reconstruction and fallback, licensing and retention, request budget, and comparable history and clone definitions. A useful Phase 2 feasibility result would report attempted and eligible counts per stage, the share of pinned trees with a verified skill blob, the yield of eligible code, and paired sample sizes for each approved metric.

See the [Issue 4 measurement alignment proposal](TRADITIONAL_METRICS.md#issue-3-coordination) for shared file and history rules.

## Issue 3 acquisition pilot

Run from the repository root with the pinned sample and authenticated GitHub
CLI (or `GH_TOKEN` supplied through the environment):

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison --output outputs/issue3-reviewed --cache data/issue3-cache
```

The seed `issue3-v1` ranks repositories, paths and files by SHA-256. Six
repositories per recorded language are attempted, with one eligible skill per
repository and no replacements. Apply the Phase 1 license and location screen
and a 128 KiB cap to both artifacts. Select up to five same-stratum extension
matches per verified tree. Exclude symlinks, submodules, common generated and
vendor directories, minified JS, declaration files, and files under nested
skill directories. A root skill does not exclude the entire repository.
Validate source UTF-8, size and Git blob hash after selection. Failed files
stay in the table with reasons and are not replaced.

The API resolves the current default branch at discovery or earlier and
verifies the exact skill path and blob in a complete historical tree. This
establishes coexistence, with the original discovery revision still unknown.
Record pinned commit and tree, current metadata retrieval time, historical
root license or copying file evidence, and notice paths and hashes. The
GitSkills license label is a screening signal and historical paths and hashes
are evidence for later inspection. File-specific permission remains unverified.
Retain response bodies only in the ignored cache and keep downloaded material
inert. The first uncached run permits 300 GETs and pauses new requests upon
403, 429, or exhausted quota. Rerunning reuses successful responses and retries
uncached failures. The measured acquisition took 172 requests with 4,658,270
bytes of successful response bodies. The reviewed rerun reused 170 responses
and retried two 404s.

Age and path touches use the same GitHub path history query for both artifacts
at the verified commit, with the commit's committer timestamp as age anchor.
An additional page or invalid chronology leaves both measures blank. This
measures API-visible path history with no rename reconstruction. Tree matches
include the file itself and count exact blob equality across all regular files
in the same verified tree. This common within-tree frame differs from Issue 4's
sample-wide reuse denominator.

Repository language, detected license, stars, forks and creation time come from
the July 2026 GitSkills metadata snapshot. Exact per-repository metadata
observation dates are unavailable. Repository age uses skill discovery as its
anchor. Historical skill counts cover regular exact-case SKILL.md paths.
Source counts and extension distribution cover the filtered three-extension
inventory before size, stratum and decoding filters. Sampled source line sum
covers measured files only. Total repository source lines and contributors
remain missing to avoid extra requests and unsupported extrapolation.

### Observed results

Fifteen of 18 revisions matched the expected skill blob. Two repository reads
returned 404 and one tree held a different or missing skill blob. One verified
tree lacked the required root license evidence. Two more yielded no eligible
same-stratum source files. The pipeline measured 14 skills and 54 source files,
with 12 complete repository pairs, four in each stratum. All 68 measured files
had usable path histories. Median paired differences (skill minus repository
median source file) were −1,811 bytes, −64 physical lines, −63 nonblank lines,
and zero for age, path touches and exact tree multiplicity. These are descriptive
results from a selected pilot. See the ignored output directory for separate
joinable CSVs, paired differences, summary JSON, and PNG/SVG distributions.

At the observed initial request rate, 300 attempts would require roughly 2,900
requests before retries. Expansion needs team approval for eligibility,
licensing review, treatment of failed reconstructions and sampling weights.
Use stop-and-resume batches and audit attrition before interpreting comparisons.

The [offline eligibility audit](COHORT_ELIGIBILITY_AUDIT.md) compares expansion scenarios across the entire pinned repository frame. Changes to eligibility remain proposed.

## Nine-language expansion pilot

The expanded mode uses the audited 3,743-repository frame. It preserves the
front matter validity flag and location class on skill and repository rows.
The default mode retains the original 2,108-repository frame and its original
18 selections for sensitivity analysis. Use separate output and cache paths:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison --expanded --output outputs/issue3-expanded --cache data/issue3-expanded-cache
```

The bounded stress pilot selects two distinct repositories per language by
the existing seeded repository and path ranking. The first slot requires a
nonstandard path and the second requires invalid or missing front matter.
When a requirement cannot be met, the next unused ranked repository fills the
slot with a recorded fallback label. Java has no eligible invalid-front-matter
candidate. This design exercises the relaxed rules and does not estimate an
expansion-wide acquisition rate.

The new exact suffix rules are Shell `.sh/.bash`, Rust `.rs`, Go `.go`,
C# `.cs`, C++ `.cpp/.cc/.cxx/.hpp/.hh/.hxx`, and Java `.java`.
Extensionless scripts, uppercase suffixes and ambiguous C/C++ `.h` files are
outside these rules. Historical inventory excludes symlinks, submodules,
nested skill bundles, known vendor and build directories and common generated
Go and C# suffixes. Size, UTF-8, binary and Git blob integrity checks apply to
selected source files. These heuristics cannot identify every generated or
vendor file. Tests and examples remain eligible unless excluded by another rule.

An independent reviewer inspected 12 of 2,183 qualifying nonstandard
occurrences in ascending SHA-256 order of
`issue3-path-audit-v1\0<repo>\0<path>`, using path and brief inert content
to judge whether each document looked like a skill. Eleven were plausible,
one was ambiguous and template-like, and none was a clear false positive.
The 12 occurrences covered 11 repositories and all had valid front matter.
The screen does not validate the invalid-front-matter relaxation or establish
a population false-positive rate.

### Historical license recovery

The expanded frame has 4,908 additional repositories missing a license label
and 845 with a label outside the allowlist when all other rules are applied.
The historical tree request already exposes candidate root LICENSE or COPYING
paths and blob IDs. Use that evidence to triage a separately approved audit.
A recognized text match would require retrieving the pinned license blob,
typically one extra cached read per candidate with a root file, and checking
scope and exceptions before inclusion. For an unacquired repository, allow up
to three preceding reads for metadata, revision and tree, plus the license
blob read. Missing root evidence leaves the case unresolved. Raw historical
notices, directory exceptions and file-specific permission can require human
review. No license-missing repositories were admitted or queried for this run.

### Expanded results and acquisition budget

The pilot attempted 18 repositories and verified 17 expected skill blobs.
It measured 17 skills and 72 source files and yielded 15 paired repositories.
One TypeScript repository returned 404. One Java and one JavaScript
repository had no eligible source files. Each of the six added languages
yielded a pair. The 11 nonstandard selections yielded eight pairs, and all
ten invalid-front-matter selections yielded pairs. These groups overlap.
Median paired skill-minus-source differences were −4,329 bytes, −144
physical lines, −129 nonblank lines, −1.36 days and −1 path touch. Median
exact tree multiplicity difference was zero. See the [aggregate summary](artifacts/issue3-expanded/summary.json)
and local paired tables and plots under `outputs/issue3-expanded`.

The run used 213 requests, received 6.64 MB of successful response bodies,
and occupied about 7 MiB of cache and 0.57 MiB of outputs on disk. Applying
the observed request rate to 3,743 repositories gives about 44,300 requests.
The current endpoint structure permits up to 14 reads per attempted
repository before retries, or about 52,400 total. Scaling the observed
disk footprint gives about 1.4 GiB of cache and 118 MiB of results. Treat
these as planning estimates. Tree size and history variability can change
the storage needed. The 300-request cap makes the runner suitable for
bounded work. Full acquisition still needs deterministic batch manifests,
quota-aware scheduling, retained failure accounting, and a storage allowance.
The original 18-repository output remains separate.

## Full nine-language acquisition

The full runner freezes all 3,743 repositories and one occurrence per
repository before network reads. It uses the existing seeded hash to choose
paths and order repositories. Its 100-repository batch manifests reference
the immutable manifest digest. Checkpoints are written atomically under a
single-writer lock and are validated against the manifest on resume.
A terminal outcome preserves the selected repository and reason. A
transient network, quota, or authentication failure is deferred and retried
on resume, with successful endpoint responses reused from either pilot
cache or the full-run cache.

Run or resume from the project root with authenticated GitHub CLI:

```sh
UV_CACHE_DIR=/tmp/gitskills-phase1-uv MPLCONFIGDIR=/tmp/gitskills-issue4-mpl PYTHONPATH=src uv run --locked python -m gitskills_quality.comparison_full --state data/issue3-full --output outputs/issue3-full --budget 1500
```

Use the same state and output paths on each invocation. In Codex, run the
network command with network-enabled execution if the default sandbox
blocks GitHub. Let an existing invocation exit before resuming. A session
budget stop can resume immediately. For quota stops, the persisted
`data/issue3-full/progress.json` reports `resume_after` using the REST
reset or Retry-After headers with a conservative minimum cooldown.
Authentication failures require valid GitHub CLI authentication or an
environment token. Session records preserve request accounting. Stopping
between checkpoints may repeat interrupted endpoint reads but cannot emit
duplicate completed measurements.

The runner produces exact manifest-prefix reports at 100, 500, 1,000,
2,000 and 3,743 terminal outcomes. Inaccessible or excluded repositories
remain in the denominator. Each report includes blob content metrics,
skill occurrences, sampled source files, repositories, within-repository
pairs and distribution plots. The full pinned sample remains the source of
the separate reuse outcome table. Original repository membership and
whether the selected occurrence itself passes the old rules are separate
flags. There are 2,108 and 2,063 such flags, respectively.

Effects use each skill minus its repository's median measured source for a
metric. Reports provide paired group sizes, raw mean differences, direction
proportions and percentile intervals from 500 seeded repository resamples.
These intervals describe observed pairs and assume independent repositories.
Shared hashes or owners can violate that assumption. The intervals do not
correct for selection or acquisition failures. Language, location and front
matter strata use the same metric rules. The 4,908 missing-license repositories
remain outside the frozen frame.

The [first 100 outcomes](artifacts/issue3-full-0100/summary.json) include
87 verified trees, 77 paired repositories and 354 measured source files.
The median paired skill-minus-source difference was 1,068 bytes and
11 physical lines. These are an interim manifest prefix, not full-cohort
estimates. Local milestone tables and plots are in `outputs/issue3-full/0100`.

The team finalized this exact 3,743-repository manifest as the acquisition
scope because of licensing and resource constraints. The frame is conditional
on discovery in the pinned sample, recorded licenses, eligible languages
and accessible historical trees. It does not represent all skill repositories.
The earlier expansion figures are sensitivity bounds rather than further
acquisition targets. [Mac migration and unattended runbook](ISSUE3_MAC_MIGRATION.md)
