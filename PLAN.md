# Project plan

Phase 1 is the current implementation scope. Phase 2 depends on team approval of pilot definitions and cohorts.

| Phase | Status | Milestone and dependencies |
| --- | --- | --- |
| 0. Foundation | Complete | Repository context, source register, logs, Python checks, and review completed. See [PROJECT_LOG.md](docs/PROJECT_LOG.md). |
| 1. Data feasibility | Sample audit delivered for team review | Pin the GitSkills sample revision and checksum. Profile schema, key relationships, copy groups, history coverage, and plausible source-code comparator access. Record a feasibility memo and take design choices to the team. |
| 2. Pilot measurement | Proposed | After team approval of pilot definitions and cohorts, implement minimal measures with fixtures and compare sample outputs. Check proxy feasibility, missingness, and the effect of key exclusions. |
| 3. Analysis and replication | Proposed | After pilot review and a decision on data scale, run the approved analysis and sensitivity checks. Have a teammate independently reproduce a selected result. |
| 4. Results handoff | Proposed | Deliver traceable artifacts and limitations from verified runs. The team writes the academic report. |

## Team work tracking

Broad implementation work is tracked in GitHub Issues [#3–#9](https://github.com/Chickerson64/gitskills-quality-analysis/issues). The private [GitSkills Research Roadmap project board](https://github.com/users/Chickerson64/projects/1) tracks this work. Keep Phase 2 work proposed until the team approves definitions and cohorts.

## Phase 1 exit criteria

- Another teammate can reproduce sample acquisition and schema profiling from recorded commands and identifiers.
- The team can see the observed coverage and gaps for each proposed measure or proxy.
- Evidence on units, candidate cohorts, data access, and which outcomes can be piloted is recorded with its rationale. The team approves pilot methods in [DECISIONS.md](docs/DECISIONS.md).

Issue 4 has delivered a [descriptive sample pilot](docs/TRADITIONAL_METRICS.md). Modeling and comparator rules remain pending team approval.

Issue 3 has delivered a [bounded same-tree pilot](docs/SOURCE_CODE_COHORT.md#issue-3-acquisition-pilot) for team review.

Issue 3 full acquisition is in progress. The [full acquisition record](docs/SOURCE_CODE_COHORT.md#full-nine-language-acquisition) describes milestones and resumption.
