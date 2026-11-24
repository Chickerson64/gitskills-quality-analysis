# Preliminary specification

## Confirmed requirements

- Address RQs 4.1 and 4.2 as defined in [INTENT.md](INTENT.md).
- Support reproducible, reviewable analysis with recorded input revisions, commands, parameters, and analysis limitations.
- Compare skill and source-code distributions using measures with a defensible interpretation in both artifacts. Document the units, transformations, and comparison population.
- Document what each quality indicator captures and what copy and edit proxies can support. Frame estimated relationships as associations.
- Keep datasets and local outputs outside version control. Use small, synthetic fixtures for routine tests.
- Phase 0 delivers a documented Python workspace with repeatable lint, format, and test commands. Access to GitSkills data is unnecessary for these checks.

## Candidate methodology

| Question | Candidate approach | Validity issue to check |
| --- | --- | --- |
| 4.1 | Examine size, age, churn, clone coverage, and readability where comparable. Explore a source-code sample from similar repositories or time windows. | Define compatible denominators and distinguish prose measures from code measures. Verify language and repository coverage. |
| 4.2 | Explore document structure, specificity, and language-aware readability as indicators. Compare with observed copies and later path-level changes, where the data supports them. | Check exposure time, observation windows, duplication, missing histories, and alternative explanations. |

## Decisions pending evidence and team approval

- Choose the unit of analysis for each question, such as distinct content, file occurrence, or repository. Define how copies and forks enter the comparison.
- Confirm source-code acquisition, comparator eligibility, sampling design, and measurement definitions.
- Define copy counts and determine whether the history fields can support a genuinely subsequent edit outcome with a baseline and observation window. Preserve missing values when coverage is unknown.
- Decide which languages, NLP measures, descriptive summaries, and statistical methods are defensible after profiling the sample. Document exclusions, dependence, and sensitivity checks.

Record approvals and rationale in [DECISIONS.md](docs/DECISIONS.md).
