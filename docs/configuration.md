# Configuration

ragcourt reads one optional settings file, `ragcourt.toml`, in the folder you run it from (or the file
`--config FILE` names). Every key is optional: a key that is not set has its default. A key ragcourt does
not know is an error that lists the keys it does know, so a typo never silently does nothing.

## Where a value comes from

For each value, the first of these that sets it wins:

1. a command-line flag (`--judge`, `--embedders`, `--k`, `--seed`, …), for that command only;
2. `ragcourt.toml`;
3. the built-in default.

The plan of every `rank` and the table of `ragcourt models` say which one applied to each model role
(`built-in default`, the `ragcourt.toml` path, or `command-line flag`).

## The whole file, with every default

```text
seed = 0
ollama_url = "http://localhost:11434"
# stages_dir = "ragcourt_stages"
# prompts_dir = "my_prompts"

[models]
writer = "gemma4"
judge = "gemma4"
embedders = ["nomic-embed-text", "embeddinggemma", "mxbai-embed-large"]
reranker = "gemma4"
doctor = "gemma4"

[questions]
per_category = 90
categories = ["paraphrase", "keyword", "exact_term", "distractor", "negation", "numeric"]
min_held_out = 30
window_chars = 2000
max_requests_per_question = 6

[search]
chunkers = ["recursive:size=512,overlap=64", "recursive:size=256,overlap=32", "sentence:size=256",
            "markdown:size=512,overlap=64", "fixed:size=256,overlap=32"]
retrievers = [
    "dense",
    "bm25",
    "hybrid",
    "hybrid:fusion=convex,alpha=0.5",
    "mmr:base=dense,lambda_mult=0.7",
]
rerankers = ["llm"]
metric = "recall_at_budget"
k = 5
depth = 50
budget_tokens = 400
resamples = 2000

[audit]
tiny_tokens = 20
near_duplicate_jaccard = 0.9
repeated_line_share = 0.3
boilerplate_share = 0.5

[budget]
# minutes = 60      (no default: no limit)
# usd = 2           (no default: no limit)

# [endpoints.NAME]
# base_url = "https://api.example.com/v1"
# api_key_env = "EXAMPLE_API_KEY"

# [prices]
# "endpoint:NAME/MODEL" = 0.02
```

`ragcourt setup` writes a shorter file: only `[models]`, each role under a comment saying what it does.

## Top-level keys

| Key | Type | Default | Means |
|---|---|---|---|
| `seed` | integer | `0` | the seed of every random choice (passages offered to the writer, the dev/held-out split, bootstrap draws, doctor's sample, model sampling; the `llm` reranker's one retry uses the seed + 1); `--seed` overrides it |
| `ollama_url` | string | `"http://localhost:11434"` | where Ollama answers; a trailing `/` is removed |
| `stages_dir` | string (a folder, relative to the project folder) | `ragcourt_stages`, used only when it exists | the folder of your own stages; a folder named here must exist; `--stages` overrides it |
| `prompts_dir` | string (a folder, relative to the project folder) | none | a folder of your own prompt files: `NAME.txt` replaces the bundled prompt `NAME` ([judge](judge.md#its-prompts)) |

## `[models]`

The model of each role ([models](models.md)). A value is a model name: an Ollama model (`gemma4`,
`qwen3-embedding:0.6b`), an endpoint model (`endpoint:NAME/MODEL`), or, for `embedders`, also an embedder
stage spec (`ollama:model=nomic-embed-text,query_prefix=,document_prefix=`, `fake`).

| Key | Type | Default | Role |
|---|---|---|---|
| `writer` | string | `"gemma4"` | writes the questions and their quotes |
| `judge` | string | `"gemma4"` | filters the questions, after passing its self-test |
| `embedders` | list of strings | `["nomic-embed-text", "embeddinggemma", "mxbai-embed-large"]` | the embedders compared in step 1 of the search; the first one also counts tokens for `audit` and is doctor's embedder |
| `reranker` | string | `"gemma4"` | the chat model of the `llm` reranker |
| `doctor` | string | `"gemma4"` | describes your documents and suggests (or writes) a chunker |

Any list in the file may also be written as one string of names separated by commas
(`embedders = "nomic-embed-text, bge-m3"`). That string is cut at every comma, so a spec with commas of
its own (`recursive:size=256,overlap=32`) must be written in a TOML list. A role given several models uses
the first, except `embedders`.

## `[questions]`

How many questions of which kinds ([questions](questions.md)).

| Key | Type | Default | Allowed | Means |
|---|---|---|---|---|
| `per_category` | integer | `90` | 0 or more | questions wanted per category (a third dev, two thirds held-out); `0` writes none: only your own questions are used and the writer and judge are not called |
| `categories` | list of strings | the six below | any of `paraphrase`, `keyword`, `exact_term`, `distractor`, `negation`, `numeric`; may be empty | the categories written, in this order |
| `min_held_out` | integer | `30` | 1 or more | a category with fewer held-out questions is "too few to rank": shown with its count, left out of the overall score |
| `window_chars` | integer | `2000` | 200 or more | the size, in characters, of the passages offered to the writer (cut at paragraph boundaries) |
| `max_requests_per_question` | integer | `6` | 1 or more | a category stops after `per_category × max_requests_per_question` drafts |

Changing `categories` or the writer, judge, seed or a prompt starts a new question set; changing
`per_category` extends or reuses the existing one ([files](files.md#questionsjsonl)).

## `[search]`

The candidates of the greedy search and how results are scored ([tutorial: ranking](../tutorial/16-ranking.md)).

| Key | Type | Default | Allowed | Means |
|---|---|---|---|---|
| `chunkers` | list of chunker specs | `recursive:size=512,overlap=64`, `recursive:size=256,overlap=32`, `sentence:size=256`, `markdown:size=512,overlap=64`, `fixed:size=256,overlap=32` | registered chunkers with their parameters | the chunkers of step 2; the first is the chunker of step 1; doctor's baselines |
| `retrievers` | list of retriever specs | `dense`, `bm25`, `hybrid`, `hybrid:fusion=convex,alpha=0.5`, `mmr:base=dense,lambda_mult=0.7` | registered retrievers | the retrievers of step 3 |
| `rerankers` | list of reranker specs | `llm` | registered rerankers | the rerankers of step 4; `none` is always compared as well |
| `metric` | string | `"recall_at_budget"` | a [metric](metrics.md) name | the metric every step chooses and ranks by |
| `k` | integer | `5` | 1 or more | how many chunks count as returned to the language model |
| `depth` | integer | `50` | k or more | how many chunks the retriever returns (and the reranker reorders) |
| `budget_tokens` | integer | `400` | 1 or more | the reference-token budget of `recall_at_budget` |
| `resamples` | integer | `2000` | 100 or more | bootstrap draws for every interval |

## `[audit]`

The thresholds of the audit checks ([audit checks](audit.md)). They also decide which chunks blame
counts as near-duplicates.

| Key | Type | Default | Means |
|---|---|---|---|
| `tiny_tokens` | integer | `20` | `size.tiny` flags a chunk with fewer tokens |
| `near_duplicate_jaccard` | number | `0.9` | `duplicate.near` flags a chunk whose word 5-gram Jaccard similarity with an earlier chunk reaches this |
| `repeated_line_share` | number | `0.3` | a line found in at least this share of the documents (and in two or more) is boilerplate |
| `boilerplate_share` | number | `0.5` | `boilerplate.repeated` flags a chunk at least this share of whose non-empty lines are boilerplate |

## `[budget]`

Limits a `rank` must stay under; the flags `--budget-minutes` and `--budget-usd` override them.

| Key | Type | Default | Means |
|---|---|---|---|
| `minutes` | number | none (no limit) | refuse a run estimated over this, and stop before a step that would pass it |
| `usd` | number | none (no limit) | refuse a run whose estimated cost is over this, or unknown |

Both must be above 0. The money budget covers embedding with endpoint models (local models cost nothing)
and is an upper bound (characters / 4 tokens).

## `[endpoints.NAME]`

An OpenAI-compatible server, named `NAME`; its models are then written `endpoint:NAME/MODEL`
([models](models.md#endpoints-models-outside-ollama)).

| Key | Type | Default | Means |
|---|---|---|---|
| `base_url` | string | required | the API's base address, for example `https://api.openai.com/v1`; a trailing `/` is removed |
| `api_key_env` | string | none (no key sent) | the **name** of the environment variable that holds the key; the key itself is never written in the file |

## `[prices]`

Dollars per million tokens, by model name: `"endpoint:openai/text-embedding-3-small" = 0.02` (it also
prices an `endpoint:model=endpoint:openai/text-embedding-3-small,…` embedder spec). An endpoint
model without a price has an unknown cost (never zero); with a money budget set, an unknown cost refuses
the run.

## Checked before anything runs

```python
import tempfile
from pathlib import Path

from ragcourt import ConfigError, load_config

with tempfile.TemporaryDirectory() as folder:
    project = Path(folder)
    (project / "ragcourt.toml").write_text('[search]\nk = 3\nchunkers = "markdown, fixed:size=128"\n')
    config = load_config(project)
    assert config.search.k == 3 and config.search.depth == 50  # unset keys keep their defaults
    assert config.search.chunkers == ("markdown", "fixed:size=128")  # a comma-separated string is a list
    assert config.role("judge").models == ("gemma4",)

    (project / "ragcourt.toml").write_text("[search]\ntop_k = 3\n")
    try:
        load_config(project)
    except ConfigError as error:
        message = str(error)
    assert "unknown setting top_k" in message and "budget_tokens" in message  # it lists the right keys
```

Types are checked when the file is read (a string where a number belongs is an error naming the key);
ranges, metric names, category names and stage specs are checked by `rank`, `questions` and `doctor`
before the plan is printed.

## Environment variables

ragcourt reads one kind of environment variable: the one each endpoint's `api_key_env` names, and only
when it calls that endpoint. A variable that is named but not set is an error before the call. Nothing
else in ragcourt's behaviour comes from the environment; there is no `RAGCOURT_…` setting.

The chunker a model wrote (`doctor`) runs with an environment holding only `PATH` (and `SYSTEMROOT` on
Windows), so it sees no key and no proxy setting.
