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
