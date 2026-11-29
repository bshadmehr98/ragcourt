# Stages

A **stage** is one implementation of one of four kinds: a **chunker**, an **embedder**, a **retriever**
or a **reranker**. A **pipeline** is one of each (no embedder for `bm25`). Every stage, built-in or yours,
is a function registered in one registry under its kind and a name, and is written on the command line
and in `ragcourt.toml` as a **spec**. A fifth kind, `pipeline`, is a whole retrieval system of your own
that ragcourt only questions ([below](#your-own-pipeline)).

## Specs: a stage and its parameters

```text
name
name:key=value
name:key=value,key=value
```

`recursive:size=256,overlap=32` is the chunker `recursive` called with `size=256, overlap=32`.

- A value is read as an integer if it can be (`256`), else as a number (`0.5`), else `true` or `false`,
  else as text (`qwen3:4b`, `endpoint:local/bge-reranker`). An empty value is empty text
  (`query_prefix=`).
- Only the first `:` separates the name; the parameters are split at every `,`, so a value cannot hold a
  comma.
- A parameter the stage does not take is an error that lists the ones it does take; so is a malformed
  spec (`recursive:256`).
- A parameter is any keyword argument of the stage's function that has a default. Arguments ragcourt
  passes itself cannot be set in a spec: a retriever's `chunks`, `vectors` and `embed_query`; `client`,
  `embed`, `allow_download`, `keep_rewrite` and `note_unreadable` for any stage; a reranker's `prompt`
  and `seed`
  ([what each is](#what-ragcourt-gives-a-stage)).
- In a list of specs (`--retrievers`, `--rerankers`, `--embedders`), a piece after a comma whose first
  `=` comes before any `:` is a parameter of the spec before it: `dense,hybrid:fusion=convex,alpha=0.5` is
  two retrievers, `hyde:base=dense,model=qwen3:4b` is one, and so is
  `endpoint:model=endpoint:openai/text-embedding-3-small,tokenizer=tiktoken:cl100k_base`. A list that
  holds a `;` is split at `;` only (`--chunkers` always is).
- A spec is written back in a fixed form (`recursive:size=256,overlap=32`), which is how it appears in
  leaderboards and results.

```python
from ragcourt import ConfigError, stages
from ragcourt.stages.specs import check_params, parse_spec

stages.load_builtins()
spec = parse_spec("recursive:size=256,overlap=32")
assert (spec.name, spec.kwargs()) == ("recursive", {"size": 256, "overlap": 32})
assert parse_spec("llm:model=qwen3:4b,top=10").kwargs() == {"model": "qwen3:4b", "top": 10}

try:
    check_params(stages.find("chunker", "recursive").function, parse_spec("recursive:sise=256"))
except ConfigError as error:
    message = str(error)
assert "no parameter 'sise'" in message and "its parameters: overlap, size" in message
```

Names are letters, digits, `_`, `.` and `-`, starting with a letter or digit.

## Chunkers

A chunker takes a document's text and returns its chunks as strings, in order. Every string must be text
of the document, unchanged: ragcourt finds where each one lies (exactly, else with runs of whitespace
treated as equal), searching from just after the previous chunk's start, so overlapping and repeated text
map in reading order. A chunk that is not found is a `ChunkNotInSource` error naming the chunker, the
document and the chunk. Empty and whitespace-only strings are dropped and counted.

The native chunkers count sizes in **reference tokens**: words (runs of letters, digits and `_`) and
single punctuation marks, the same for every embedder. For all of them `size` must be a whole number
from 1 and `overlap` from 0 to below `size`.

| Spec | Parameters (default) | Cuts | Notes |
|---|---|---|---|
| `fixed` | `size` (256), `overlap` (32) | windows of `size` tokens; each starts `overlap` tokens before the previous one ended | blind to structure: cuts sentences, tables and code anywhere |
| `recursive` | `size` (512), `overlap` (64) | at paragraph breaks, then sentence ends, then line breaks, then between tokens, until every piece fits; then packs neighbouring pieces up to `size` | a new chunk starts up to `overlap` tokens back, on a word |
| `sentence` | `size` (256) | packs whole sentences up to `size` (a sentence never runs across a paragraph break) | a sentence is never cut, so one long sentence can pass `size`; no overlap |
| `markdown` | `size` (512), `overlap` (64) | one section per heading (`#` lines and `===`/`---` underlined lines), the heading kept at its start; a section over `size` is cut like `recursive` | many small chunks when sections are short |
| `chonkie.token` | `size` (512), `overlap` (64) | chonkie's `TokenChunker` | extra `chonkie`; sizes in chonkie's tokens |
| `chonkie.sentence` | `size` (512), `overlap` (0) | chonkie's `SentenceChunker` | extra `chonkie` |
| `chonkie.recursive` | `size` (512) | chonkie's `RecursiveChunker` | extra `chonkie` |
| `langchain.recursive` | `size` (2000), `overlap` (200) | LangChain's `RecursiveCharacterTextSplitter` | extra `langchain`; sizes in **characters** |
| `langchain.markdown` | `size` (2000), `overlap` (200) | LangChain's `MarkdownTextSplitter` | extra `langchain`; sizes in characters |
| `paragraph` | `size` (512) | packs whole paragraphs (separated by a blank line) up to `size` | a paragraph is never cut, so a long one passes `size` |
| `semantic` | `model` (the search step's embedder; an `st:model=...` spec is listed in the plan and asked about like any in-process model), `size` (512), `percentile` (25) | embeds every sentence (through the cache), and ends a chunk where the similarity of two neighbouring sentences is below the `percentile`-th of the document's; a group over `size` is packed into several chunks | needs an embedding model: in the search it is named in the spec (`semantic:size=512,model=nomic-embed-text`), so the boards say which |
| `llm_boundaries` | `model` (the `writer` role), `window` (2000) | shows a chat model the sentences of each window of about `window` tokens, numbered, with the prompt `chunker.llm_boundaries`; the model answers where chunks start. The text is never rewritten; an unreadable reply keeps the window as one chunk, and such windows are counted under the board | a chat model; one call per window, kept in the chat cache, so a second run asks nothing; tier 3 (slow) |
| `chonkie.fast` | `size` (2048) | chonkie's `FastChunker`, cut at new lines, full stops and question marks | extra `chonkie`; sizes in **bytes** |
| `chonkie.semantic` | `model` (`sentence-transformers/all-MiniLM-L6-v2`), `size` (512), `threshold` (0.8) | chonkie's `SemanticChunker`, with the model loaded by ragcourt | extras `chonkie` and `local`; the model is downloaded only after your yes |
| `chonkie.neural` | `model` (`mirth/chonky_distilbert_base_uncased_1`) | chonkie's `NeuralChunker`: a BERT model predicts where chunks start | extras `chonkie` and `local`; downloaded only after your yes |
| `langchain.character` | `size` (2000), `overlap` (200), `separator` (a blank line) | LangChain's `CharacterTextSplitter` | extra `langchain`; sizes in characters |
| `langchain.token` | `size` (512), `overlap` (64), `encoding` (`cl100k_base`) | LangChain's `TokenTextSplitter` on tiktoken | extras `langchain` and `tokens`; a missing encoding file is fetched only after your yes in `rank`. A character the encoding splits across two windows is in neither |
| `llamaindex.sentence` | `size` (1024), `overlap` (200) | LlamaIndex's `SentenceSplitter`, given ragcourt's reference tokens and sentence rules | extra `llamaindex`; fetches nothing |
| `llamaindex.markdown` | none | LlamaIndex's `MarkdownNodeParser`: one chunk per heading section | extra `llamaindex`; sections are not cut to a size |

A sentence ends at `.`, `!` or `?` (and any closing quotes or brackets) followed by whitespace.

## Embedders

An embedder is named in `[models] embedders`, `--embedders`, `--embedder`, or by its spec
([models](models.md#model-names)).

| Spec | Parameters (default) | Is | Needs |
|---|---|---|---|
| an Ollama model name (`nomic-embed-text`) | | the `ollama` stage with that model | Ollama |
| `ollama` | `model` (`nomic-embed-text`), `query_prefix` and `document_prefix` (`auto`: the model's documented prefixes), `limit` (0: measured) | any Ollama embedding model; token counts measured by Ollama, one text per call; the limit in force measured once | Ollama |
| `endpoint:NAME/MODEL` | | the `endpoint` stage with that model: any OpenAI-compatible `/embeddings` | an endpoint |
| `endpoint` | `model` (an `endpoint:NAME/MODEL`), `max_tokens` (0: unknown), `query_prefix` and `document_prefix` (none), `tokenizer` (none: sizes estimated; `tiktoken:<encoding>`: counted exactly, extra `tokens`) | the same, with its limit, prefixes and tokenizer set | an endpoint |
| `st` | `model` (`sentence-transformers/all-MiniLM-L6-v2`), `query_prefix` and `document_prefix` (`auto`: the model's documented prefixes, else its own `query` and `document` prompts) | a sentence-transformers model in-process, loaded once; counts from its tokenizer. A model not on the machine is downloaded from huggingface.co only after your yes ([models](models.md#in-process-models)) | extra `local` |

`endpoint:NAME/MODEL` is short for `endpoint:model=endpoint:NAME/MODEL`: its sizes are estimated and its
limit is unknown. A name starting with `endpoint:` that holds an `=` is a spec of the `endpoint` stage, so
`endpoint:model=endpoint:openai/text-embedding-3-small,tokenizer=tiktoken:cl100k_base,max_tokens=8191`
counts sizes exactly (a missing tiktoken file is listed in the plan and fetched only after your yes) and checks them against the model's limit. Its price in `[prices]` is the one of its
`model`.

An embedder is a factory: called with its parameters (and the model client, when it takes a parameter
named `client`), it returns an object with:

| Member | Is |
|---|---|
| `model` | the model's identity, used to name its cache |
| `max_tokens` | the input limit in force in the model's own tokens, or `None` when unknown |
| `tokenizer` | how tokens are counted, in a few words (shown by the audit) |
| `embed(texts, *, as_query=False)` | one vector per text, in order, and each text's token count: `Embedded(vectors, token_counts)`, `token_counts` being `None` when it cannot count. `as_query` is true for questions, for models with a question prefix. It must not cache: the cache wraps it |

## Retrievers

A retriever is built once per chunking from the chunk texts, their vectors (or `None`) and a function
that embeds a question, and returns a search: `search(query, depth)` gives up to `depth` pairs `(chunk
number, score)`, best first. Ties in score are broken by chunk number, so results are deterministic.
Search is exact: every chunk is compared.

| Spec | Parameters (default) | Ranks by | Notes |
|---|---|---|---|
| `dense` | none | cosine similarity of the question's vector with each chunk's | needs an embedder |
| `bm25` | `k1` (1.2), `b` (0.75) | Okapi BM25 over lower-cased words (letters, digits, `_`) | needs no embedder; a chunk sharing no word with the question is not returned |
| `hybrid` | `k` (60), `dense_weight` (1.0), `bm25_weight` (1.0), `fusion` (`rrf`), `alpha` (0.5) | `fusion=rrf`: reciprocal-rank fusion, each chunk scores `weight / (k + rank)` in the dense list and in the BM25 list (both taken to `depth`), summed. `fusion=convex`: each list's scores scaled to 0..1 (min-max) and summed as `alpha × dense + (1 − alpha) × BM25`, a chunk missing from a list scoring 0 there | needs an embedder; its BM25 half uses the default `k1` and `b` |
| `sparse` | `model` (`prithivida/Splade_PP_en_v1`) | learned sparse retrieval (SPLADE-style): sentence-transformers' `SparseEncoder` weights each vocabulary term of the question and the chunks; a chunk scores the dot product, and one sharing no weighted term is not returned | extra `local` (sentence-transformers 5 or newer); downloaded only after your yes. Uses no embedder, like `bm25`. A non-commercial encoder (`naver/splade-v3`) can be named; its licence is yours to honour |
| `mmr` | `base` (`dense`), `lambda_mult` (0.7) | maximal marginal relevance: the base's list re-ordered so each next chunk is the one with the best `lambda_mult × relevance − (1 − lambda_mult) × likeness to those already chosen` (relevance: the base score scaled to 0..1; likeness: cosine of chunk vectors). `lambda_mult=1` keeps the base order | needs an embedder; a wrapper |
| `parent_child` | `base` (`dense`), `child_size` (128), `child` (`recursive`) | small-to-big: each chunk is cut into children by the chunker `child` (`sentence` for sentence windows), the children are embedded and searched by `base`, and each chunk is returned at the rank of its best child | needs an embedder (one more embedding pass, of the children); a wrapper |
| `multi_query` | `base` (`dense`), `n` (3), `model` (the `writer` role) | a chat model writes `n` rewordings of the question (prompt `retriever.multi_query`); the question and each rewording are searched by `base`, and the lists fused by reciprocal rank (k = 60) | a chat model, one call per question, kept; a wrapper |
| `hyde` | `base` (`dense`), `model` (the `writer` role) | a chat model writes a short passage that would answer the question (prompt `retriever.hyde`); the passage is embedded as a document and searched by `base` in the question's place. An empty or unreadable reply searches the question | a chat model, one call per question, kept; a wrapper |

A **wrapper** names a base retriever, found through the registry: `dense`, `bm25` or `hybrid`, never a
wrapper or a stage that runs a model of its own (refused before the plan). Wrappers compete in the retriever step with their base, so blame can
compare them (`ranking.diversified`, `retriever.child_split`, `retriever.rewrite`,
[blame](blame.md#the-causes)). What `multi_query` and `hyde` searched is kept in the results. The models
of these stages see only the question, never a quote or a document.

## Rerankers

A reranker takes the question and the retrieved candidates' texts and returns one score per candidate;
the pipeline sorts by score, ties kept in retrieval order. Step 4 of the search always compares `none`
with the rerankers listed.

| Spec | Parameters (default) | Scores by | Needs |
|---|---|---|---|
| `none` | none | keeps the retriever's order | |
| `llm` | `model` (the `reranker` role), `top` (20) | one chat call per question: the model orders the first `top` candidates (each cut to 1,200 characters) with the prompt `reranker.llm`; the rest stay below in their order. An unreadable reply keeps the retriever's order | a chat model |
| `endpoint` | `model` (an `endpoint:NAME/MODEL`) | the endpoint's `/rerank` route (vLLM, llama.cpp, TEI, Jina, Cohere) | an endpoint |
| `cross-encoder` | `model` (`cross-encoder/ms-marco-MiniLM-L6-v2`) | a sentence-transformers cross-encoder, in-process, loaded once per run; `ragcourt stages` names more models (bge-reranker-v2-m3, mxbai-rerank, gte-reranker-modernbert) | extra `local`; downloaded only after your yes |
| `colbert` | `model` (`answerdotai/answerai-colbert-small-v1`) | late interaction: PyLate encodes the question and each candidate into one vector per token; a candidate scores the sum, over the question's tokens, of the best dot product with any of its tokens (MaxSim) | extra `colbert` (PyLate, torch); downloaded only after your yes |

When a reranker call fails even after its retries, that question keeps its retrieval order and the
failure is counted under the board; five failures in a row stop the run.

## Tiers and levels

Every built-in stage, and the models named for one, with its tier (default: in the default search; 1:
opt-in, no new dependency; 2: opt-in, needs an extra; 3: opt-in, a chat call per document window) and its
level: **supported** (registered, documented, contract-tested in the default suite), **smoke-tested** (run
once for real with its library or model; date and devices) or **measured** (ranked with intervals in a
recorded run, on that corpus only). The level says what was run, never which is better. `ragcourt stages`
prints the same table.

<!-- stages table: `ragcourt stages --markdown` -->
| Kind | Name | Tier | Needs | Licence | Level |
|---|---|---|---|---|---|
| chunker | `fixed` | default | - | - | measured (the demo's recorded run) |
| chunker | `recursive` | default | - | - | measured (the demo's recorded run) |
| chunker | `sentence` | default | - | - | measured (the demo's recorded run) |
| chunker | `markdown` | default | - | - | measured (the demo's recorded run) |
| chunker | `chonkie.token` | 1 | pip install 'ragcourt[chonkie]' | MIT | supported |
| chunker | `chonkie.sentence` | 1 | pip install 'ragcourt[chonkie]' | MIT | supported |
| chunker | `chonkie.recursive` | 1 | pip install 'ragcourt[chonkie]' | MIT | supported |
| chunker | `langchain.recursive` | 1 | pip install 'ragcourt[langchain]' | MIT | supported |
| chunker | `langchain.markdown` | 1 | pip install 'ragcourt[langchain]' | MIT | supported |
| chunker | `chonkie.fast` | 1 | pip install 'ragcourt[chonkie]' | MIT | supported |
| chunker | `chonkie.semantic` | 2 | pip install 'ragcourt[chonkie,local]' (torch); the model, downloaded after your yes | MIT; the model's | supported |
| chunker | `chonkie.neural` | 2 | pip install 'ragcourt[chonkie,local]' (torch); the model, downloaded after your yes | MIT; the model's | supported |
| chunker | `langchain.character` | 1 | pip install 'ragcourt[langchain]' | MIT | supported |
| chunker | `langchain.token` | 1 | pip install 'ragcourt[langchain,tokens]'; tiktoken fetches its encoding file once | MIT | supported |
| chunker | `llamaindex.sentence` | 2 | pip install 'ragcourt[llamaindex]' | MIT | supported |
| chunker | `llamaindex.markdown` | 2 | pip install 'ragcourt[llamaindex]' | MIT | supported |
| chunker | `paragraph` | 1 | - | - | supported |
| chunker | `semantic` | 1 | an embedding model (the step's embedder unless model= names one); one embedding per sentence, cached | - | supported |
| chunker | `llm_boundaries` | 3 | a chat model (the writer's unless model= names one); one call per ~2,000-token window, kept | the model's | supported |
| embedder | `ollama` | default | Ollama and the model (ollama pull MODEL) | the model's | measured (the demo's recorded run) |
| embedder | `endpoint` | 1 | an OpenAI-compatible /embeddings endpoint in ragcourt.toml | the endpoint's | supported |
| embedder | `st` | 2 | pip install 'ragcourt[local]' (torch); the model, downloaded after your yes | the model's | supported |
| retriever | `dense` | default | an embedder | - | measured (the demo's recorded run) |
| retriever | `bm25` | default | - | - | measured (the demo's recorded run) |
| retriever | `hybrid` | default | an embedder | - | measured (the demo's recorded run) |
| retriever | `mmr` | default | an embedder (it compares chunk vectors) | - | supported |
| retriever | `parent_child` | 1 | an embedder; one more embedding pass, of the children | - | supported |
| retriever | `multi_query` | 1 | a chat model (the writer's unless model= names one); one call per question, kept | the model's | supported |
| retriever | `hyde` | 1 | a chat model (the writer's unless model= names one); one call per question, kept | the model's | supported |
| retriever | `sparse` | 2 | pip install 'ragcourt[local]' (torch); the encoder, downloaded after your yes | the model's | supported |
| reranker | `none` | default | - | - | measured (the demo's recorded run) |
| reranker | `llm` | default | a chat model (the reranker role) | the model's | measured (the demo's recorded run) |
| reranker | `endpoint` | 1 | a /rerank endpoint in ragcourt.toml | the endpoint's | supported |
| reranker | `cross-encoder` | 2 | pip install 'ragcourt[local]' (torch); the model, downloaded after your yes | the model's | supported |
| reranker | `colbert` | 2 | pip install 'ragcourt[colbert]' (PyLate, torch); the model, downloaded after your yes | the model's | supported |
| model | `nomic-embed-text` | default | embedder ollama; download 0.27 GB | Apache-2.0 | measured (the demo's recorded run) |
| model | `embeddinggemma` | default | embedder ollama; download 0.62 GB | Gemma Terms | measured (the demo's recorded run) |
| model | `mxbai-embed-large` | default | embedder ollama; download 0.67 GB | Apache-2.0 | measured (the demo's recorded run) |
| model | `bge-m3` | 1 (default only if measured to agree, change 0007) | embedder ollama; download 1.2 GB | MIT | supported |
| model | `qwen3-embedding:0.6b` | 1 | embedder ollama; download 0.64 GB | Apache-2.0 | supported |
| model | `qwen3-embedding:4b` | 1 | embedder ollama; download 2.5 GB | Apache-2.0 | supported |
| model | `qwen3-embedding:8b` | 1 | embedder ollama; download 4.7 GB | Apache-2.0 | supported |
| model | `embeddinggemma-2:270m` | 1 | embedder ollama; download 0.3 GB | unknown (Ollama gives none; Gemma-based) | supported |
| model | `embeddinggemma-2:570m` | 1 | embedder ollama; download 1.0 GB | unknown (Ollama gives none; Gemma-based) | supported |
| model | `snowflake-arctic-embed2` | 1 | embedder ollama; download 1.2 GB | Apache-2.0 | supported |
| model | `snowflake-arctic-embed:33m` | 1 | embedder ollama; download 0.07 GB | Apache-2.0 | supported |
| model | `snowflake-arctic-embed:335m` | 1 | embedder ollama; download 0.67 GB | Apache-2.0 | supported |
| model | `granite-embedding:30m` | 1 | embedder ollama; download 0.06 GB | Apache-2.0 | supported |
| model | `granite-embedding:278m` | 1 | embedder ollama; download 0.56 GB | Apache-2.0 | supported |
| model | `nomic-embed-text-v2-moe` | 1 | embedder ollama; download about 1 GB | Apache-2.0 | supported |
| model | `all-minilm` | 1 | embedder ollama; download 0.05 GB | Apache-2.0 | supported |
| model | `bge-large` | 1 | embedder ollama; download 0.67 GB | MIT | supported |
| model | `paraphrase-multilingual` | 1 | embedder ollama; download unknown | Apache-2.0 | supported |
| model | `st:model=intfloat/e5-base-v2` | 2 | embedder st; download 0.4–2.2 GB for the e5 family (model cards) | MIT | supported |
| model | `st:model=intfloat/multilingual-e5-large-instruct` | 2 | embedder st; download 0.4–2.2 GB for the e5 family (model cards) | MIT | supported |
| model | `st:model=Alibaba-NLP/gte-modernbert-base` | 2 | embedder st; download 0.6 GB | Apache-2.0 | supported |
| model | `st:model=BAAI/bge-small-en-v1.5` | 2 | embedder st; download 0.13 GB | MIT | supported |
| model | `st:model=BAAI/bge-base-en-v1.5` | 2 | embedder st; download 0.44 GB | MIT | supported |
| model | `st:model=sentence-transformers/all-MiniLM-L6-v2` | 2 | embedder st; download 0.09 GB | Apache-2.0 | supported |
| model | `cross-encoder:model=cross-encoder/ms-marco-MiniLM-L6-v2` | 2 | reranker cross-encoder; download 0.09 GB | Apache-2.0 | supported |
| model | `cross-encoder:model=BAAI/bge-reranker-v2-m3` | 2 | reranker cross-encoder; download 2.3 GB | Apache-2.0 | supported |
| model | `cross-encoder:model=mixedbread-ai/mxbai-rerank-base-v1` | 2 | reranker cross-encoder; download 0.7 GB | Apache-2.0 | supported |
| model | `cross-encoder:model=mixedbread-ai/mxbai-rerank-large-v1` | 2 | reranker cross-encoder; download 1.7 GB | Apache-2.0 | supported |
| model | `cross-encoder:model=Alibaba-NLP/gte-reranker-modernbert-base` | 2 | reranker cross-encoder; download 0.6 GB | Apache-2.0 | supported |
| model | `colbert:model=answerdotai/answerai-colbert-small-v1` | 2 | reranker colbert; download 0.13 GB | Apache-2.0 (its model card) | supported |
| model | `sparse:model=prithivida/Splade_PP_en_v1` | 2 | retriever sparse; download unknown | Apache-2.0 (its model card) | supported |
| model | `sparse:model=naver/splade-v3` | 2 | retriever sparse; download unknown | CC-BY-NC-SA-4.0: non-commercial, yours to honour; gated on the hub | supported |
| model | `gemma4` | default | reranker llm (and writer, judge, doctor); download 6.6 GB | Gemma Terms | measured (the demo's recorded run) |
<!-- end of the stages table -->

## Your own stage, in one file

Put a Python file in `ragcourt_stages/` in your project (or the folder `stages_dir` or `--stages` names).
Every `.py` file there is imported in sorted order on every command but `demo` (hidden files are left
out), as the
module `ragcourt_stages.<file name>`, so one file can import a helper from another:
`from ragcourt_stages.helpers import paragraphs`. Each function you decorate becomes a stage under the
name you give it.

```python
from ragcourt.stages import chunker, find


@chunker("by_paragraph")
def by_paragraph(text: str, min_chars: int = 200) -> list[str]:
    """One chunk per paragraph, skipping paragraphs shorter than min_chars."""
    return [part for part in text.split("\n\n") if len(part) >= min_chars]


assert find("chunker", "by_paragraph").function is by_paragraph
```

Then `ragcourt audit docs/ --chunker "by_paragraph:min_chars=400"` or
`ragcourt rank docs/ --chunkers "by_paragraph;markdown"`. `audit` with no `--chunker` audits your
chunkers beside the native ones.

| Kind | Decorator | Your function |
|---|---|---|
| chunker | `@chunker("name")` | `(text, **params) -> list[str]`; every string must be found in the text |
| embedder | `@embedder("name")` | `(**params) -> Embedder` (the object above); take a `client` parameter to be given ragcourt's model client |
| retriever | `@retriever("name")` | `(chunks, vectors, embed_query, **params) -> search`, where `search(query, depth)` returns `(chunk number, score)` pairs, best first |
| reranker | `@reranker("name")` | `(query, candidates, **params) -> list[float]`: one score per candidate, higher is better |
| pipeline | `@pipeline("name")` | `(query, depth) -> list[str]`: your system's chunk texts, best first ([below](#your-own-pipeline)) |
| pipeline_chunks | `@pipeline_chunks("name")` | `() -> list[str]`: every chunk that pipeline holds (optional) |

### What ragcourt gives a stage

A stage asks for these by having a keyword parameter of that name; ragcourt passes them, and a spec cannot
set them:

| Parameter | Given to | Is |
|---|---|---|
| `client` | any stage | the one model client; chat replies are kept in `.ragcourt/cache/chat/`, so a second identical call is not sent |
| `model` | a stage that also takes `client`, when the spec does not set it | the `reranker` role's model for a reranker, the `writer` role's for the others |
| `prompt` | a reranker; another stage when `<kind>.<name>.txt` is a prompt | the prompt's text (`ragcourt prompts`); a reranker of your own gets `reranker.llm` |
| `seed` | a reranker | the run's seed |
| `embed` | any stage | `embed(texts) -> list[vector]`: texts embedded as documents through the embedding cache, with the chunker's `model` or the pipeline's embedder |
| `allow_download` | any stage | `True` only when you agreed in the plan to download the stage's in-process model |
| `keep_rewrite` | a retriever | `keep_rewrite(question, texts)`: note what was searched in the question's place, kept in the results |
| `note_unreadable` | a chunker | `note_unreadable()`: count one model reply that could not be read; the count is kept in the costs (`unreadable_replies`) and said under the board |

A chunker that takes `client`, `embed` or `allow_download` calls a model, so it is not run before the plan
is shown, and the plan's chunk counts leave it out.

Rules:

- Parameters are keyword arguments with defaults; they are set by name in the spec.
- Two stages of one kind with the same name are an error naming both files and lines. Loading the same
  file twice is not.
- A stage file that fails to import is an error naming the file.
- A built-in stage is its file in `src/ragcourt/stages/<kind>s/` and its entry in
  `src/ragcourt/stages/catalog.toml` (tier, needs, licence, extra); `ragcourt stages` and the table above
  come from that entry, and the contract test runs every entry. Your own stages need no entry.
- Your stages are your own code: they run in-process like any Python you write, on every command run from
  that folder. Don't run ragcourt inside a folder you downloaded. Code a *model* wrote is handled
  differently ([doctor](cli.md#doctor)).

## Your own pipeline

If you already run a retrieval system (a vector database, a framework's retriever, an index of your own),
wrap it in one function instead of rebuilding it from stages: a question and a depth in, your chunk texts
out, best first.

```python
from ragcourt.stages import find, pipeline, pipeline_chunks

MY_INDEX = ["Jobs are retried three times.", "A dead job is kept for 14 days."]  # stands for your database


@pipeline("mine")
def mine(query: str, depth: int) -> list[str]:
    """Your system's chunk texts for one question, best first."""
    words = set(query.lower().split())

    def shared_words(chunk: str) -> int:
        return len(words & set(chunk.lower().split()))

    return sorted(MY_INDEX, key=shared_words, reverse=True)[:depth]


@pipeline_chunks("mine")  # optional: every chunk your system holds
def mine_chunks() -> list[str]:
    return MY_INDEX


assert find("pipeline", "mine").function("how long is a dead job kept", 1) == [MY_INDEX[1]]
```

```text
ragcourt rank DOCS --pipeline mine              # the search, then yours beside the best it found
ragcourt rank DOCS --pipeline mine --no-search  # only yours: no embedding model is needed
ragcourt explain                                # why each question your system missed was missed
```

- Your function is called once per question with the question's text and the depth (`[search] depth`, 50). The plan says so
  before it is called; what your code contacts is your code's business. Nothing in it is chosen or tuned.
- Each distinct text it returns is placed in your documents: found in exactly one place (exactly, else with
  whitespace runs treated as equal), it is a chunk at that span. A text that is **not text of your
  documents** (rewritten, or with a title or summary added) or found in more than one place cannot be
  scored as an answer: it keeps its rank and holds no quote, and its words still count against token
  precision and the token budget. How many there are is said under the board. If no text at all is found,
  the run stops and says so.
- It is scored on the same held-out questions with the same metrics and intervals, on a board beside the
  search's chosen pipeline (with `--no-search`, alone). The run is then about your system: `chosen`, the
  ceilings, the blames, `explain` and the report are your pipeline's; `search_chosen` in the results names
  the search's choice. No audit of its chunking is kept.
- Blame is coarser, because ragcourt cannot look inside your system: `retrieval.not_found` (a chunk holds
  the quote and your system does not return it in the top 50) instead of an embedder or retriever
  mechanism, and the `ranking` mechanisms when it is returned below k. With `@pipeline_chunks`, a quote no
  chunk holds whole is the `chunker`'s (`too_small`, `split`, `dropped`), and BM25 over your chunks is a
  probe; without it, such a miss is `retrieval.not_found` with a note ([blame](blame.md)).
- A miss is `confirmed` when a pipeline ragcourt measured in the same run finds the question; the fix
  names it. That shows the question can be found on your documents, not which stage of your system lost it.
- Without `@pipeline_chunks`, nDCG's ideal is a chunk that holds the whole quote; its cost is unknown.
- One pipeline per run.

## Loading, for scripts

`stages.load_builtins()` imports every built-in stage (once). `stages.load_folder(path)` imports every
`.py` file of a stage folder and returns the files loaded. Every command does both itself. The rest of
the registry's API is in [Python API](api.md#ragcourtstages).
