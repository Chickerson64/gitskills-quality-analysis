# GitSkills sample data dictionary

Verified against the SQLite sample at GitSkills repository revision
`fff3df93beeee51a5444450891751f143e38da3e`. The database declares UTF-8,
`user_version = 0` and `application_id = 0`. Identify the schema by the
pinned revision and checksum. The four research tables below are joined
through logical keys. The database declares primary keys and indexes, with
zero foreign-key constraints. SQLite also maintains `sqlite_sequence`.
[Pinned upstream documentation](https://github.com/giuseppedestefanis/gitskills-sample/blob/fff3df93beeee51a5444450891751f143e38da3e/README.md)

## Tables and analysis units

| Table or derived unit | Rows | Identity and relationship |
| --- | ---: | --- |
| `artifacts` | 29,786 | One occurrence per primary key `(repo_full_name, path)`. Join many-to-one to `repos.full_name`. |
| Distinct content | 13,000 | One group per `artifacts.file_sha`. Select `dedup_primary = 1` when a single row of text is needed. |
| `repos` | 11,841 | One repository per primary key `full_name`, with 10,786 distinct `owner` values. Its sample occurrences are limited to the selected content hashes. |
| `artifact_siblings` | 47,829 | One folder entry per primary key `(repo_full_name, artifact_path, entry_name)`. Both `repo_full_name` and `artifact_path` are needed to join an occurrence. |
| `mining_runs` | 7 | One collection run per integer primary key `run_id`. The sample exposes no run ID on individual occurrences. |

Every occurrence has a matched repository, every repository has a sampled
occurrence, and every sibling entry has a matched occurrence. All 29,786 hashes
are populated lowercase 40-character hexadecimal values. Each hash has exactly
one flagged representative and that row has nonempty text. The authors sampled
the 13,000 lowest hashes and retained the source dataset's occurrences of each
selected hash. Copy-group size is therefore a snapshot count for the sampled
hash, conditional on the source dataset's discovery and retention rules.

## `artifacts`

| Fields | Meaning and observed coverage |
| --- | --- |
| `repo_full_name`, `path`, `filename`, `location_class` | Repository and exact current path, basename, and upstream classification (`canonical`, `skills-dir`, `other`). The exact basename is `SKILL.md` on 29,408 rows, with 378 case variants. |
| `file_sha`, `dedup_primary` | Git blob hash and representative flag. For all 13,016 populated texts, the exact UTF-8 bytes with the Git blob header reproduce the stored hash. The representative records an enrichment choice, which prefers canonical paths, and carries no assertion of origin. |
| `content`, `content_fetched`, `content_sha_ok` | Archived text and retrieval bookkeeping. All 13,000 representatives have text and `content_fetched = 1`. Verification status is 1 on 12,849 representatives and 2 on 151 repaired via the blob API. Sixteen non-representatives also carry verified text identical to their representative. One representative contains an embedded NUL, so use a length operation that counts past it. |
| `frontmatter_valid`, `name`, `description`, `body_chars` | Upstream parser validity flag, parsed fields, and character count of the body by the upstream parser. There are 11,291 valid flags and 1,709 invalid flags among representatives. All representatives have `body_chars`, including one with zero. Name is populated on 11,339 and description on 11,435 after treating empty strings as missing. The 16 extra text rows also have body lengths equal to their representatives. |
| `sibling_count`, `sibling_bytes`, `has_scripts`, `has_references`, `composition_fetched`, `composition_truncated` | Folder summary and listing status at this path. Of 13,000 representatives, 12,990 have populated summaries, of which 1,755 are flagged as truncated. Folder measurements belong to the specific occurrence. |
| `discovered_at` | UTC time at which search recorded the occurrence. All 29,786 rows have a parseable timestamp. Range is July 9–20, 2026, UTC. |
| `history_fetched`, `first_commit_at`, `last_commit_at`, `commit_count` | Upstream status and current-path history summary. There are 3,010 rows with status 1 and all three summary fields populated. All are representatives. The other 9,990 representatives and all 16,786 non-representatives have status 0 and NULL summaries. Of the observed histories, 2,028 have one commit and 982 have multiple commits. |
| `first_commit_author`, `last_commit_author`, `first_commit_author_type`, `last_commit_author_type`, `first_commit_message`, `last_commit_message` | Endpoints of the collected history. The upstream release uses pseudonymous account codes, retaining bot logins, and masks identified personal information in messages. Empty author types can occur when an account type is unavailable. |

History coverage among representatives varies by location. Canonical paths
account for 1,755 of 1,762, paths under a skills directory for 813 of 7,416,
and other paths for 442 of 3,822. The first current-path commits range from
April 14, 2025 to July 19, 2026, and last commits from April 14, 2025 to
July 23, 2026. On 150 occurrences the last commit is later than discovery.
On 29 the first commit is later than discovery. Discovery records search
timing and the history summaries describe current paths at enrichment. The
sample supplies neither a joined baseline blob revision nor regular follow-up
observations. A current-path commit count is available as a retrospective
summary and cannot establish an edit to the discovered text after discovery.

## `repos`

| Fields | Meaning and observed coverage |
| --- | --- |
| `full_name`, `owner` | Repository and owner names. Repository name is the occurrence join target. |
| `stars`, `forks`, `is_fork` | Snapshot GitHub stars, fork count, and fork flag. Keep zero as a value and SQL NULL as unknown. |
| `language`, `license`, `description` | Repository programming-language label, upstream license label, and repository description. Language is NULL on 37 rows and empty on 691. License is NULL on 37 rows and empty on 6,294. Description is NULL on 4,752. Repository language gives no direct information about the natural language of skill text. |
| `created_at`, `pushed_at`, `metadata_fetched` | Repository creation and last-push timestamps and metadata status. All rows have status 1, including 37 with NULL counts, fork status, and timestamps. Determine eligibility using each required field. The latest repository push timestamp in the sample is July 21, 2026, UTC. |

## `artifact_siblings`

| Fields | Meaning and observed coverage |
| --- | --- |
| `repo_full_name`, `artifact_path`, `entry_name` | Parent repository and skill path, plus the sibling entry name. Thirteen entries relate to four non-representative occurrences. |
| `entry_type`, `entry_size`, `entry_sha` | Entry classification, reported byte size, and Git object hash. There are 39,046 file entries and 8,783 directory entries. |
| `content`, `content_fetched`, `skipped_reason` | Optional retrieved text, status, and reason. There are 22,278 non-NULL texts, including 91 empty strings. Of the 22,349 entries with status 1, 71 have NULL text. The `skipped_reason` column is NULL throughout this sample. |

## `mining_runs`

| Fields | Meaning and observed coverage |
| --- | --- |
| `run_id`, `artifact_type`, `query` | Run key, searched artifact type, and upstream search query. The seven rows all have artifact type `agent-skills`. |
| `started_at`, `finished_at` | UTC endpoints of upstream runs. The earliest run began July 9, 2026 at 17:26 UTC and the latest end was July 20, 2026 at 22:26 UTC. All endpoints are present. |
| `discovered`, `note` | Upstream per-run discovery tally and optional note. Run tallies describe collection operations and provide no denominator for sample coverage. |

For declared types, key columns, and indexes, run `sqlite3 -readonly
data/agent_skills_sample.db '.schema'` from the repository root. Preserve the
raw database and keep materialized query outputs aggregate.
