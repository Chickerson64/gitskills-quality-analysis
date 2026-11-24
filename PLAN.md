# Project plan

Phase 0 is the only implementation scope for this handoff. Later phases are proposed and depend on evidence and team approval.

| Phase | Status | Milestone and dependencies |
| --- | --- | --- |
| 0. Foundation | Complete | Repository context, source register, logs, Python checks, and review completed. See [PROJECT_LOG.md](docs/PROJECT_LOG.md). |
| 1. Data feasibility | Proposed | Pin the GitSkills sample revision and checksum. Profile schema, key relationships, copy groups, history coverage, and plausible source-code comparator access. Record a feasibility memo and take design choices to the team. |
| 2. Pilot measurement | Proposed | After team approval of pilot definitions and cohorts, implement minimal measures with fixtures and compare sample outputs. Check proxy feasibility, missingness, and the effect of key exclusions. |
| 3. Analysis and replication | Proposed | After pilot review and a decision on data scale, run the approved analysis and sensitivity checks. Have a teammate independently reproduce a selected result. |
| 4. Results handoff | Proposed | Deliver traceable artifacts and limitations from verified runs. The team writes the academic report. |

## Phase 1 exit criteria

- Another teammate can reproduce sample acquisition and schema profiling from recorded commands and identifiers.
- The team can see the observed coverage and gaps for each proposed measure or proxy.
- Decisions on units, candidate cohorts, data access, and which outcomes can be piloted are recorded with their rationale.
