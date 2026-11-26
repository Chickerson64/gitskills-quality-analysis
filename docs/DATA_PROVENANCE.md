# GitSkills sample provenance

| Item | Recorded value |
| --- | --- |
| Source | Official GitSkills MSR 2027 sample repository, revision `fff3df93beeee51a5444450891751f143e38da3e` |
| Retrieved | 2026-11-24 from the revision-specific raw GitHub URL |
| Archive | `agent_skills_sample.zip`, 86,721,947 bytes |
| Archive SHA-256 | `28a83ce750abde8fb904bc23191cb877a3645a1600eb326069fb2c18e7246fe8` |
| Member | `agent_skills_sample.db`, 290,955,264 bytes |
| Database SHA-256 | `683888c923a51952fb66f83f21351ed5bf1127ddddf380e517592ae27c367658` |
| Format | UTF-8 SQLite, `PRAGMA user_version = 0`. Use the SHA-256 as the schema and data release identifier. |

The authors selected the 13,000 lowest distinct Git blob hashes and included the source dataset's occurrences and associated records for those groups. The result represents groups found by the July 2026 collection. Repository counts are conditional on inclusion of the selected hashes. GitHub code search limits branch, file size, activity, repository size, and fork visibility. Sources include the [pinned sample README](https://github.com/giuseppedestefanis/gitskills-sample/blob/fff3df93beeee51a5444450891751f143e38da3e/README.md), [pinned ZIP](https://raw.githubusercontent.com/giuseppedestefanis/gitskills-sample/fff3df93beeee51a5444450891751f143e38da3e/agent_skills_sample.zip), and [official challenge](https://2027.msrconf.org/track/msr-2027-mining-challenge).

The companion dataset card states CC BY 4.0 for metadata and aggregation, with file text governed by its source repository license. The pinned sample repository has no separate license file. Repository license values are incomplete and cannot establish the license for every file or every copy. Keep source text local and verify file-specific permissions before redistribution. [Companion dataset license statement](https://huggingface.co/datasets/mvaccargiu/gitskills#license)

## Reproduce from the repository root

Use Python 3.13 and uv. Acquisition needs HTTPS access to `raw.githubusercontent.com`, no GitHub credentials, and about 361 MiB for the ZIP and extracted database together. The first environment sync may require access to package indexes. Validation and profiling run offline after setup and acquisition.

```sh
uv sync --locked --python 3.13
PYTHONPATH=src uv run --locked python -m gitskills_quality.sample
PYTHONPATH=src uv run --locked python -m gitskills_quality.sample --validate-only
PYTHONPATH=src uv run --locked python -m gitskills_quality.explore --output-dir outputs/phase1
PYTHONPATH=src uv run --locked python -m gitskills_quality.basic_metrics --output-dir outputs/phase1
```

Acquisition verifies exact sizes and SHA-256 hashes, extracts the single expected member into a temporary file, runs SQLite integrity validation, and publishes verified files. Existing mismatches produce an error. Move a mismatching file out of the acquisition directory before retrying. The profiler and basic-metrics exporter validate the DB and open it read-only. Keep inputs in Git-ignored `data/` and generated files in Git-ignored `outputs/`. See the [data dictionary](DATA_DICTIONARY.md) and [exploratory results](EXPLORATION.md).

The basic-metrics command writes `skill_metrics.csv` and
`skill_metrics_metadata.json`. The CSV has one row per distinct Git blob hash,
with full-document byte and character lengths, physical and nonblank line
counts, the upstream parsed body-character count, total observed occurrences,
additional occurrences beyond one, and distinct repositories. `copy_count`
includes the representative occurrence and does not imply which occurrence
came first. The export contains no skill text. Its metadata records the pinned
revision, database checksum, row count, and metric definitions.

## Provisional Jev scoring pilot

The [Jev metrics command](../src/gitskills_quality/jev_metrics.py) selects
distinct skill hashes from the full pinned public-skill sample and submits one
representative text at a time to Defapi's Decisions API when explicitly
requested. The project approved this sample as the pilot selection frame; no
per-hash allowlist is used. The request uses model `typesafe/jev-1.13`,
`POST https://api.defapi.org/api/v1/decisions`, and a Bearer API key. The state
is the skill document text; each rubric is a typed `score` question. The three
candidate dimensions and five ordered anchors are documented in the
[metric feasibility record](METRIC_FEASIBILITY.md).

The returned score is a probability-weighted position from 0 to 4; the CSV's
`*_score_0_1` values divide that position by four. These are exploratory model
rubric scores, not calibrated probabilities of skill quality or validated
readability measures. The output also preserves each score's raw position,
confidence, probability distribution, rubric fingerprint, language estimator,
served model version, provider and task ID where returned, and usage where
returned.

The default selection is up to 25 distinct hashes chosen deterministically with
seed 17. This is a local preflight only: no skill text leaves the machine unless
`--send` is supplied. `--all --send` submits all hashes in the pinned sample;
review the 25-skill pilot before doing so. The `--send` option is intentionally
explicit. API submission sends skill text to Defapi and its serving
provider, so review Defapi's [privacy policy](https://defapi.org/privacy-policy)
and [terms of service](https://defapi.org/terms-of-service) before sending.
In particular, the terms grant Defapi a license to use submitted user content
to operate and improve its services and say that the service relies on
third-party model providers. Do not submit private or confidential material.
Enter the API key into the Bash environment, never source code. This prompt
does not echo the key:

```sh
read -rsp "Defapi API key: " DEFAPI_API_KEY
printf '\n'
export DEFAPI_API_KEY
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_metrics
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_metrics --send
```

Outputs are `jev_metrics.csv` and `jev_metrics_metadata.json` under
`outputs/phase1/jev-defapi-pilot/`. This separate directory avoids resuming the
earlier failed OpenRouter attempt. The CSV contains scores and hashes, not skill
text.
It also records the existing heuristic document-language estimate so pilot
scores can be inspected by language; this label is not a validated eligibility
decision.
Successful rows are flushed as they complete; use `--resume --send` after an
interruption with the same database and selection options. A header-only CSV
from the previous Jev schema is upgraded automatically on resume. The API key
is required only for `--send`. See Defapi's [Jev API documentation](https://defapi.org/model-group/typesafe/jev?model=jev-1.13)
for the endpoint, request examples, and response schemas.

After reviewing the 25-skill pilot, submitting the full pinned sample requires
the explicit `--all --send` flags and a separate output directory:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_metrics --all --send --output-dir outputs/phase1/jev-defapi-full
```

## Additional exploratory Jev quality dimensions

The [quality-metrics command](../src/gitskills_quality/jev_quality_metrics.py)
uses the same pinned sample, representative text selection, Defapi endpoint,
and Jev model, with six additional exploratory rubrics: failure handling and
recovery, safety boundaries, state and repeatability, navigability, cohesion,
and modularity/composability. These score how appropriately each aspect is
addressed in the document; they do not establish technical correctness or
actual safety. Omission may be appropriate when a dimension is not relevant.
The six rubrics are candidates for team review, not approved or validated
quality measures.

The command defaults to a deterministic 25-hash local preflight. Use `--send`
to submit skill text to Defapi; use `--all --send` only after reviewing a pilot.
Output is kept separate from the original three-metric results, and resumable
runs require the same rubric version and selection:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_quality_metrics
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_quality_metrics --send
PYTHONPATH=src uv run --locked python -m gitskills_quality.jev_quality_metrics --all --send
```

The default output directory is
`outputs/phase1/jev-quality-pilot/`, containing
`jev_quality_metrics.csv` and `jev_quality_metrics_metadata.json`. As with the
original Jev pilot, review Defapi's data-handling terms before sending public
skill text; never submit private or confidential material.
