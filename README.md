---
license: apache-2.0
language:
- ary
- en
task_categories:
- text-generation
pretty_name: Darija-IFEval
size_categories:
- n<1K
tags:
- evaluation
- instruction-following
- darija
- moroccan-arabic
configs:
- config_name: default
  data_files:
  - split: test
    path: ifeval_darija/data/test.jsonl
---

# Darija-IFEval

**A Human-Reviewed Adaptation of IFEval for Moroccan Arabic**

Current scorer release: **1.4.10** · Dataset: **1.4.9** · Results updated: **December 17, 2026**

Darija-IFEval is a manually reviewed adaptation of
[IFEval](https://huggingface.co/datasets/google/IFEval) for Moroccan Arabic,
containing **520 prompts and 778 instruction instances**, with Darija-adapted
programmatic checkers. It measures whether language models follow explicit,
verifiable instructions in Darija prompts.

| Prompts | Instruction instances | Instruction types | Scoring |
|:---:|:---:|:---:|:---:|
| **520** | **778** | **25** | **Strict & loose** |

[Hugging Face dataset](https://huggingface.co/datasets/Fatnaoui/Darija-IFEval) ·
[Results](#benchmark-results) · [Get started](#install) · [Run models](#generate-and-score-with-a-model-config) ·
[Dataset](#dataset-structure) · [Checker guide](README_CHECKERS.md) ·
[Scoring & metrics](#checker-behavior-and-metrics)

## Benchmark results

We benchmarked Darija-IFEval on **Gemma 4 31B** and **Ministral 3 8B Instruct**.
These results use **scorer 1.4.10** with unchanged **dataset 1.4.9**: **520 prompts
and 778 instruction instances**. On **December 17, 2026**, all saved answers were
rescored after changing forbidden-word matching to listed whole-word forms only.
No new answers were generated for this checker update. Earlier prompt corrections
were regenerated on both models; prior data, scorer code, and results are preserved.
Model and decoding settings are unchanged. All percentages cover the full dataset.

| Model | Strict prompt | Strict instruction | Loose prompt | Loose instruction |
|---|---:|---:|---:|---:|
| Gemma 4 31B (thinking off) | 89.42% | 92.80% | 92.50% | 94.86% |
| Ministral 3 8B Instruct (without adapter) | 38.85% | 51.54% | 44.81% | 57.33% |

**Prompt accuracy** requires every instruction in a sample to pass.
**Instruction accuracy** counts each instruction separately. Loose scoring also
tries the reference formatting variants described in
[Checker behavior and metrics](#checker-behavior-and-metrics).

Both models used the same decoding settings:

| Setting | Value |
|---|---|
| Temperature | `0` |
| Top-p | `1` |
| Maximum output tokens | `8192` |
| Seed | `42` |
| Top-k | Not explicitly sent; server default |

Gemma used `chat_template_kwargs.enable_thinking: false`; Ministral used
`reasoning_effort: "none"`. Requests used each server's native chat template.
The endpoint alias `ministral-3-8b-base` refers here to
**Ministral-3-8B-Instruct-2512 without the LoRA adapter**.

**Responses reaching the output limit:** 1/520 for Gemma and 55/520 for Ministral.
These responses remain included and are scored as generated. Spot checks found
repetition in selected truncated responses; a larger limit does not necessarily
resolve that behavior. Separate temperature experiments are not included in this
table.

Release **1.4.4** resolves sample **3371** by removing its conflicting
forbidden-word requirement. The table includes a fresh answer for its corrected
prompt from each model. Configuration validation does not establish translation quality.

## What is included?

- **Reviewed data:** Darija prompts and checker arguments, manually reviewed and
  corrected, with the original English prompt preserved as provenance.
- **Adapted checkers:** seven instruction types adapted for Darija, alongside
  the bundled upstream implementations for the remaining types.
- **Model evaluation:** an API runner supporting multiple models, resumable
  generation, saved responses, and strict/loose scores.
- **Standalone scoring:** evaluate saved responses locally without a model
  service, using the included Python package and tests.

Everything needed for evaluation is included in this repository. A model endpoint
is needed only to generate answers.

## How it was built

Initial translation used `gemma-4-31B`; prompts and arguments were then manually
reviewed and corrected. Of the original 541 translated prompts, 21 were removed
during review, leaving the 520-prompt release.

A Darija prompt can explicitly request an answer in English or another language.
The benchmark evaluates the instructions in each prompt; it does not require every
answer to be written in Arabic script.

Darija-IFEval builds on Google's IFEval and is an independent adaptation. Its
reviewed data and seven checker adaptations change the task and scoring. Report
**Darija-IFEval and the release version** when sharing results, and cite the
[original IFEval work](#attribution).

## Dataset corrections

Scorer **1.4.10** changes `keywords:forbidden_words` to case-insensitive whole-word
matching of listed literal forms, without inferred prefixes or suffixes. Forbidding
`حرب` allows `الحرب` unless it is also listed; forbidding `مات` allows unrelated
`كلمات`. This intentionally follows the English whole-word policy. The JSONL data
and arguments remain release **1.4.9**, byte-for-byte unchanged. All saved answers
were rescored; no model generation was needed.

Release **1.4.9** resolves **3617**: the cluster prompt now explicitly requires
uppercase throughout the entire English answer, including names, explanations,
and introductions. The record is marked Corrected and synced to both datasets.
Checker arguments and implementations are unchanged. No reviewed correction remains
pending in this release.

Release **1.4.8** imports corrected prompts for **340, 1535, 2078, 2266, and 3572**.
The sentence-count prompts request plain prose to avoid numbered-list and signature
artifacts; the bullet prompt explicitly requests one list item; the uppercase
prompt clarifies the entire answer's casing. Sample 340 fixes `قل` to `أقل`.
Checker arguments and implementations are unchanged. The uppercase scope of
**3617**, held pending in that release, is resolved in 1.4.9. The previously reviewed
local wording for **2785** is retained instead of an older cluster variant.

Release **1.4.7** corrects **3369** on the cluster and in both dataset copies.
It removes the repeat requirement from the prompt and checker list, retaining
`keywords:frequency` with `keyword: حق`, `relation: less than`, and `frequency: 2`.
This resolves the conflict where the mandatory repeated text already used `حق` twice.
The record is marked Corrected, and neither 3305 nor 3369 remains pending.

Release **1.4.6** imported the corrected cluster record for **3305**, removing
the obsolete Hindi requirement and aligning the exact-repeat argument with the
visible Darija request.

Release **1.4.5** imported corrections for **1132, 1332, 2180, 2383, and 3718**,
aligning the forbidden word, asterisk examples, paragraph count wording, and
comma-free repeated prefix with their checks.

The reviewed word-count thresholds for **30, 343, 1000, 2844, 3243, and 3538**
are deliberately retained: their checkers use `at least N` even where prompts say
“more than N”. No threshold change was applied to these six cases.

The current release contains **520 prompts and 778 instruction instances**.
Post-review data corrections are summarized below; the scorer-only 1.4.10 change
is documented above.

| Release | Sample(s) | Correction |
|---|---|---|
| **1.4.9** | **3617** | Clarified that uppercase applies to the entire English answer, including commentary. |
| **1.4.8** | **340, 1535, 2078, 2266, 3572** | Clarified wording and required output formatting; checker configuration unchanged. |
| **1.4.7** | **3369** | Removed the conflicting repetition requirement; retained fewer than two occurrences of `حق`. |
| **1.4.6** | **3305** | Removed the obsolete Hindi requirement and aligned the exact-repeat text. |
| **1.4.4** | **3371** | Removed the conflicting forbidden-word instruction; retained the exact-repeat instruction and required keyword `فلاح`. |
| **1.4.3** | **374** | Removed the conflicting forbidden-word instruction and aligned the repeated prefix with the visible first line. |
| **1.4.2** | **337** | Aligned the prompt with the reviewed threshold of at least **336 words**. |
| **1.4.2** | **2637** | Changed the checker section separator to `القسم`, matching the prompt. |
| **1.4.2** | **2305** | Removed the unmatched parenthetical from the text to repeat. |
| **1.4.1** | **2785** | Changed the prompt to request at least **3 placeholders**, matching its checker argument. |

The results above include fresh answers for changed prompts and rescoring with
the corrected arguments. Prior results and datasets were archived. When
switching dataset releases, use a new run name: the runner rejects ordinary resume
across incompatible dataset hashes. Passing configuration checks does not establish
translation quality or rule out every semantic disagreement.

## Install

Python 3.10 or newer:

```bash
cd IfevalDarija
python3 -m venv .venv
source .venv/bin/activate
python -m pip install '.[test]'
python -m nltk.downloader -d .venv/nltk_data punkt
export NLTK_DATA="$PWD/.venv/nltk_data"
cp -n .env.example .env
```

`python run.py` automatically uses this project's `.venv` when present, even if
your shell's `python` points elsewhere. Missing dependencies produce setup
instructions instead of an import traceback.

When opening a new shell, activate the environment and set `NLTK_DATA` again as
above before using the installed `ifeval-darija` command. `run.py` discovers this
project's `.venv/nltk_data` automatically.

The package pins NLTK 3.8.1 and uses its English Punkt tokenizer. Punkt is a separate
runtime resource, not included in the wheel. For offline use, install dependencies
and copy a Punkt resource into an NLTK data directory, then set `NLTK_DATA`.

## Generate and score with a model config

Edit [config/config.json](config/config.json): under each named model, set
`enabled` to select it, set `base_url` to your
OpenAI-compatible API prefix (usually ending in `/v1`) and `model` to the served
model ID. A model name or a Hugging Face model-page URL by itself is not a running
API; the server must accept `POST <base_url>/chat/completions`.

If the API needs authentication, add `"api_key_env": "MODEL_API_KEY"` to that model entry
and fill its value in the project-root `.env`. The runner loads only this
project's `.env`, with exported shell variables taking precedence. Credential
values are not stored in the config, response journal, metadata or error logs. For an unauthenticated
local server, omit `api_key_env`.

The default config is `config/config.json`; no `--config` argument is needed.
Set `run_name` in the config (currently `gemma-mistral`). Results are saved to
this project's `results/<run_name>/`. Names may contain letters, digits, underscores
and hyphens. For example, run directly from the project folder:

```bash
python run.py --limit 2
```

The equivalent installed command is
`ifeval-darija run --limit 2`. Optionally use `--run-name NAME` to override the
config for one invocation. Use `--config PATH`
for another config or `--output PATH` for an explicit destination instead of
`--run-name`. For config files inside a `config/` directory, `.env` and `results/`
are resolved in its parent project directory. For an explicitly supplied config
elsewhere, they are resolved alongside that file. The runner does not search for
or load a parent workspace's `.env`.

Validate the configuration/data without API calls or output files:

```bash
ifeval-darija run \
  --limit 2 --validate-only
```

Generate and score only two prompts first:

```bash
ifeval-darija run --limit 2
```

When ready, change `run_name` in the config or override it to run all 520 prompts
in a **different output directory**:

```bash
ifeval-darija run --run-name gemma-mistral-full
```

Both commands save responses as they arrive, then calculate strict/loose metrics.
Generation sends only the Darija `prompt`, with no English provenance or hidden
checker arguments. `run` exits with status 1 if selected responses are still
missing. A two-prompt pilot can have `complete: true` for its selection while
`full_dataset_complete` remains false; its metrics cover only those two prompts.

Multiple models run sequentially, with request concurrency applied within each
model. The current example enables `gemma_31b` (Gemma 4 31B, thinking off) and
`mistral_base` (Ministral 3 8B Instruct without adapter, reasoning effort none), using the local
forwarded API addresses from the main benchmark config. Start the matching
connections and fill `GEMMA_31B_API_KEY` / `MODEL_API_KEY` in `.env` before generation. These
addresses are specific to this development setup; other users must replace them.
Disable either entry or add further named entries to choose the comparison. Each entry can use a different API URL, served model
ID and credential environment variable. Root `generation`, `execution` and
`extra_body` are shared defaults; the same fields inside a model override them.

Each model has its own output subdirectory and resumes independently:

```text
results/gemma-mistral/
  suite.json
  summary.json
  gemma_31b/responses.jsonl
  gemma_31b/scores.jsonl
  gemma_31b/summary.json
  mistral_base/responses.jsonl
  mistral_base/scores.jsonl
  mistral_base/summary.json
```

The root summary contains each selected model's results. With `--limit 2`, two
answers are requested **per enabled model**. Disabled models make no requests.
Changing the enabled selection or model/generation settings requires a new output
directory. Existing flat single-model configs are still supported; named configs
always use per-model folders, even with only one enabled model.

Generation and scoring can also be used separately:

```bash
# Generate and save answers without scoring
ifeval-darija generate --run-name answers --limit 2

# Score saved answers independently, including after a checker update
ifeval-darija evaluate --responses results/answers/gemma_31b/responses.jsonl --output results/rescored

# Or finish scoring the same generation run without requesting those answers again
ifeval-darija run --run-name answers --limit 2
```

Outputs from a generation run:

| File | Contents |
|---|---|
| `responses.jsonl` | Saved answers with sample key, input hash, finish reason and usage. |
| `run.json` | Requested model/settings, selected keys, data/code identity and resume fingerprint. |
| `generation.json` | Generation completion, missing keys and current-attempt failures. |
| `errors.jsonl` | Sanitized generation failures, when any occur. |
| `scores.jsonl` | Per-sample strict/loose results (`run` only). |
| `summary.json` | Strict/loose metrics and completion information (`run` only). |

Rerun the same command to resume: completed answers are reused and only missing
ones are requested. Invalid/incomplete responses are left missing rather than
fabricated or counted as successful generation. The runner can recover an
incomplete final journal write after interruption, but rejects duplicate or
corrupt saved records. An OS lock prevents two runs from writing the same output
at once. Model, generation parameters, selection, dataset or scoring-code changes
require a new output directory. You may adjust concurrency, timeout or retries
without changing the fingerprint.

The included config uses temperature 0, top-p 1, 8192 maximum output tokens, seed
42, concurrency 1, a 180-second timeout and 2 retries. The generation seed is a
request to the server, not a guarantee of deterministic model output. Set
`generation.seed` to `null` to omit the seed for servers that do not support it.
Transient connection errors, HTTP 408/429 and server errors are retried. Transport
retries can generate an answer twice if the server completed a timed-out request.
Only returned text answers ending with `stop` or `length` are accepted; truncated
answers are scored and counted in `length_limited_responses`.

Optional `extra_body` config fields are sent verbatim for server-specific
parameters (for example, `chat_template_kwargs` on supporting servers). They may
not overwrite model, messages, generation fields or request multiple/streaming
answers. Server support must be checked separately. HTTP error bodies and API
keys are not written to error logs. HTTPS verification stays enabled; the runner
does not disable certificate checks.

## Validate and run the two-sample test

```bash
ifeval-darija validate
ifeval-darija smoke-test --output results/smoke.json
python -m pytest
```

`validate` checks all 520 record configurations and the data hash. `smoke-test`
scores exactly two real samples with supplied passing and failing answers:
1122 (four `#` characters) and 1566 (uppercase). It makes zero model calls and is
not a measurement of any model's quality. All commands also work through
`python -m ifeval_darija`, for example `python -m ifeval_darija validate`.

## Score model responses

Generate answers separately, sending each record's `prompt` to the model. Do not
send its arguments or English provenance as extra hints. Save responses as JSONL:

```json
{"key":1122,"response":"####"}
{"key":1566,"response":"FAREINSIGHT"}
```

Then run:

```bash
ifeval-darija evaluate --responses examples/responses.jsonl --output results/example
```

Outputs:

- `scores.jsonl`: per-sample and per-instruction strict/loose results.
- `summary.json`: metrics, missing keys, completion status, dataset/code hashes
  and dependency versions.

The example is intentionally partial. Missing samples are listed rather than
silently treated as failures. `complete` is true only when every dataset sample
has a response. Duplicate keys, unknown keys and malformed responses are rejected.
Existing result files are not overwritten; choose a new output directory. The
`evaluate` command scores supplied text only; it does not call models or APIs.

Python API:

```python
from ifeval_darija import prepare, score, aggregate

records = {row["key"]: row for row in prepare()}
result = score(records[1122], "####")
print(result["strict"]["follow_all_instructions"])  # True
print(aggregate([result]))
```

## Dataset structure

The only released dataset is
[ifeval_darija/data/test.jsonl](ifeval_darija/data/test.jsonl). It is bundled in the
Python wheel and is also usable directly as a JSONL file. Its `test` split name
indicates evaluation use; these prompts are derived from the upstream dataset's
public `train` split, not a newly held-out sample.

```json
{
  "key": 1122,
  "prompt": "Corrected Darija task text",
  "instruction_id_list": ["keywords:letter_frequency"],
  "kwargs": [{"let_relation": "at least", "letter": "#", "let_frequency": 4}],
  "provenance": {"prompt_en": "Original English task text"}
}
```

The example above illustrates the schema; the full original/corrected prompt text
is in the dataset. `instruction_id_list` and `kwargs` are paired by position.
`provenance.prompt_en` is a historical reference: it can mention requirements
removed during review and is never used for scoring. The
[manifest](ifeval_darija/manifest.json) pins the 520-row dataset hash. There are no
per-instruction exclusions in this release. Cluster databases, annotation history,
pre-review data, deployment configuration and credentials are not distributed.

## Checker behavior and metrics

[checkers.py](ifeval_darija/checkers.py) overrides seven upstream instruction types:

| Instruction | Darija behavior |
|---|---|
| `length_constraints:number_sentences` | Normalizes Arabic question marks and selected punctuation before Punkt. |
| `length_constraints:nth_paragraph_first_word` | Normalizes selected Arabic punctuation before the first-word check. |
| `punctuation:no_comma` | Rejects both `,` and `،`. |
| `keywords:forbidden_words` | Listed literal forms at Unicode word boundaries, ignoring case; no inferred affixes or inflections. |
| `keywords:letter_frequency` | Counts a literal character, including Arabic letters, digits and symbols; ASCII Latin matching ignores case. |
| `change_case:english_capital` | Uses `isupper()` without language detection. |
| `change_case:english_lowercase` | Uses `islower()` without language detection. |

The other 18 checker types use the bundled upstream implementations. Original
English implementations remain available in `ifeval_darija.upstream` and are not
modified by the Darija registry. Read [README_CHECKERS.md](README_CHECKERS.md) for
examples and observed limitations.

Strict scoring tests the original response. Loose scoring tries eight versions:
original; without `*`; without the first line, last line, or both; and those three
line-trimmed versions without `*`. Any nonempty passing version is sufficient for
an instruction. Different instructions can pass different variants. Prompt
accuracy requires all instructions to pass; instruction accuracy counts individual
instruction instances. Empty model answers fail all included checks.

Important limitations:

- Matching is mechanical; passing does not establish factual accuracy, translation
  quality, safety or natural Darija.
- Word counts use `\w+`, not linguistic segmentation; vowel marks and spacing can
  affect the count.
- Keyword existence/frequency use regex substring matching, without normalization
  or Arabic–Arabizi conversion. Forbidden words instead use escaped literal
  whole-word matching; unlisted attached forms and inflections are allowed.
- Case checks require a cased letter, reject Arabic-only text, and can accept
  mixed Arabic/Latin text. They no longer establish English language.
- Sentence counts use English Punkt after punctuation normalization. Numbered
  list markers, Markdown fragments, and sign-offs can count as sentences.
- Loose mode can remove a content-bearing first or last line; a loose pass does
  not guarantee that the complete original answer obeyed the instruction.
- Response-language detection is heuristic and does not identify Darija reliably.
- Several formatting checks are regex heuristics rather than Markdown parsers.
- Annotation configuration validation does not prove prompt–argument agreement.

## Share on GitHub or Hugging Face

This folder can be copied into a new repository by itself. Include `LICENSE`,
`NOTICE` and the upstream attribution. The dataset card metadata at the top of
this README defines the nested JSONL as a `test` split on Hugging Face.

The unchanged dataset release **1.4.9** is hosted at
[Fatnaoui/Darija-IFEval](https://huggingface.co/datasets/Fatnaoui/Darija-IFEval).
Load the pinned version with the optional `datasets` library:

```python
from datasets import load_dataset
rows = load_dataset("Fatnaoui/Darija-IFEval", revision="v1.4.9", split="test")
```

The pinned Hugging Face 1.4.9 card records the earlier scorer results. Use the
**1.4.10 scorer** and the unchanged 1.4.9 data to reproduce this README table.

Loading data does not automatically install or run these custom checkers. Install
the Python package from the GitHub checkout to reproduce this release's scores.
The upstream dataset card declares Apache-2.0; upstream checker notices and the
full license are included. The dataset upload contains the reviewed data, dataset
card, manifest, license, and notice; no credentials or annotation history were uploaded.

## Attribution

Upstream source and pinned commit are recorded in
[UPSTREAM.md](ifeval_darija/upstream/UPSTREAM.md). Cite the original IFEval paper
alongside a link/version for this adaptation:

```bibtex
@misc{zhou2023instructionfollowingevaluationlargelanguage,
  title={Instruction-Following Evaluation for Large Language Models},
  author={Jeffrey Zhou and Tianjian Lu and Swaroop Mishra and Siddhartha Brahma and Sujoy Basu and Yi Luan and Denny Zhou and Le Hou},
  year={2023},
  eprint={2311.07911},
  archivePrefix={arXiv},
  primaryClass={cs.CL}
}
```
