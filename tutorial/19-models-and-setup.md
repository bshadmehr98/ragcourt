# 19. Models, roles and setup

**What you will learn**

- the five jobs a model does in ragcourt, and the defaults;
- what `ragcourt setup` does on a new machine;
- how to see and change the model of each role, for good or for one run;
- how to use a model outside Ollama, and what it costs.

## The five roles

| Role | Does | Is shown | Default |
|---|---|---|---|
| `writer` | writes questions and copies a quote that answers each (chapter 14) | one passage at a time | `gemma4` |
| `judge` | filters questions, after passing its self-test (chapter 15) | a question, its quote, an answer | `gemma4` |
| `embedders` | the embedding models compared (chapter 5) | your chunks and questions | `nomic-embed-text`, `embeddinggemma`, `mxbai-embed-large` |
| `reranker` | the chat model of the `llm` reranker (chapter 8) | a question and 20 chunks | `gemma4` |
| `doctor` | describes your documents, suggests a chunker (chapter 23) | samples of your documents | `gemma4` |

The defaults were chosen by measurement on an 8 GB GPU: `gemma4` copied 19 of 20 quotes exactly and
scored 98% as a judge, and the three embedders fit beside it (chapter 26).

## Setup, once per machine

```text
ragcourt setup
```

1. Checks that Ollama answers. If not, it tells you how to install and start it.
2. Reads how much memory the machine has (RAM, and the GPU's through `nvidia-smi`) and recommends models
   that fit: `gemma4` with a GPU of 7 GB or more, or 16 GB of RAM (slowly, on the CPU); `qwen3:4b` below
   that. The three embedders always.
3. Shows each model's download size and **asks before downloading** (`--yes` skips the question).
4. Writes `ragcourt.toml`, with one line per role and a comment saying what each does (an existing file is
   left alone).
5. Runs the judge's self-test, case by case.

## Seeing and changing a role

```text
ragcourt models                                  # what each role uses now, and why
ragcourt models set judge qwen3:4b               # pulls it if you agree, then tests it
ragcourt models set embedders nomic-embed-text,bge-m3,qwen3-embedding:0.6b
ragcourt rank my_docs/ --judge qwen3:4b          # for one run only
```

`ragcourt models` prints a table: each role, its model, **where the choice came from** (built-in default,
`ragcourt.toml`, or a command-line flag), whether Ollama has it installed, its size, and the judge's
self-test score. `models set` writes `ragcourt.toml` keeping every comment, and refuses to name a model
that is not installed unless you agree to pull it.

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)) as server:
    server.models["another-judge"] = 4096  # the fake Ollama now has this model
    assert main(["models", "set", "judge", "another-judge", "-q"]) == 0
    assert 'judge = "another-judge"' in (Path(folder) / "ragcourt.toml").read_text()
```

The order is always: a command-line flag (for that run), then `ragcourt.toml`, then the built-in default.
Every plan prints which applied. Changing the writer, the judge or a prompt means a new question set;
changing the embedders or the chunkers does not.

## Any embedding model, any chat model

Any Ollama model works: write its name, tag included (`qwen3:4b`, `qwen3-embedding:0.6b`). For an
embedder you can also write the `ollama` stage with parameters, to change its prefixes or its limit:
`ollama:model=nomic-embed-text,query_prefix=,document_prefix=` (chapter 5).

## Models that run inside ragcourt

A few stages run their model in ragcourt's own process instead of through Ollama: the `st` embedder, the
`cross-encoder` and `colbert` rerankers, the `sparse` retriever and chonkie's `semantic` and `neural`
chunkers (`pip install 'ragcourt[local]'`, or `[colbert]`; both bring torch). Their models come from
huggingface.co, and ragcourt is careful about it:

- after the plan, `rank` lists each such model, whether it is already on your machine, and if not its size
  (from the model card, or "size unknown"), and asks before downloading it; only the model's name is sent;
- a model already on your machine is read from its files without any request;
- a model that needs its own code from the hub (`trust_remote_code`) is refused, with the reason;
- each model is loaded once per run.

## What has been tested: levels

`ragcourt stages` (chapter 20) lists every stage and many models with a **level**. *Supported* means it is
registered, documented and passes its contract test offline. *Smoke-tested* means it was also run once
for real on the owner's machine, with its date and whether on the GPU or the CPU only. *Measured* means a
recorded run ranked it, on that corpus only. The level says what was run, never which is better: on your
documents, only `rank` tells you that. The smoke runs are recorded in
`src/ragcourt/stages/smoke_runs.jsonl`; until they are made, the new stages are *supported*, and
`bge-m3` stays out of the default embedders until a measurement shows it changes a winner or a blame.

## Models outside Ollama: endpoints

Any OpenAI-compatible server (a hosted API, vLLM, llama.cpp, LM Studio) works once you name it in
`ragcourt.toml`:

```text
[endpoints.openai]
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"             # the NAME of an environment variable, never the key

[models]
embedders = ["nomic-embed-text", "endpoint:openai/text-embedding-3-small"]

[prices]
"endpoint:openai/text-embedding-3-small" = 0.02   # dollars per million tokens
```

Its models are then written `endpoint:NAME/MODEL`, in any role. The key is read from the environment
variable you name, sent only in a request header, and never written anywhere.

A run that costs money shows the estimated cost (an upper bound) before it starts and refuses to start
over `--budget-usd`. An endpoint without a price is "unknown", never zero; with a money budget set, an
unknown price refuses the run. Endpoint embedders do not report token counts, so their sizes are
estimated, unless you name a tokenizer (`endpoint:model=endpoint:openai/text-embedding-3-small,tokenizer=tiktoken:cl100k_base,max_tokens=8191`,
extra `tokens`). Everything about models is in [the models reference](../docs/models.md).

**Next:** [everyday use: commands, flags and ragcourt.toml](20-everyday-use.md).
