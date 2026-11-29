# Models

## The five roles

Every model ragcourt calls has a **role**. The role decides what the model is asked and what it is shown.

| Role | Does | Is shown | Default |
|---|---|---|---|
| `writer` | writes test questions and copies a quote that answers each; answers questions without documents (the closed-book check) | one passage of your documents at a time (two for a distractor); for the closed-book answer, the question alone | `gemma4` |
| `judge` | filters questions: valid, of their category, not answerable from memory ([judge](judge.md)) | a question, its quote, the closed-book answer, for a distractor the other passage | `gemma4` |
| `embedders` | turn chunks and questions into vectors; the candidates of step 1 of the search | your chunks, your questions, and (as a probe) the quotes of missed questions | `nomic-embed-text`, `embeddinggemma`, `mxbai-embed-large` |
| `reranker` | the chat model of the `llm` reranker: orders the top 20 candidates | a question and up to 20 chunks (each cut to 1,200 characters) | `gemma4` |
| `doctor` | describes your documents, recommends chunkers, may write one | samples of up to 8 documents, about 4,000 characters each | `gemma4` |

The defaults were chosen by measurement on an 8 GB GPU (design/history/0002): `gemma4` copied 19 of 20
quotes verbatim and scored 98% on the judge's self-test; the three embedders fit beside it in 8 GB.

## Seeing and changing them

```text
ragcourt models                                   # each role: model, chosen by, installed, size, self-test
ragcourt models set judge qwen3:4b                # writes ragcourt.toml; a new judge is self-tested at once
ragcourt models set embedders nomic-embed-text,bge-m3
ragcourt rank docs/ --judge qwen3:4b              # for one run only: --writer, --judge, --embedders
```

Precedence: a flag, then `ragcourt.toml`, then the default. `models set` keeps every comment and other
line of `ragcourt.toml`, and offers to pull a model Ollama does not have ([command line](cli.md#models)).
There is no flag for the reranker or doctor roles; set them in `ragcourt.toml` or with `models set`, or
name a model in the reranker's spec (`--rerankers "llm:model=qwen3:4b"`).

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)) as server:
    server.models["another-judge"] = 4096  # the fake Ollama now has this model
    assert main(["models", "set", "judge", "another-judge", "-q"]) == 0  # and it passed its self-test
    assert 'judge = "another-judge"' in (Path(folder) / "ragcourt.toml").read_text()
```

Changing the writer, the judge or a prompt means a new question set; changing the embedders, chunkers,
retrievers or rerankers does not.

## Model names

| Written as | Is | Example |
|---|---|---|
| an Ollama model name, with its tag | a model served by the local Ollama | `gemma4`, `qwen3:4b`, `qwen3-embedding:0.6b` |
| `endpoint:NAME/MODEL` | `MODEL` on the endpoint `[endpoints.NAME]` | `endpoint:openai/text-embedding-3-small` |
| an embedder stage spec (embedders only) | that stage with those parameters | `ollama:model=nomic-embed-text,query_prefix=,document_prefix=`, `st:model=BAAI/bge-small-en-v1.5` |

For an embedder, a name whose part before the first `:` is a registered embedder stage (`ollama`, `st`,
yours) is read as a stage spec; `endpoint:NAME/MODEL` (no `=`) is an endpoint model, short for the
`endpoint` stage's spec `endpoint:model=endpoint:NAME/MODEL`; anything else is an Ollama model.

## Setup: what it recommends

`ragcourt setup` reads the machine's RAM and, through `nvidia-smi`, the largest NVIDIA GPU's memory:

| Machine | Writer, judge, reranker, doctor | Embedders |
|---|---|---|
| a GPU with 7 GB or more | `gemma4` | `nomic-embed-text`, `embeddinggemma`, `mxbai-embed-large` |
| no such GPU, 16 GB of RAM or more | `gemma4` (on the CPU, slowly) | the same |
| less | `qwen3:4b` (check its judge self-test) | the same |

Download sizes it shows (GB, measured): `gemma4` 6.6, `qwen3:4b` 2.5, `llama3.2:3b` 2.0,
`nomic-embed-text` 0.27, `embeddinggemma` 0.62, `mxbai-embed-large` 0.67, `bge-m3` 1.2, `all-minilm`
0.05, `qwen3-embedding:0.6b` 0.64; any other model's size is `unknown`. Nothing is downloaded without
your yes (or `--yes`).

The table is measured on one machine, and only measured models are recommended. `ragcourt stages --kind
model` lists many more models (embedders such as `bge-m3`, `qwen3-embedding:4b`, `snowflake-arctic-embed2`,
`granite-embedding`; cross-encoders; a ColBERT and a sparse encoder) with their licence and the download
size their model card gives; each is "supported" until it is smoke-tested on a real run. `bge-m3` joins
the default embedders only once a measurement shows it changes a winner or a blame; that has not been run
yet.

## Embedding models: limits, prefixes, counts

**One text per call.** Through Ollama each text is embedded in its own call, so the token count Ollama
reports (`prompt_eval_count`) is that text's own. This is what lets the audit measure sizes in the
model's own tokens.

**The input limit in force.** An embedding model reads at most so many tokens and silently ignores the
rest. Ollama reads less than some models advertise unless asked: `bge-m3` advertises 8,192 tokens and
reads 2,048 by default; `all-minilm` 512 and 256. ragcourt sets `num_ctx` and `num_batch` to the model's
context length and measures the limit in force with one over-long text, once per model version (kept in
`.ragcourt/cache/limits.json`). `size.over_limit` and `chunker.over_limit` use that measured limit. The
`ollama` stage's `limit` parameter sets it by hand instead (`ollama:model=bge-m3,limit=8192`).

**Prefixes.** Some models expect a marker before questions and another before passages. ragcourt adds
each model's documented ones:

| Model | Before a question | Before a passage |
|---|---|---|
| `nomic-embed-text` | `search_query: ` | `search_document: ` |
| `mxbai-embed-large`, `snowflake-arctic-embed` | `Represent this sentence for searching relevant passages: ` | none |
| `embeddinggemma` | `task: search result \| query: ` | `title: none \| text: ` |
| `qwen3-embedding` | `Instruct: Given a question, retrieve passages that answer it` and a line `Query: ` | none |
| `snowflake-arctic-embed2` | `query: ` | none |
| `nomic-embed-text-v2-moe` | `search_query: ` | `search_document: ` |
| `bge-large` | `Represent this sentence for searching relevant passages: ` | none |
| `bge-m3`, `granite-embedding`, `all-minilm`, `paraphrase-multilingual` | none | none |

Turn them off, or set your own, with the `ollama` stage: `ollama:model=nomic-embed-text,query_prefix=,
document_prefix=` (an empty value is no prefix). The prefixes are part of the cache identity, so both
variants can be measured side by side. The plan prints, for every candidate embedder, what it puts before
a question and before a chunk.

**Endpoint embedders** do not report per-text counts: their sizes are estimated (characters / 4) and their
limit is unknown, so `size.over_limit` is skipped for them, unless you name a tokenizer and the limit in
the `endpoint` stage's spec: `endpoint:model=endpoint:openai/text-embedding-3-small,tokenizer=tiktoken:cl100k_base,max_tokens=8191`
(extra `tokens`; [stages](stages.md#embedders)).

## Endpoints: models outside Ollama

Any OpenAI-compatible server (a hosted API, vLLM, llama.cpp, LM Studio, TEI) works once named in
`ragcourt.toml`:

```text
[endpoints.openai]
base_url = "https://api.openai.com/v1"
api_key_env = "OPENAI_API_KEY"             # the NAME of an environment variable, never the key

[models]
embedders = ["nomic-embed-text", "endpoint:openai/text-embedding-3-small"]
judge = "endpoint:openai/gpt-4o-mini"

[prices]
"endpoint:openai/text-embedding-3-small" = 0.02   # dollars per million tokens
```

| Used for | Route |
|---|---|
| chat (writer, judge, `llm` reranker, doctor) | `POST {base_url}/chat/completions` |
| embeddings | `POST {base_url}/embeddings`, 64 texts per call |
| the `endpoint` reranker | `POST {base_url}/rerank` (Jina and Cohere format: `{model, query, documents}` → `results[{index, relevance_score}]`) |

The key is read from the named variable when the endpoint is called, sent only in an `Authorization:
Bearer` header, never written to a file or a message. Use `https://` for any server not on your own
machine or network.

**Cost.** A run that uses an endpoint embedder shows an estimated cost (an upper bound, from characters /
4) before it starts. An endpoint model without a price in `[prices]` has an unknown cost, never zero;
`--budget-usd` refuses a run whose cost is over the budget or unknown. Local models cost nothing.

## In-process models

The `st` embedder, the `cross-encoder` and `colbert` rerankers, the `sparse` retriever and the
`chonkie.semantic` and `chonkie.neural` chunkers run a model in this Python process (extras `local`,
`colbert`), not through Ollama.

- **Asked before a download.** After the plan, `rank` lists each such model of the run (and the `st`
  model a `semantic` chunker names, and the tiktoken file `langchain.token` needs), its stage, and
  whether it is on this machine; a missing one shows `huggingface.co` and its size from the model card
  (or "size unknown"). It is downloaded only after you answer yes (or pass `--yes`), and only its id is
  sent: ragcourt turns off the hub's usage report and the sending of your Hugging Face login token
  (`HF_HUB_DISABLE_TELEMETRY`, `HF_HUB_DISABLE_IMPLICIT_TOKEN`, unless you set them). Answer no and nothing
  is run. Other commands never ask: such a stage stops with a message saying
  to agree in `rank`.
- **On the machine means no request.** A model found as a folder, or as a snapshot in the Hugging Face cache
  (`HF_HUB_CACHE`, `HF_HOME/hub`, else `~/.cache/huggingface/hub`), is read from its files with no request
  at all.
- **No code from the hub.** `trust_remote_code` is always off; a model that needs it (jina embeddings,
  nomic through `st`) is refused with the reason. Serve such a model yourself and name it through an
  endpoint, at your own risk.
- **Loaded once** per run, so a reranker called once per question does not load it again.
- **Prefixes.** `st` adds the documented prefixes of e5 (`query: ` / `passage: `), the English bge models
  else the model's own `query` and `document` prompts; `query_prefix` and
  `document_prefix` change them.

## Chat models in stages

`multi_query`, `hyde` (retrievers) and `llm_boundaries` (a chunker) call a chat model: the `writer` role's,
unless the spec names one (`hyde:model=qwen3:4b`). The plan lists each with its model, its prompt file and
what the model is shown. Their replies, and the `llm` reranker's, are kept in `.ragcourt/cache/chat/`:
the calls are at temperature 0 with the run's seed, so a kept reply is the reply, and a second identical
run asks nothing again.

## Rerankers

Ollama has no rerank route, so the local default is the `llm` reranker: the reranker role's chat model is
asked once per question to order the top 20 candidates (`top`). The `endpoint` reranker uses a `/rerank`
route: `--rerankers "endpoint:model=endpoint:local/bge-reranker"`. The `cross-encoder` reranker and the
`st` embedder run sentence-transformers in-process (extra `local`), and `colbert` runs PyLate (extra
`colbert`); see [in-process models](#in-process-models). Every reranker and its parameters are
in [stages](stages.md#rerankers).

## How ragcourt talks to a model

One client carries every model call; it is the only code in ragcourt that opens a connection.

| | |
|---|---|
| Ollama routes | `/api/tags` (installed models), `/api/show` (context length, digest), `/api/embed`, `/api/chat` (JSON output, thinking off), `/api/pull` (only `setup` and `models set`, after your yes) |
| Sampling | temperature 0 and the run's seed; a refused `llm` reranker call is tried once more at temperature 0.7 with the seed after the run's (seed + 1) |
| Time limit | 300 seconds per request (an hour for a model download) |
| Retries | timeouts, 429 and 5xx: three more tries after 1, 2 and 4 seconds; anything else stops with a message naming the address and status |
| Refused | redirects (so a key goes only to the address you configured), replies over 64 MB, addresses that are not `http://` or `https://` |
| Replies | `<think>` blocks are removed; a reply that should be JSON and is not is read as unreadable, never guessed |
| A long run | a call the server keeps refusing (after its retries) skips that one passage or keeps that question's retrieval order; five refused calls in a row stop the run, and `--resume` continues |
