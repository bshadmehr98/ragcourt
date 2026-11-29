# 0007: Compare the stages most RAG developers use

## Status

`accepted` (accepted by the maintainer 2026-11-29, proposed the same day). Built on branch
`feat/more-stages` except the parts that need a real model (design §17 lists them). The owner's
answers are under "Open questions for the maintainer" below. Touches design §3.3, §7, §9.1, §9.4, §10.1, §10.2, §11.3, §16, §17 and §18, the
extras, and what the README may say about the stages.

## Context

ragcourt compares what it ships (design §7.3, §7.4): four native chunkers (`fixed`, `recursive`,
`sentence`, `markdown`) and five adapters (`chonkie.token`, `chonkie.sentence`, `chonkie.recursive`,
`langchain.recursive`, `langchain.markdown`); the embedders `ollama` (any Ollama model), `st` and
`endpoint`; the retrievers `dense`, `bm25` and `hybrid`; the rerankers `none`, `llm`, `cross-encoder` and
`endpoint`. Setup recommends three embedders and one chat model from a table of six embedders and four chat
models measured on 2026-11-22 (D-027, history/0002). The default search tries three embedders, five
chunker specs, three retrievers and the `llm` reranker; a default run on 1 to 7 MB of documents takes about
45 to 90 minutes with local models, most of it writing about 540 questions.

The owner's framing (2026-11-29): this is going to be a tool lots of developers use, so it should include
the different types of chunking and the different types of every step a pipeline can have. And the
project should be able to say it "has been tested against the top open-source embedders and the known
chunking approaches" without benchmarking every one of them now.

Reading the code for this record found four gaps that matter before anything is added:

1. **`st` and `cross-encoder` download without asking.** Both call sentence-transformers with a model id,
   which downloads it from huggingface.co on first use. That breaks "no model is downloaded without the
   user's yes" (AGENTS.md rule 6, design §11.3), the reason `chonkie.semantic` was left out (D-054).
2. **`st` ignores `as_query`.** Models such as e5 (`query: ` / `passage: `), Qwen3-Embedding (an
   instruction before queries) and EmbeddingGemma (task prompts) are measured without their documented
   prefixes in-process, while the `ollama` embedder applies them (D-042). An unfair comparison.
3. **`cross-encoder` loads its model once per question**, inside the scoring function. Correct, but on a
   540-question run it loads a model 540 times.
4. **§7.4 lists `chonkie.semantic`**, which D-054 left out and which is not registered.

## Problem

Widen what ragcourt can compare to the chunkers, embedders, retrievers, rerankers and chat models most RAG
developers actually use, and to the pipeline steps they add (query rewriting, small-to-big retrieval,
diversity, compression), while keeping:

- the default run feasible on a laptop (no more than about 15% longer than today);
- every number measured on the user's documents (AGENTS.md rule 3), so "supported" is never confused
  with "ranked";
- blame as code with exactly one cause per miss (§9.1), gold independent of chunking (§6), stages that
  never import each other (§3.1), nothing downloaded or called blindly (§10.3, §11);
- one file per stage, no new configuration language, no framework under the core.

## What "tested against" means (a guarantee)

Rule 3 forbids implying a ranking that was not measured. A stage listed by ragcourt has exactly one of
three levels, shown beside it in `docs/stages.md` and `ragcourt stages` (below):

| Level | What it means | How it is proven |
|---|---|---|
| **supported** | registered; documented with its extra, licence, download size and cost; its contract holds | the default suite (offline): the kind's contract test (chunks found in the source, one vector per text of the declared dimension with counts, one score per candidate, deterministic), its edge cases, and the missing-extra message. A model-backed stage runs on the scripted model or a fake library module; a library adapter runs on the real library, which the gate installs (D-053) |
| **smoke-tested** | supported, and run once for real with its real library or model | one marked test per stage in `tests/real/test_smoke_stages.py` (`real_model`, by hand): the stage loads, its output passes the same contract on the bundled corpus, and a `rank --quick` that includes it finishes. Each run is recorded in `design/history/0006-smoke-runs.md`: date, ragcourt commit, library version or model digest, machine, wall time, pass or fail. The record holds no score |
| **measured** | ranked on a named corpus with intervals | a recorded run, as the demo is (change 0003); only these runs may be quoted with numbers, and only for that corpus |

What the README may say, and nothing stronger: "ragcourt supports N chunkers, M embedding models, …;
every one is contract-tested in the default suite and smoke-tested against the real library or model
(dates in docs/stages.md). It does not tell you which is best in general: it measures them on your
documents." The words "tested against" mean smoke-tested, and the README says so where it uses them. A
stage whose smoke run is older than its extra's current lower bound, or failed, is shown as `supported`
only. The `release` skill re-runs the smoke suite before each release.

## Options

1. **Leave it as it is.** Any Ollama model and any sentence-transformers model can already be named, and a
   user can add any stage in one file. But the common steps (semantic chunking, small-to-big, HyDE,
   multi-query, MMR, modern cross-encoders) are each a file every user would write alone, the in-process
   adapters break the download rule, and the README cannot truthfully say what was tried.
2. **Everything in the default run.** The user's framing, read literally: every embedder, chunker,
   retriever and reranker below in every run. A default run would grow from about an hour to many hours
   (each embedder re-embeds the corpus; each query transform adds a chat call per question per
   pipeline), and many entries need gigabytes of downloads the user did not ask for.
3. **A fifth search step for query transformation** (and a sixth for compression), each with its own
   board. Rejected below: it multiplies runs and boards for steps that act inside retrieval.
4. **Tiers: a small default set chosen by measurement, the rest supported and smoke-tested, opt-in by
   name** (chosen). New pipeline steps join an existing kind wherever their output is still chunks of the
   source; steps that would change the text are deferred to their own record.

## Decision

Option 4.

### The admission test

A stage enters the built-ins when all of these hold:

- **Developers use it:** a default or documented option of a widely used library, or a model among the
  most pulled on Ollama or the strongest open models on MTEB retrieval in its size.
- **Its output is measurable as it is:** chunk texts found in the source (§4.2), a vector per text,
  scores over candidates. Anything that rewrites the text a quote must be found in is out (§18).
- **Open weights or open source, licence named:** a non-commercial licence (CC-BY-NC) is never a default
  and is shown in the plan (§10.3) when named.
- **No code the user has not seen runs:** models needing `trust_remote_code` are refused, with the reason
  (a model's own Python from the hub would run unshown, against rule 7).
- **One file, thin,** behind an extra imported only inside the function (the `add-stage` skill).

### Tiers

- **Default:** in the default search. Admitted only by a measurement that it is worth its time (D-027).
- **Tier 1:** opt-in by name; no new dependency, at most a model pull the user agrees to.
- **Tier 2:** opt-in; needs an extra (`local`, `colbert`, `llamaindex`) and usually torch.
- **Tier 3:** opt-in, expensive (a chat call per document window); built last.

The cost columns below are, unless marked measured, inferred: download sizes from the Ollama library and
model cards on 2026-11-29 (`setup` shows the real size before any pull), and speeds from history/0002's
measurements on an 8 GB laptop GPU. Throughput of every new entry is measured in its pull request.

### Embedders

All through the existing `ollama`, `st` or `endpoint` embedders: adding one is a row in the prefixes table
(`KNOWN_PREFIXES`, D-042), a row in setup's size table, a smoke test and a line in `docs/stages.md`. No new
stage file.

| Model | Via | Licence | Download | Input limit | Speed (chunks/s) | Tier | Why compare it |
|---|---|---|---|---|---|---|---|
| `nomic-embed-text` (v1.5) | ollama | Apache-2.0 | 0.27 GB | 2,048 | 107 (measured) | default (today) | the most pulled local embedder; fast |
| `embeddinggemma` | ollama | Gemma Terms | 0.62 GB | 2,048 | 51 (measured) | default (today) | Google's small embedder, task prompts |
| `mxbai-embed-large` | ollama | Apache-2.0 | 0.67 GB | 512 | 59 (measured) | default (today) | strong English; short limit shows `chunker.over_limit` |
| `bge-m3` | ollama | MIT | 1.2 GB | 8,192 | 44 (measured) | **default, if measurement agrees** | multilingual, long input; the common "safe" choice |
| `qwen3-embedding:0.6b` | ollama | Apache-2.0 | 0.64 GB | 32,768 | 8 (measured) | 1 | top of MTEB at its size; 6 times slower here |
| `qwen3-embedding:4b`, `:8b` | ollama | Apache-2.0 | 2.5 / 4.7 GB | 32,768 | not measured (slow) | 1 | MTEB's open leaders; for a GPU with room |
| `embeddinggemma-2` (`:270m`, `:570m`) | ollama | check (Gemma) | 0.3–1.0 GB | 8,192 | not measured | 1 | Gemma 4 based, released Oct 2026; prefixes to confirm |
| `snowflake-arctic-embed2` | ollama | Apache-2.0 | 1.2 GB | 8,192 | not measured | 1 | multilingual, strong retrieval |
| `snowflake-arctic-embed` (`:33m`–`:335m`) | ollama | Apache-2.0 | 0.07–0.67 GB | 512 | not measured | 1 | a size ladder in one family |
| `granite-embedding` (`:30m`, `:278m`) | ollama | Apache-2.0 | 0.06 / 0.56 GB | 512 | not measured | 1 | IBM; tiny English model, multilingual one |
| `nomic-embed-text-v2-moe` | ollama | Apache-2.0 | ~1 GB | 512 | not measured | 1 | multilingual mixture of experts |
| `all-minilm`, `bge-large`, `paraphrase-multilingual` | ollama | Apache-2.0 / MIT | 0.05–0.67 GB | 256–512 | 125 for all-minilm (measured) | 1 | the classic baselines |
| `intfloat/multilingual-e5-large-instruct`, `e5-base-v2` | st | MIT | 0.4–2.2 GB | 512 | not measured | 2 | the e5 family; needs its `query:`/`passage:` prefixes |
| `Alibaba-NLP/gte-modernbert-base` | st | Apache-2.0 | 0.6 GB | 8,192 | not measured | 2 | gte on ModernBERT |
| `BAAI/bge-small-en-v1.5`, `bge-base-en-v1.5` | st | MIT | 0.13 / 0.44 GB | 512 | not measured | 2 | small, CPU-friendly |
| `Snowflake/snowflake-arctic-embed-m-v2.0` | st | Apache-2.0 | 1.2 GB | 8,192 | not measured | 2 | the st form of arctic v2 |
| any OpenAI-compatible `/embeddings` (TEI, vLLM, Infinity, hosted) | endpoint | the user's | none | the user's | the user's | 1 | what users serve in production |

Not built in: `jina-embeddings-v3`/`v4` (CC-BY-NC and `trust_remote_code`), `nomic-embed-text` through
st (`trust_remote_code`; use Ollama), gated hub models such as `google/embeddinggemma-300m` through st (a
hub token; use Ollama). A user can still name any of them, at their own risk, through `endpoint`.

**Default embedders:** today's three plus `bge-m3`, only if its pull request measures that it adds a
different winner or a different blame on at least one of the two real corpora of history/0004 and the
bundled corpus; otherwise the default stays as it is. Its cost: one embedding of the default chunking and
the quote-alone probes, about 1 to 3 minutes on 1 to 7 MB (inferred from 44 chunks/s).

### Chat models (writer, judge, `llm` reranker, doctor)

Any Ollama or endpoint chat model can already be named for every role; the judge still has to pass its
self-test (§6.6). What changes is setup's table, which recommends only measured models (D-027). Each
candidate below is measured once by a marked test that records, per model: quotes found verbatim (of 20),
the judge self-test score, closed-book and judge seconds per question, whether `think: false` is honoured,
and peak memory. Setup then recommends by memory:

| Model (Ollama) | Download | Licence | Fits | Roles to measure |
|---|---|---|---|---|
| `gemma4` (`e4b`, today's default) | 6.6 GB | Gemma Terms | 8 GB GPU | all (measured: 19/20 verbatim) |
| `gemma4:e2b` | 4.6 GB | Gemma Terms | 6 GB GPU or 16 GB RAM | writer, judge |
| `gemma4:12b` | 7.7 GB | Gemma Terms | 12 GB GPU | all; doctor |
| `qwen3.5:4b`, `qwen3.5:9b` | 3.3 / 6.6 GB | check (Qwen) | 4–8 GB | all; thinking must be off |
| `qwen3:4b` (today's small fallback) | 2.5 GB | Apache-2.0 | 8 GB RAM | measured: 14/20; ignored `think: false` |
| `ministral-3:3b`, `ministral-3:8b` | 3.0 / 6.0 GB | check (Mistral) | 4–8 GB | writer, judge |
| `granite4:micro`, `granite4:3b-h` | 2.1 / 1.9 GB | check (IBM, Apache-2.0 expected) | CPU laptops | judge, `llm` reranker |
| `llama3.2:3b` | 2.0 GB | Llama 3.2 Community | CPU laptops | measured: 13/17; judge errors |
| `gpt-oss:20b` | 14 GB | Apache-2.0 | 16 GB GPU or 32 GB RAM | judge, doctor |

"check" means the licence was not shown where this record looked; its pull request names it from the model
card. A model that fails the judge self-test is listed as such, never recommended for that role.

### Chunkers

| Chunker | What it is | How | Extra | Cost | Tier | Blame |
|---|---|---|---|---|---|---|
| `fixed`, `recursive`, `sentence`, `markdown` | tokens; separators; whole sentences; headings | native (today) | — | ms | default (today, five specs) | §9.1 as now |
| `paragraph` | blank-line paragraphs packed to a size, never cut inside one | native, ~40 lines | — | ms | 1 | as now |
| `semantic` | sentences grouped while neighbours stay similar; cut where similarity drops below a percentile, packed to a maximum size | native, one file: `text_units` sentences, the injected `embed` (below) | — | one embedding per sentence, cached: about 2–12 min per model on 1–7 MB (inferred) | 1 | as now; the plan names its model |
| `chonkie.fast` | chonkie's byte-based fast splitter | adapter | `chonkie` | ms | 1, if its output maps to the source | as now |
| `langchain.character`, `langchain.token` | LangChain's plain and tiktoken splitters, as many projects use them | adapter | `langchain` (+ `tokens`) | ms | 1 | as now |
| `llamaindex.sentence`, `llamaindex.markdown` | LlamaIndex's `SentenceSplitter` and `MarkdownNodeParser`, so its users compare the splitter they run | adapter | new `llamaindex` (`llama-index-core`; size measured in its PR) | ms | 2 | as now |
| `chonkie.semantic`, `chonkie.neural` | chonkie's semantic and BERT-boundary chunkers | adapter, model loaded only with the download consent of PR 1 | `chonkie`, `local` | a model load; seconds to minutes | 2 | as now |
| `llm_boundaries` | a chat model picks cut points between numbered sentences of a window; the text is never rewritten | native, client injected; replies cached (below); prompt in `prompts/` | — | one chat call per ~2,000-token window: about 125–900 calls on 1–7 MB, 10 min to 2.5 h (inferred) | 3 | as now |

Rejected or deferred:

- **HTML-, PDF-page- and code-aware (AST) chunkers:** a chunker sees the loaded text (§4.1): HTML is
  already Markdown-shaped, so `markdown` is the HTML-heading chunker; PDF pages are joined by blank lines
  that cannot be told from paragraphs; source code files are not loaded at all. A code or page chunker
  comes with the loader change that makes it meaningful, in its own record.
- **Table chunkers that repeat the header** (`chonkie.table`): the repeated header is not contiguous in
  the source, so the chunk is not found (§4.2). Deferred with the record below.
- **Late chunking** (`chonkie.late`, Jina's method): needs per-token embeddings of the whole document,
  which Ollama does not return, and it fuses chunker and embedder into one step blame could not separate.
- **Proposition chunking** and any LLM rewriting of chunks: the chunk is no longer source text, so no
  quote can be found in it.
- **`chonkie.slumber`** (agentic chunking): it calls hosted models through chonkie's own client, not
  ragcourt's, so nothing would guarantee where documents go (rule 6). `llm_boundaries` is the same idea
  through the one client; doctor (§12) remains the way to let a model design a chunker.
- **NLTK and spaCy splitters:** they download data or a model on first use; `sentence` uses the reference
  sentence rules (D-043).
- **Contextual chunk headers** (heading path or an LLM-written context prepended before embedding, as in
  "contextual retrieval"): widely used and worth measuring, but the text embedded differs from the span
  scored, which §4.2 and the chunker signature do not allow. Proposed as the next record, 0008 ("the text
  embedded may differ from the span"), together with extractive compression.

### Retrievers, and the query-side steps

Query transformation, small-to-big retrieval and diversity all act inside retrieval and still return
chunks of the chunking, so they are **retrievers**: a wrapper names a base retriever
(`hyde:base=dense`) and is found through the registry with `stages.find`, as `hybrid` already finds
`dense` and `bm25`. One level only: a wrapper's base is never a wrapper. They compete in step 3 of the
search (§10.1), on the same chunker and embedder, on the retriever board.

| Retriever | What it is | How | Cost | Tier | Blame (§9.1) |
|---|---|---|---|---|---|
| `dense`, `bm25`, `hybrid` (RRF) | as today | native | ms | default (today) | as now |
| `hybrid:fusion=convex,alpha=0.5` | weighted sum of min–max-normalised dense and BM25 scores, beside RRF | a parameter of `hybrid` | ms | default (one more spec) | `retriever.fusion` |
| `mmr:base=dense,lambda=0.7` | maximal marginal relevance: the base list re-ordered against near-duplicate chunks | native wrapper, uses the chunk vectors | ms | default (one more spec) | new `ranking.diversified` |
| `parent_child:base=dense,child_size=128` | small-to-big: children of each chunk are embedded and searched; a chunk scores as its best child; the chunk is returned. With `child=sentence` it is sentence-window retrieval aligned to chunks | native wrapper, the injected `embed` | one more embedding pass (children), minutes | 1 | new `retriever.child_split`; `chunker.over_limit` is computed on children |
| `multi_query:base=dense,n=3` | a chat model writes `n` rewordings; each is searched; lists fused by RRF | native wrapper, client injected, prompt `prompts/multi_query.txt`, replies cached | one chat call per question (about 540 × 1–3 s, 10–30 min once; free on later runs) | 1 | new `retriever.rewrite` |
| `hyde:base=dense` | a chat model writes a hypothetical answer passage; it is embedded as a document and searched | native wrapper, client injected, `prompts/hyde.txt`, cached | as `multi_query` | 1 | new `retriever.rewrite` |
| `sparse` | learned sparse retrieval (SPLADE-style) with an Apache-2.0 encoder in-process | native, `local` extra, sentence-transformers' sparse encoder; consent as PR 1 | encodes every chunk per chunking, minutes on CPU | 2 | new `retriever.sparse_only` |

Rejected or deferred:

- **A fifth kind and search step for query transformation** (option 3): a step between retrievers and
  rerankers would add a board and a greedy choice for something that only means anything together with a
  retriever, and would make step order arbitrary. As wrappers, they cost nothing in the search's shape.
- **ColBERT as a retriever:** a multi-vector index fits neither `Embedder` (one vector per text) nor the
  cache. Accepted as a reranker (below).
- **BM25+ / BM25L variants:** their differences are small next to `k1` and `b`, which are parameters
  already.
- **Approximate indexes (HNSW, FAISS) and vector databases:** a non-goal (§1); exact search keeps blame
  free of approximation (§9.1). A user measures their database through `--pipeline` (change 0006).
- **Query routing, agentic and graph RAG:** their units are not spans of the source, or they need answer
  generation, a non-goal.

### Rerankers

| Reranker | Via | Licence | Download | Cost (540 questions × 50 candidates) | Tier |
|---|---|---|---|---|---|
| `llm` (listwise, top 20) | ollama / endpoint | the model's | the chat model | one chat call per question | default (today) |
| `cross-encoder:model=cross-encoder/ms-marco-MiniLM-L6-v2` | st | Apache-2.0 | 0.09 GB | ~2 min on CPU (inferred) | 2 (today) |
| `cross-encoder:model=BAAI/bge-reranker-v2-m3` | st | Apache-2.0 | 2.3 GB | ~20–45 min CPU, a few min GPU (inferred) | 2 |
| `cross-encoder:model=mixedbread-ai/mxbai-rerank-base-v1` (and `large`) | st | Apache-2.0 | 0.7 / 1.7 GB | as above | 2 |
| `cross-encoder:model=Qwen/Qwen3-Reranker-0.6B` | st (`CrossEncoder`, per its model card) | Apache-2.0 | 1.2 GB | GPU advised | 2 |
| `cross-encoder:model=Alibaba-NLP/gte-reranker-modernbert-base` | st | Apache-2.0 | 0.6 GB | as MiniLM ×3 | 2 |
| `colbert` (late interaction, MaxSim over token vectors) | new `colbert` extra (`pylate`, MIT) | model's (`answerai-colbert-small-v1`, check) | 0.13 GB | minutes | 2 |
| `endpoint` (`/rerank`: llama.cpp with a GGUF reranker, TEI, vLLM, Jina, Cohere) | endpoint | the user's | none locally | the user's | 1 (today) |

`mxbai-rerank-v2` and `jina-reranker-v2` (CC-BY-NC) are reached through `endpoint` only. Ollama has no
rerank route (D-015; none found on 2026-11-29). Every reranker is blamed with today's `ranking`
mechanisms.

### What the stages need from the pipeline: one injectable

The `semantic` chunker and the `parent_child` retriever must embed texts that are not query and not the
step's chunks. They declare an `embed` parameter, and the flow injects it as it injects `client` today
(`flows/evaluate.py`): `embed(texts) -> list[Vector]`, through the cache (§10.2), as documents, with the
model named by the stage's `model` parameter (default: the step's embedder). No stage opens a model
itself, the cache stays the only place vectors are kept, and the signatures of §7.1 do not change.

### One cache for chat replies a stage uses

`multi_query`, `hyde`, `llm_boundaries` (and, unchanged in behaviour, `llm`) call a chat model at
temperature 0 with a fixed seed. Their replies are kept in `.ragcourt/cache/chat/<model identity>/`, one
`replies.jsonl` keyed by `sha256(prompt hash, input)`, appended only, like the embedding cache. A rewritten
query depends on the question, the model and the prompt, never on the chunker, so one call serves every
pipeline and every later run. The rewritten text is kept in the results beside the question, so a user
reads what was searched.

### New blame mechanisms

All computed from ranks the run already has, or from one extra search with the base retriever (a probe,
§9.4, no model call):

| Mechanism | Stage, placed | Holds when | Evidence | Fix |
|---|---|---|---|---|
| `retriever.rewrite` | retriever, first | the retriever is `multi_query` or `hyde`; its base with the original question puts the chunk in the top 50 and the wrapper does not, whatever else holds (as built, D-073) | both ranks; the rewritten text | the base retriever (measured in the same step, so `confirmed`) |
| `retriever.child_split` | retriever, after `rewrite` | the retriever is `parent_child`; the base on whole chunks finds the chunk and the child search does not, whether or not a child holds the whole quote (as built, D-073) | the base's rank; whether a child holds the quote | a larger `child_size`, or the base |
| `retriever.sparse_only` | retriever, beside `keyword_only` | the retriever is `sparse`, it misses, and dense with a measured embedder finds it | both ranks | the measured retriever that finds it |
| `ranking.diversified` | ranking, before `not_rescued` | the retriever is `mmr`; the chunk is in the base's top k and below k after MMR | both ranks; the chunks MMR preferred | a higher `lambda`, or the base |

Each gets a planted case and a near miss in the bundled corpus (§9.5) and keeps "exactly one cause".

### What a user sees

```text
$ ragcourt stages
kind       name            tier     needs                       licence      level
chunker    recursive       default  —                           —            smoke-tested 2026-12-…
chunker    semantic        1        an embedding model          —            smoke-tested 2026-12-…
embedder   ollama:bge-m3   default  ollama pull bge-m3 (1.2 GB) MIT          smoke-tested 2026-12-…
retriever  hyde            1        a chat model (cached)       —            smoke-tested 2026-12-…
reranker   cross-encoder   2        pip install 'ragcourt[local]' (torch)    supported
…
$ ragcourt rank docs/ --retrievers 'dense,hybrid,hyde:base=dense' --embedders nomic-embed-text,qwen3-embedding:0.6b
```

`ragcourt stages` (a new small command, D-021's kind) prints `docs/stages.md`'s table from the registry and
the smoke record; `--kind` filters. The plan (§10.3) names each opt-in stage's model, download (asked for,
§11.3), licence when it is not permissive, its chat calls and their prompt, and its share of the
estimate. Candidates are chosen as today, by flags or `ragcourt.toml`; there is no preset (open question
2).

## Consequences

- About 12 new stage files (`paragraph`, `semantic`, `llm_boundaries`, `mmr`, `parent_child`,
  `multi_query`, `hyde`, `sparse`, `colbert`, and the `langchain`, `llamaindex`, `chonkie` adapters), each
  under 150 lines; two prompts; four mechanism files in `core/blame/`; one new command file.
- Two new extras, `colbert` (`pylate`) and `llamaindex` (`llama-index-core`), each with a reason in
  `design/decisions.md` when added; the core imports neither.
- The default search grows by one embedder (if measured worth it) and two retriever specs that cost no
  model call: about 1 to 3 minutes on a 45 to 90 minute run.
- `.ragcourt/cache/chat/` is a new plain-file folder (§3.3, §10.2); `cache clear` deletes it too.
- `docs/stages.md` gains the tier, extra, licence, download, cost and level columns; README states the
  level definition above.
- Design §7.3, §7.4 (and the stale `chonkie.semantic` line), §9.1, §9.4, §10.1 (wrappers in step 3),
  §10.2, §11.3, §16, §17 and §18 are updated as each pull request lands.

## Risks answered

- **Numbers are measured:** no stage is called better than another anywhere but a measured board; the
  default set changes only by measurement; the smoke record holds no score; the README's claim is the
  level definition, tested (AC 43, 44).
- **Blame stays code:** four new mechanisms from ranks and spans, with a probe that is one more search;
  no model is asked; the order of §9.1 keeps one cause per miss.
- **Gold independent of chunking:** query transforms see only the question, never the quote or the
  documents; `semantic` and `llm_boundaries` only return source text; questions are unchanged.
- **The layers hold:** wrappers use the registry, as `hybrid` does; `embed` and `client` are injected;
  `check_layers.py` is unchanged.
- **Privacy:** rewritten queries go to the configured chat model, as closed-book questions already do;
  in-process models are downloaded only after a yes, from the host the plan names (open question 6).
- **Files:** new optional result keys (the rewritten query, the probe ranks) keep `format_version`; no
  stage name or check code changes meaning.
- **Nothing happens blindly:** every new model call is in the plan with its prompt file; replies kept;
  `prompts show` lists the two new prompts.
- **Generated code:** none runs; `trust_remote_code` is refused.
- **Simplicity:** each addition is one file at an existing extension point; one injectable and one
  cache folder are the only new mechanisms; no class hierarchy, thread or database.

## Acceptance cases (design §16)

43. **Every listed stage is supported.** Every stage in the registry has a row in `docs/stages.md` with
    its tier, extra, licence and level, and passes its kind's contract test in the default suite; a stage
    without a row, or a row without a stage, fails the test.
44. **"Tested against" is what was run.** Every stage shown as smoke-tested has a passing entry in the
    smoke record with a library or model version inside its extra's bounds; the README's counts and claim
    equal what `ragcourt stages` prints; no README sentence names a stage as better.
45. **No in-process download without a yes.** With an empty model cache and sockets blocked, `st`,
    `cross-encoder`, `colbert`, `sparse`, `chonkie.semantic` and `chonkie.neural` load nothing, the plan
    names each model, its host and size (or "size unknown"), and the run asks first; a model that needs
    `trust_remote_code` is refused with its reason.
46. **Prefixes apply in-process.** `st` sends a model's documented query and passage prefixes (or its
    `query`/`document` prompts), and the plan shows them, as `ollama` does (D-042).
47. **Query rewrites are shown and paid once.** A `hyde` or `multi_query` run shows the model and prompt
    in the plan, keeps each rewritten text in the results, and a second identical run makes no chat call
    for them.
48. **New mechanisms are precise.** `retriever.rewrite`, `retriever.child_split`, `retriever.sparse_only`
    and `ranking.diversified` each fire on their planted case and not on their near miss, and every miss
    still has exactly one cause.
49. **Stages that embed use the cache.** A `semantic` chunker or `parent_child` retriever run twice makes
    no embedding call the second time, and every chunk it returns is found in the source.

## Tests

- Default suite: AC 43–49 in `tests/e2e/`; each new stage's unit tests on the bundled corpus with the
  fake embedder and scripted model (empty text, one long line, Unicode); contract tests extended to the
  wrappers (a wrapper over `dense` with an identity rewrite equals `dense`); `mmr` with `lambda=1` equals
  its base; `hybrid:fusion=convex` against hand-worked scores; the `embed` injection and the chat cache's
  torn-write trimming.
- Fake libraries for the `local`-extra stages (a stub `sentence_transformers` module) so their
  translation is tested without torch (D-053).
- `tests/real/test_smoke_stages.py`: one smoke test per stage, parametrised from the registry, that
  writes the smoke record; and the measurement tests for the embedder and chat-model tables
  (`real-model-tests`), recorded as history notes.

## Implementation plan (small pull requests, in order)

1. **In-process models ask first** (gaps 1–3): `st`, `cross-encoder` load with local files only unless
   the user agreed in the plan; `trust_remote_code` refused; `st` applies prefixes; the cross-encoder is
   loaded once per run; §7.4's stale line removed. AC 45, 46.
2. **Levels and the smoke record:** `docs/stages.md` columns, `design/history/0006-smoke-runs.md`, the
   smoke test, `ragcourt stages`, the README's sentence. AC 43, 44. Existing stages are smoke-tested here.
3. **Embedders:** prefixes and sizes for the Ollama rows above, measured throughput (history note), and
   the measured decision on `bge-m3` as a default.
4. **Chat models:** the measurement of the chat table and setup's new table.
5. **Model-free retrievers:** `hybrid:fusion=convex`, `mmr`, `ranking.diversified`.
6. **The `embed` injectable:** `paragraph`, `semantic`, `parent_child`, `retriever.child_split`. AC 49.
7. **The chat cache and query rewrites:** `multi_query`, `hyde`, their prompts, `retriever.rewrite`.
   AC 47, 48.
8. **Rerankers:** the cross-encoder model rows, measured CPU and GPU throughput; the `colbert` extra.
9. **Library adapters:** `langchain.character`, `langchain.token`, `chonkie.fast`, `chonkie.semantic`,
   `chonkie.neural`, the `llamaindex` extra.
10. **`sparse`** (tier 2) and `retriever.sparse_only`.
11. **`llm_boundaries`** (tier 3).
12. **The full smoke run** of every stage on the owner's machine, recorded; design §17 and §18 synced.

Each pull request follows `implement-change` and `sync-docs`; 3, 4 and 8 change only tables and records
from measurement.

## Migration and compatibility

Unreleased, so no user is affected. Stage names are only added; the defaults change only in PR 3 and 5,
and the plan names every candidate, so a run with the old defaults is one flag away. Results files keep
`format_version` (new keys are optional); caches stay valid, and the chat cache is new.

## Open questions for the maintainer (answered 2026-11-29)

1. **`bge-m3` in the default embedders:** yes, if its measurement agrees.
2. **A preset** such as `rank --wide`: no; candidate lists only, as now.
3. **Non-commercial models** (jina, `splade-v3`): listed, and usable, with a note that the user must honour
   the model's licence; not built-in defaults.
4. **Tier 3 and `sparse`:** build them now, in this change (PRs 10 and 11 stay in the plan).
5. **Record 0008** ("the text embedded may differ from the span"): write it next.
6. **Hugging Face downloads:** yes; after the user's yes, huggingface.co is an allowed host (only the model
   id is sent), named in the plan and in `docs/privacy.md`.
7. **Where smoke runs are recorded from:** the owner's machine only, recorded twice: once as it is, and once
   with the GPU hidden (CPU only), so the cost columns hold for laptops without a GPU.
8. **`llamaindex` as an extra:** yes; its chunkers (`llamaindex.sentence`, `llamaindex.markdown`) are
   adapted like the langchain and chonkie ones; its retrievers stay out (0006).
