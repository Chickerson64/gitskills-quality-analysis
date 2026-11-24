# GitSkills Quality Analysis

CSU CS440 Group 18 studies AI agent skills for the MSR 2027 GitSkills Mining Challenge. Skills are natural-language instructions stored alongside software, sometimes with scripts and reference material. This project examines how software engineering measures and NLP indicators can help characterize them.

- **RQ 4.1** asks which software metrics transfer to skills and how their distributions compare with source code.
- **RQ 4.2** asks which observable quality indicators can be defined and how they relate to proxies such as copy count and subsequent edits.

See the [official challenge](https://2027.msrconf.org/track/msr-2027-mining-challenge) and the [source register](docs/SOURCES.md).

## Status

Phase 0 establishes the research plan, collaboration workflow, and Python environment. Empirical work begins with a sample feasibility audit. The comparison cohort, measurement definitions, and analysis methods are pending team review.

## Repository guide

| Path | Purpose |
| --- | --- |
| [INTENT.md](INTENT.md), [SPEC.md](SPEC.md), [PLAN.md](PLAN.md) | Research objectives, requirements, and milestones |
| [AGENTS.md](AGENTS.md), [CONTRIBUTING.md](CONTRIBUTING.md) | Agent instructions and contributor workflow |
| [docs/](docs/) | Sources, decisions, and project, AI, and experiment logs |
| [src/gitskills_quality/](src/gitskills_quality/), [tests/](tests/) | Python research package scaffold and smoke test |

Use `data/` for local datasets and `outputs/` for generated analysis artifacts. Git ignores both directories.

## Setup

Install Python 3.13 and [uv](https://docs.astral.sh/uv/getting-started/installation/). From the repository root, create the local environment from the lockfile.

```sh
uv sync --locked --python 3.13
```

Setup installs the development tools. Pytest reads the scaffold directly from `src/`. The checks require no datasets or credentials.

## Checks

```sh
uv run --locked ruff check .
uv run --locked ruff format --check .
uv run --locked pytest
```

Use `uv run --locked ruff format .` to apply the shared Python formatting. See [CONTRIBUTING.md](CONTRIBUTING.md) before opening a pull request.
