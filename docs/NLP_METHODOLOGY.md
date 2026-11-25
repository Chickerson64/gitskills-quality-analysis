# Issue 7 · Stage B methodology

Human review changed the pilot to compare traditional measurements, local Laya and hosted Jev. The team request authorizes baseline and local feasibility runs. Human annotation is no longer proposed. These are candidate indicators. Agreement, consistency and controlled sensitivity cannot establish accuracy or construct validity. The preserved Stage A assessment below explains candidate selection and the abandoned human validation design.

## Pilot protocol

- Draw up to 48 distinct representative blob hashes with seed 7, four per cell across three body-length bands and two binary Markdown cues for list and fence presence. Use sample hashes end to end. A cue is a sampling heuristic. Keep ineligible selections in the denominator. Synthetic examples are separate and bypass the short-text language screen.
- Use the same normalized Markdown and three rubric choices (0–2) for both models. Preserve headings, list structure and inline technical evidence, with prose used separately for the English screen and Flesch. Do not execute, render, or fetch content. Missing eligibility or overlength blocks are explicit. Report Flesch as surface difficulty and cue rates as observable textual properties.
- Chunk whole blocks to a 120-word target. Evaluate at most the first, middle and last eligible chunks per document. Record omissions and model-specific input rejects. Use the exact same chunk string and rubric where both accept it. Average ordinal encodings by serialized chunk word counts for descriptive summaries of scored chunks only. They do not represent complete-document or calibrated scores.
- Repeat each scheduled call twice with separate cache keys. Keep synthetic perturbation deltas, ordinal score frequencies, and paired exact agreement by model and repeat. Report matched denominators, failure categories, and timings. Interpret repeated agreement alongside shared text and prompt effects. Review baseline length and eligibility differences before any expanded run.

### Baseline definitions

- Flesch is `206.835 - 1.015 × words/sentences - 84.6 × syllables/word` on complete prose spans only. Report the counts, both ratios, and the count of out-of-dictionary words estimated by a vowel heuristic. CMUdict pronunciations supply the primary syllable counts. Eligibility requires at least 100 words and three complete sentences, with looser floors for the four synthetic checks.
- Ambiguity is a lexical hit count and rate per 100 prose words. An action unit is a block beginning with a verb from the fixed rule list. The target cue checks for an apparent argument in that block. Separate specificity rates count action blocks with a condition, inline code or named detail, number with unit, or output cue. These are pattern matches, and their denominator is detected action blocks. Zero detected blocks makes the rates unavailable.
- Compare beginning and ending prose samples for language eligibility. Keep the heuristic status and detector scores. Each document record includes eligibility, baseline missingness, scheduled chunk hashes, and oversize line ranges. Review the code and baseline output before interpreting these measurements.

## Execution

```sh
uv sync --locked --python 3.13
PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_pilot
```

Use `--laya` in an environment with the optional runtime. The local model is the Apache-2.0 English Laya checkpoint rooted at `convaiinnovations/laya`, revision `fe2b7719c095b82cdb2bfeedefc1fee30e506c21`. It uses ModernBERT-large (421M), with 512 joint context tokens and a smaller state budget. A direct English checkpoint avoids routing across different models. The multilingual and typed-decision checkpoints have different context limits and training. [Pinned model card](https://huggingface.co/convaiinnovations/laya/blob/fe2b7719c095b82cdb2bfeedefc1fee30e506c21/README.md)

Jev is pinned to `jev-1.14.0` and uses the typed choice API. Standard limits are 64k input tokens per request and 32k per question including state. The posted price is USD 0.042 per million input tokens. Create an account in the TypeSafe console, review billing and data settings, create an API key, and provide it via the environment. Vendor guidance says processing is in the US, customer inputs and outputs are excluded from training, and standard retention has no published fixed duration. Vendor help describes optional zero data retention. The team must confirm enrollment, handling of mined content, and spending before live execution. Use the dry estimate as a byte-based planning proxy. Provider tokenization and billing control charges. [Models](https://docs.typesafe.ai/models) · [Pricing](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost) · [Data handling](https://help.typesafe.ai/articles/5974925716) · [DPA](https://typesafe.ai/legal/data-processing)

### Optional Laya environment

On arm64 macOS with Python 3.13, set up the base project first and then create an isolated environment. The extra packages below pin the versions used for core inference. Store the model and artifacts outside version control.

```sh
uv venv outputs/issue7/laya-env --python 3.13
uv pip install --python outputs/issue7/laya-env/bin/python \
  'laya==0.3.13' 'torch==2.15.0' 'transformers==5.24.1' \
  'huggingface-hub==2.4.0' 'tokenizers==0.23.3' 'safetensors==0.8.0'
export HF_HOME="$PWD/outputs/issue7/hf-cache"
PYTHONPATH=src outputs/issue7/laya-env/bin/python - <<'PYTHON'
from huggingface_hub import snapshot_download
from gitskills_quality.nlp_models import LAYA_FILES, LAYA_REPO, LAYA_REVISION

snapshot_download(LAYA_REPO, revision=LAYA_REVISION, allow_patterns=LAYA_FILES)
PYTHON
HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 OMP_NUM_THREADS=4 \
  PYTHONPATH="src:$PWD/.venv/lib/python3.13/site-packages" \
  outputs/issue7/laya-env/bin/python -m gitskills_quality.nlp_pilot \
  --laya --output outputs/issue7/laya.json
```

Use a new `--cache` directory to collect fresh repeated calls. The model cache contains pinned public weights. The response cache holds ordinal choices keyed by model configuration, rubric, input digest, and repeat, with no raw skill content.

### Hosted Jev procedure after approval

Set `TYPESAFE_API_KEY` through your local environment or secret manager and set `GITSKILLS_JEV_APPROVED=1` only after the team confirms the approved dataset subset, vendor settings and budget. Run the pilot with `--jev --jev-usd-limit <approved-limit>` and optionally `--laya` in the isolated environment. Keep the published data-handling and contract conditions with that approval record. Review the acceptable use policy for mined code and the customer agreement's restrictions on distillation and competing development. Billing estimates include a retry reserve for live calls and are planning figures. [TypeSafe console](https://console.typesafe.ai/) · [Customer agreement](https://typesafe.ai/legal/mca) · [Acceptable use policy](https://typesafe.ai/legal/acceptable-use-policy)

## Stage A record

### Original proposal (superseded)

Measure three constructs separately in English skill bodies. Readability is the ease of reading the prose for a developer familiar with common tooling. Clarity is whether that reader can recover the intended action, references, and applicable branches. Specificity is whether the text supplies the details needed to carry out or verify the action. Correctness and agent execution would require separate evidence. Copy counts and edits are downstream association outcomes, never supervision for these measures. [Issue #7](https://github.com/Chickerson64/gitskills-quality-analysis/issues/7) · [Phase 1 feasibility](METRIC_FEASIBILITY.md)

### Input evidence

Phase 1 found 13,000 verified distinct contents, a median of 117 physical lines, 10,935 provisional English assignments and 897 unclassified documents. Stage A inspected structural and language cues on 12 deterministic representative blobs, four per stored body-length band. Eleven had Markdown headings, eleven had lists, nine had fence-like lines, ten had inline backticks, and ten contained conditional cue words. Eight matched an action-verb cue at the start of a line or list item. One contained characters from the non-Latin script ranges checked. These are inspection cues from a small purposive design, with language assignments and parse validity still requiring human review. [Phase 1 exploration](EXPLORATION.md) · [Inspection record](EXPERIMENT_LOG.md)

### Candidate comparison

| Candidate | Verified capability and fit for this project |
| --- | --- |
| Flesch Reading Ease and raw length baselines | English surface reading difficulty from words per sentence and syllables per word. Original empirical formula for general English reading material. Published coefficients, zero weights to download, CPU, no model context limit. Calculate whole-body totals after extraction and retain both components. Jargon, fragments, and short texts can distort the result. Compare with human readability and with word count alone. [Flesch 1948](https://pubmed.ncbi.nlm.nih.gov/18867058/) |
| Deterministic clarity and specificity cues | Clarity candidates are ambiguity flags per 100 prose words and the share of action units with an expressed action and target. Specificity candidates are separate action-unit rates for explicit conditions, named inputs or paths, constraints with values or units, and observable output cues. No training data or weights, local CPU, no fixed model limit. Pin the rules with the project and validate cue precision and recall on independently marked spans. Negation, resolved references, jargon, and deliberate optionality can mislead rules. More detail can be irrelevant. Compare each feature to human scores and length/code-density controls before interpreting it. [Requirements smells study](https://arxiv.org/abs/1611.08847) · [Context-aware specificity annotation](https://aclanthology.org/L16-1620/) |
| spaCy English small, optional extractor | `en_core_web_sm` 3.8.0 provides POS and dependencies, about 12 MB, MIT model, lists OntoNotes 5, ClearNLP conversion and WordNet 3.0, with web written text as its documented genre. Local CPU with compatible spaCy 3.8.x. Use paragraph/list blocks under spaCy's configurable input limit and preserve source boundaries. It predicts linguistic annotations. Compare action/target extraction against rules and human evidence, especially for imperatives, fragments, and technical tokens. [Model card](https://spacy.io/models/en/#en_core_web_sm) · [Pinned release](https://github.com/explosion/spacy-models/releases/tag/en_core_web_sm-3.8.0) |
| CLEAR and transformer readability research | CLEAR is a CC BY-NC-SA 4.0 human-rated corpus of roughly 5,000 English educational excerpts. The corpus itself has no model size or input limit. Lee et al. evaluate linguistic features and RoBERTa hybrids on educational datasets. Their code documents fine-tuning and did not provide a ready neural checkpoint in the reviewed repository. This adds training and domain-transfer risk. Defer, even though a pretrained backbone alone can fit locally. [CLEAR study](https://pmc.ncbi.nlm.nih.gov/articles/PMC10027808/) · [Corpus](https://github.com/scrosseye/CLEAR-Corpus) · [Lee et al.](https://aclanthology.org/2021.emnlp-main.834/) · [Author code](https://github.com/yjang43/pushingonreadability_transformers) |
| Speciteller | Co-trained sentence-level specificity predictor using news data, lexical features and embeddings. Scores isolated sentences, so segment long docs and retain sentence coverage if ever piloted. Local inference is possible in principle. Author code includes a Python 2.7 entry point and points to a Python 3 port, with an external embedding archive of about 190 MB compressed. No explicit repository license or working upstream embedding download verified in this review. Defer due to packaging, licensing and news-to-instructions transfer. A technical-documentation preprint found that two specificity predictors gave different corpus orderings, reinforcing the need for skill-domain labels. [Paper](https://ojs.aaai.org/index.php/AAAI/article/download/9517/9376) · [Author repository](https://github.com/jjessyli/speciteller) · [Technical documentation preprint](https://arxiv.org/html/2610.01046v1#S6) |
| TypeSafe Jev | General-purpose hosted typed choice, score and decision API. Vendor documents RLCD training but the corpus, parameter count, local weights and model license were not verified. Jev 1.14 documents 64k tokens per request and 32k per question by default, including state and question content. Optional 262k mode carries vendor-reported accuracy loss. Paid input tokens and hosted-only access in public docs make it unsuitable for the local pilot. Its score range is an API format, with skill-domain validity unestablished. [TypeSafe model reference](https://docs.typesafe.ai/models) |
| Laya, likely intended by “Layla” | The team proposal uses that spelling and gives no model URL. The closest matching classifier is Laya from ConvAI Innovations, paired explicitly with Jev in its documentation. The separate Layla app runs chat LLMs. Confirm the intended checkpoint with the team. Laya's Apache-2.0 English checkpoint is a non-autoregressive typed-decision model based on ModernBERT-large, 421M parameters, 512 total tokens with about 320 for state at default settings. The card describes RLCD post-training and guardrail/email workflows. Exact exposure to skill instructions and validation on these constructs are unknown. The vendor reports frozen English accuracy of 0.362 versus a 0.461 majority baseline on its typed-decisions benchmark. Its 0.766 result used benchmark fine-tuning. The card also reports overconfidence and weak ordinal scoring. Local CPU is documented. FP32 parameters alone are about 1.6 GiB, with runtime overhead and throughput unmeasured. [Pinned Laya card](https://huggingface.co/convaiinnovations/laya/blob/fe2b7719c095b82cdb2bfeedefc1fee30e506c21/README.md) · [Layla app documentation](https://help.layla-network.ai/getting-started/) |

**Recommendation.** Use Flesch plus its components and the separate cue rates as the primary pilot. Keep spaCy optional if it improves extraction on reviewed units. For the deadline fallback, retain Flesch and raw counts as descriptive measures and report clarity and specificity from the human pilot only if automated cue validity is weak. If time and approval permit, compare a frozen Laya checkpoint on the held-out clarity and specificity action units. Use one rubric question per construct and fixed ordinal choices with neutral IDs and a majority baseline, vary choice order and wording in a sensitivity check, and report coverage and disagreement. Keep complete sentences or neighboring list context within the verified token budget. Flag oversize units, quantify omitted content, and report unit-level results because averaging isolated chunks cannot recover document-level references. No candidate was run or benchmarked here.

### Proposed extraction and eligibility

1. Use one verified representative per blob. Preserve raw text locally and key derived units by hash and source line range. Strip a leading delimited front-matter block under explicit delimiter rules. Mark malformed or unclosed cases for audit. Analyze description separately for purpose and activation cues.
2. Pin `markdown-it-py` and a CommonMark token configuration with an explicit table policy. Use tokens without rendering, fetching resources, or running code. Preserve list hierarchy and section context. Exclude headings from sentence counts, retain link labels, drop destinations, and exclude raw HTML, tables and fenced/indented code from prose scoring. Track excluded block types. Keep inline code as typed evidence for specificity and test a prose-only variant. Audit missing action content when essential steps appear only in excluded blocks. [Parser documentation](https://markdown-it-py.readthedocs.io/en/latest/using.html)
3. Reuse the Phase 1 seeded language detector as a screen. Initially require 200 alphabetic characters and an English top score of at least 0.90. Compare first and last eligible spans of up to 2,000 characters on longer documents. Mark conflicting, mixed, short and uncertain documents for review and report exclusions. A detector score is not a calibrated probability. Candidate Flesch floor is 100 prose words and three complete sentences, with sensitivity to floor and list segmentation. Keep sentences separate from list fragments, and emit missing values with reasons when no eligible units exist.

### Human validation pilot

Use 6 calibration documents and 24 held-out documents, one per blob. Draw across predeclared length and code-density strata with a fixed seed, excluding obvious template families across splits. Audit borderline language cases separately, including those excluded by the screen. Three teammates independently read each selected document in a plain, non-executing view with heading, list and local instruction context. Before scoring, have a human enumerate action units from the document independently of the extractors, including fragments and implied actions. Select up to three in source order across the beginning, middle, and end using fixed positions. Retain known misses in the evaluation. Collect one body readability rating and separate ratings for each sampled action unit. Blind raters to repository, outcomes, and automated scores. Preserve meaningful technical references. Record evidence spans, unfamiliar domains, and N/A reasons.

| Rating | 0 | 1 | 2 |
| --- | --- | --- | --- |
| Readability | Frequent rereading needed to parse sentences | Occasional rereading | Prose easy to read on first pass |
| Clarity | Action, referent, or applicable branch cannot be resolved | Interpretation possible with reasonable inference | Intended action and relevant references/branches readily recoverable |
| Specificity | Essential operational details missing | Some useful details, with a consequential omission | Context supplies the details needed for the action, including relevant conditions or checks |

Freeze instructions after calibration. Compute ordinal Krippendorff's alpha per construct on the independent held-out ratings before adjudication, with document-cluster bootstrap intervals, rating distributions, usable counts and exact agreement. Flag undefined or unstable alpha and revise the design if agreement is weak. Compare whole-body Flesch with body readability ratings. Compare per-unit clarity and specificity flags with ratings on those same units, using the median of at least two usable ratings, Spearman correlation where defined, and document-cluster bootstrap intervals. Keep document-wide cue rates descriptive. Measure cue precision and recall conditional on sampled human action units. Separately audit action-unit detection on presampled full blocks, including blocks without actions, to capture both missed actions and false positives. Report paired comparisons to length and code-density baselines on shared eligible units, missingness, construct cross-correlations, and error examples without raw exports. Treat the tiny sample as directional evidence and avoid tuning thresholds from those held-out labels. [Hayes and Krippendorff](https://doi.org/10.1080/19312450709336664)

### Stage B gates

1. Confirm the intended Laya reference, target reader, English-only scope, rubric, sampling and acceptance thresholds with the team.
2. Implement versioned extraction with Markdown fixtures and an audited sample of boundaries and language decisions. Lock tokenizer, sentence segmentation and syllable counting rules.
3. Collect human ratings and check agreement. Run frozen baselines and cue extraction on the bounded pilot, adding spaCy or Laya only if justified. Record accuracy, missingness, runtime and peak memory for any optional local model.
4. Review results and exclusions before any broad scoring. Keep model training and proxy associations outside this stage.

## Stage B.1 · Rubric sensitivity

The follow-up uses 18 synthetic low/high pairs, three per category for readability, ambiguity, specificity, missing inputs, conditions and success criteria. Two pairs per category are for development and one is a frozen synthetic check. Both splits were authored in the same session and run with the same frozen schedule. They are design diagnostics, with future held-out cases to be authored independently after rubric selection. No human annotations or popularity data enter the design.

The runner compares the original descriptions on one question and on all three questions together, concrete descriptions on one question, reversed concrete option placement with semantic ranks restored, and concrete descriptions on normalized Markdown. In the normalization contrast, only states whose bytes actually changed count toward the comparison. Use chunk-level results to evaluate saturation before aggregation. Record the selected ordinal rank, three option probabilities and available confidence fields separately. The rank expectation uses weights 0, 1 and 2 and renormalizes rounded probabilities. Equal spacing is an analysis convention. Directional change is the diagnostic. Neither probability, confidence nor rank expectation is a calibrated quality measure.

Generate the exact matched request plan offline, including synthetic text, question payloads, hashes and the price proxy:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_sensitivity \
  --output outputs/issue7/sensitivity-plan.json
```

For Laya, use the offline environment documented above and replace the module and arguments with `gitskills_quality.nlp_sensitivity --model laya --output outputs/issue7/sensitivity-laya-final.json`. The synthetic-only runner uses the pinned CPU checkpoint and emits both split summaries and paired contrasts.

### Stage B.1 synthetic-only Jev pilot (completed)

The matched synthetic schedule estimates USD 0.01246 at the published rate, including a per-request overhead allowance. Proposed authorization is up to USD 0.10 for these exact 180 synthetic requests. The runner disables retries, uses metered inputs when provided, and applies a local planning limit before each request. The local process could not see the key exported in the user's terminal. After approval, use the exact command below in the authenticated terminal from the project root:

```sh
GITSKILLS_JEV_APPROVED=1 PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_sensitivity \
  --model jev --jev-usd-limit 0.10 --output outputs/issue7/sensitivity-jev.json
```

The provider excludes submitted inputs and outputs from training, processes requests in the US, publishes no fixed standard retention period, and offers optional zero data retention. Confirm the settings for the account before live calls. The dataset card covers metadata and aggregation under CC BY 4.0. Mined text retains its source-repository terms, and the sample's license metadata does not establish file-level transmission rights. Any later real-text Jev run requires separate approval for the exact licensed subset and relevant data-handling conditions. [Vendor data handling](https://help.typesafe.ai/articles/5974925716) · [Pricing](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost) · [Customer agreement](https://typesafe.ai/legal/mca) · [Dataset license](https://huggingface.co/datasets/mvaccargiu/gitskills#license)

### Matched Jev and Laya comparison

The authorized user-run synthetic Jev pilot is complete. The offline comparison verifies both artifacts against the frozen 180-case plan, recomputes summaries from case-level responses, checks input hashes and probability vectors, and writes a JSON summary and PNG/SVG figures.

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_comparison
```

The concrete rubric's results are shown as **development / frozen synthetic checks**. Choice changes use matched single-state denominators. Normalization only counts byte-changing inputs.

| Concrete-rubric comparison | Laya | Jev |
| --- | --- | --- |
| Pairs moving in expected direction, selected rating | 4/12 · 2/6 | 9/12 · 2/6 |
| Pairs moving in expected direction, probability-weighted rank | 8/12 · 3/6 | 12/12 · 6/6 |
| Median change, probability-weighted rank (0–2 scale) | +0.028 · −0.005 | +0.825 · +0.730 |
| Rating changed when option order was reversed | 8/24 · 4/12 | 5/24 · 1/12 |
| Rating changed when Markdown was normalized | 9/12 · 4/12 | 4/12 · 2/12 |
| Rating counts 0 / 1 / 2 | 6 / 13 / 5 · 0 / 8 / 4 | 15 / 5 / 4 · 9 / 1 / 2 |

Under the original single-question rubric, expected discrete changes were 3/12 and 1/6 for Laya, and 5/12 and 2/6 for Jev. Neither model changed its chosen rating when switching from the single original question to the joint original questions. Small probability changes can still occur without a choice change. The models agreed on concrete choices in 11/24 development cases and 3/12 frozen cases. Jev's probability-weighted rank moved in the intended direction in all pairs across all tested variants. Its concrete discrete choices left four of six frozen pairs tied and were concentrated in the lowest category. Laya produced some opposite-direction changes. The probability-weighted rank is descriptive and scale-dependent. Vendor confidence values are recorded as separate fields with model-specific meanings.

Recommend holding real-data scoring for both models. A short follow-up is justified for Jev using independently authored synthetic cases and one preselected rubric, with minimum directional and stability criteria specified before the run. Include targeted probes for unintended sensitivity to unrelated edits and for whether normalized text still preserves the information needed for the rating. Jev is the stronger candidate for a later small real-text feasibility pilot if it passes those checks and the exact input subset is cleared for transmission. Keep Laya as a local comparison for the current configuration. Full-dataset evaluation remains a separate decision.

## Stage B.2 · Frozen synthetic evaluation

Freeze before any Stage B.2 model outputs. Use the existing Stage B.1 concrete descriptions, the original question stem for each construct, fixed A/B/C ordering, and a single construct question per case. Use the authored text directly, with no Markdown transformations or per-case rubric changes. The probability-weighted rank is the normalized sum of 0, 1 and 2 times their corresponding probabilities. Missing or invalid probability vectors count as missing, and a construct needs full pair coverage to pass.

For each construct, require at least four of five directional pairs to improve by **0.10 rank units or more**, none to decline by more than 0.10, and at least two of three neutral pairs to stay within **±0.10**. Assess the discrete choice separately, with at least four of five directional increases, no decreases, and at least two of three neutral choices unchanged. These are screening thresholds for this small synthetic suite, not estimates of field performance. Report every pair and keep earlier rubric development results separate. Freeze these criteria before scoring and do not tune them on the new pairs.

Only independently authored synthetic inputs are eligible for the remote plan. The proposed maximum is USD 0.10, subject to a new explicit approval for this schedule.

The authoring subagent started without inherited conversation and was instructed to avoid repository files and prior results. It supplied 24 fresh pairs, with five directional and three neutral pairs per construct. The suite and rubric were frozen with plan SHA-256 `7c1fb5fbfc015188ba94d794715d8595a79d283ac0304b2cc803e5bec2218ca2` (canonical JSON of criteria and plan). The runner checks the digest before generating the plan or executing either model.

The frozen fixtures have some overlap between constructs. Two directional readability edits primarily change layout, one neutral readability edit shortens phrasing that a reader might find easier, and the original wording in one clarity pair already has a plausible interpretation that matches the rewrite. Preserve those cases and treat the directional assignments as test design assumptions. [Frozen synthetic suite](../src/gitskills_quality/nlp_b2_pairs.json)

From the project root, generate the plan offline with:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_final_synthetic \
  --output outputs/issue7/b2/plan.json
```

For Laya, use the existing isolated environment and offline settings with `-m gitskills_quality.nlp_final_synthetic --model laya --output outputs/issue7/b2/laya.json`. After explicit authorization for these 48 new synthetic requests, run Jev in the authenticated terminal:

```sh
GITSKILLS_JEV_B2_APPROVED=1 PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_final_synthetic \
  --model jev --jev-usd-limit 0.10 --output outputs/issue7/b2/jev.json
```

Then compare the saved artifacts offline:

```sh
PYTHONPATH=src uv run --locked python -m gitskills_quality.nlp_final_synthetic \
  --compare outputs/issue7/b2/laya.json outputs/issue7/b2/jev.json \
  --output outputs/issue7/b2/agreement.json
```

### Final Stage B.2 outcome

Both pinned models completed all 48 states and returned valid choices and probability vectors. The comparison used the same inputs, questions, option order and frozen gates. Each table cell reports directional improvements out of five and neutral passes out of three. Rank improvements require +0.10, rank neutral changes use ±0.10, and material declines separately disqualify a result.

| Construct | Laya weighted rank | Jev weighted rank | Laya discrete | Jev discrete |
| --- | --- | --- | --- | --- |
| Readability | 0/5 · 3/3 | 2/5 · 3/3 | 0/5 · 3/3 | 2/5 · 3/3 |
| Clarity | 2/5 · 2/3 | 3/5 · 1/3 | 2/5 · 2/3 | 0/5 · 2/3 |
| Specificity | 2/5 · 2/3 | 5/5 · 1/3 | 2/5 · 2/3 | **4/5 · 2/3 (pass)** |

Jev specificity's median directional shift was +0.570 on the weighted rank and +1 on the discrete scale. Two neutral specificity edits shifted the weighted rank by +0.35 and +0.15. Jev clarity had two material directional declines on the weighted rank. Laya specificity had one decline on each output and Laya readability had two discrete declines. Cross-model exact choice agreement was 8/16 for readability, 2/16 for clarity, and 4/16 for specificity. Median absolute rank gaps were 0.732, 0.779 and 0.487 respectively. These descriptive differences offer no calibration or real-world validity evidence.

Advance **only the pinned Jev discrete specificity indicator** as a candidate for a real-data feasibility pilot. Keep Jev weighted specificity exploratory because it missed the neutral gate. Exclude both models' readability and clarity indicators and Laya specificity from real-data scoring in this pilot. Retain local Flesch and explicit-detail cues as descriptive baselines. The synthetic evaluation is closed. Preserve the frozen rubric and continue only with the proposed feasibility work after approval.

### Proposed real-data feasibility plan

1. **Coverage.** Pre-screen 48 distinct representative blob hashes drawn with the existing seed and length/Markdown strata. Deduplicate by blob and avoid copy counts or popularity. In Stage B, 36/48 passed English eligibility and 24/48 had enough complete prose for Flesch. These are planning references. File-level licensing, eligible chunk coverage and completeness after exclusions are still unknown. Report each stage's denominator and exclusions. Target up to 20 cleared documents, with up to two complete, traceable chunks each, selected by a fixed source-order rule before scoring. Report results per chunk and by document coverage. Coverage describes the sampled text, with skipped and excluded spans explicit.
2. **Rights and handling.** For every candidate, review the source file at the matching blob and provenance revision, including applicable license, notices, and any nested terms. Keep a local record of attribution, license evidence, source lines and approved payload hashes. The dataset card's metadata and aggregation license does not supersede source-file terms. Exclude unclear permissions, embedded credentials or personal material, and content outside vendor terms. Confirm account retention settings and US processing implications with the team. Obtain explicit approval for the exact manifest and budget before sending it. [Dataset license](https://huggingface.co/datasets/mvaccargiu/gitskills#license) · [TypeSafe data handling](https://help.typesafe.ai/articles/5974925716) · [Customer terms](https://typesafe.ai/legal/mca)
3. **Charges and runtime.** Plan at most 40 serial, single-question calls with retries disabled. As a conservative sizing scenario, use at most 4,096 UTF-8 request bytes plus the existing 1,024-token allowance per call. At the posted rate of USD 0.042 per million tokens this is about USD 0.00860, subject to provider tokenization. Recompute the estimate on the cleared manifest and reconcile reported input tokens. Propose a USD 0.10 approval ceiling for that exact manifest. At the observed synthetic Jev median and p95, 40 serial calls imply roughly 5–7 s of call time if latency transfers. Allow additional time for larger inputs, network variation, local preprocessing, and manual rights review. [TypeSafe pricing](https://help.typesafe.ai/articles/5187202169-how-much-does-jev-cost)
4. **Outputs and decision.** Freeze the Stage B.2 specificity stem and A/B/C wording. Record eligible denominators, context omissions, output distribution, failure categories, call latency and metered cost. Compare coverage and ceiling/floor effects with local baseline distributions and review whether results warrant a later research design. Synthetic success, a useful distribution and model agreement are feasibility evidence only. Store derived records locally and retain source provenance separately.

## Issue 7 pause and resume

**Status: paused at the end of Stage B.2.** Stage A researched candidate methods. Stage B implemented preprocessing, local baselines and model adapters. Stages B.1 and B.2 completed synthetic comparisons. Jev discrete specificity passed the frozen gate. Jev weighted specificity failed neutral stability. Both models' readability and clarity and Laya specificity failed their gates. These are synthetic feasibility findings, and the probability-weighted ranks are uncalibrated.

The fixture design includes debatable expected directions, the frozen checks are small, and no human validation established construct validity. Real-data eligibility, source-file rights, transmission clearance, and coverage are unresolved. The Jev account's retention setting and actual billing ledger have not been verified in the research record.

To resume, review the [proposed real-data feasibility plan](#proposed-real-data-feasibility-plan) with the team. Confirm the frozen specificity question and sample design. Pre-screen locally, establish source-file license and attribution evidence, and prepare an exact manifest with payload hashes, exclusions, projected cost, and runtime. Confirm vendor handling and obtain explicit approval for that manifest and spend before transmission. Run the bounded pilot only after those decisions, then report coverage, missingness and score distributions. Keep Issue #7 open until the team reviews the results.

Shareable aggregate evidence is in [Stage B.1 summary](artifacts/issue7/stage-b1-summary.json), [Stage B.2 summary](artifacts/issue7/stage-b2-summary.json), and [agreement](artifacts/issue7/stage-b2-agreement.json). The Stage B.1 figures show [directional sensitivity](artifacts/issue7/directional-sensitivity.svg) and [rating stability](artifacts/issue7/rating-stability.svg). Detailed local outputs and input provenance remain in ignored `outputs/issue7/`. Generated results can be reconstructed from the recorded commands when the original inputs and authorized model outputs are available.
