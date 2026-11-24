# Contributing

1. Agree on scope in an issue or team discussion before starting. Coordinate shared-file changes and research decisions in the open. Contributors choose or agree on ownership as a team.
2. Branch from current `main`. Use `<type>/<short-topic>`, such as `docs/data-provenance` or `feat/sample-audit`. Keep one coherent change per branch. Coordinate ownership of shared config and log files, and add dated entries to logs without rewriting parallel entries.
3. Use concise imperative commit subjects, such as `docs: record sample provenance`. Include the issue or decision reference when relevant. AI agents need approval before committing or pushing.
4. Open a pull request with scope, rationale, tests and outcomes, research implications, and related issues or decisions. Link the AI usage entry when applicable. Include input identifiers and run records for research changes.
5. Run the [README checks](README.md#checks). Ask another contributor to review the diff and independently rerun a relevant check or reproduce a result. Resolve findings before merging to `main`. Record team approval in [DECISIONS.md](docs/DECISIONS.md) for changes to cohorts, measurement definitions, proxy interpretation, or analysis methods.

Use pull requests and dated logs to credit actual contributions. Keep implementation pull requests focused so teammates can review and integrate them independently.
