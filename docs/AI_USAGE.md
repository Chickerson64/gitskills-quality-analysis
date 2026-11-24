# AI usage

AI may support implementation and repository documentation. The team authors the academic report without AI-generated prose.

## 2026-11-24 · Phase 0

- **Tool and scope.** Codex inspected the repository, consulted public challenge and dataset documentation, authored the repository scaffold and project documentation, and ran development checks.
- **Spec-driven work and context engineering.** The user’s Phase 0 brief set the acceptance criteria. The repository now carries its intent, requirements, roadmap, and agent instructions in dedicated files. Open methodology decisions remain visible.
- **Scoped delegation and independent review.** A separate Codex subagent reviewed the foundation read-only, repeated development and documentation checks, and identified an onboarding ambiguity that was corrected in the README.
- **Automated verification.** The lockfile and local Ruff and pytest commands provide repeatable checks. Outcomes are recorded in [PROJECT_LOG.md](PROJECT_LOG.md).
- **Human ownership.** The brief supplied the scope and report boundary. Major research design decisions remain pending team approval in [DECISIONS.md](DECISIONS.md).

## Planned practices

- Use scoped implementation delegation for bounded tasks with clear file ownership and acceptance checks.
- Create reusable agent skills once schema audits or provenance checks have stabilized into repeatable workflows.
- Ask a teammate to independently reproduce a pilot result. Record the commands and outcomes.
- Obtain human approval for major decisions on cohorts, operational definitions, and interpretation.

For future AI-assisted work, record the date, tool, purpose, affected files, checks or reviews, and any limitations. Credit human contributions using actual pull requests and review records.
