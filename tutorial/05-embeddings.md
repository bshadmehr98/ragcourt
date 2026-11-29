# 5. Embeddings and vector search

**What you will learn**

- what an embedding is, and how it lets a computer compare meanings;
- cosine similarity, and dense (vector) search;
- three details of real embedding models that change results: the limit in force, prefixes, token counts;
- which embedders ragcourt can compare, and the cache that makes repeated runs cheap.

## Text as a direction

An **embedding model** (an **embedder**) turns a text into a **vector**: a list of a few hundred numbers.
It was trained so that texts with similar meaning get vectors that point in similar directions. "How long
until a failed job is tried again?" and "The first retry waits 10 seconds" share almost no words, but a
good embedder puts them close together.

How close two vectors point is measured by **cosine similarity**: 1 for the same direction, 0 for
unrelated, -1 for opposite. (For vectors of length 1 it is just the sum of the products of their
numbers.)

```python
from ragcourt.testing import FakeEmbedder

embedder = FakeEmbedder()  # a stand-in that runs anywhere; real models capture meaning far better
question, near, far = embedder.embed(
    [
        "how long do retries wait",
        "retries wait ten seconds before the next attempt",
        "the dashboard has no login",
    ],
    as_query=True,
).vectors


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))  # the fake's vectors have length 1


assert cosine(question, near) > cosine(question, far)
```

(The fake embedder hashes words, so it only sees shared words. Real models see meaning; that difference
is exactly what ragcourt's `paraphrase` questions test, chapter 14.)

## Dense search

**Dense search** (vector search) is retrieval with embeddings:

1. once, embed every chunk;
2. for each question, embed the question;
3. compare the question's vector with every chunk's vector, and return the chunks with the highest cosine
   similarity, best first.

ragcourt's `dense` retriever does exactly this, comparing with **every** chunk. Vector databases usually
use an approximate index to go faster, which can lose a chunk; ragcourt's search is exact, so a miss is
never the index's fault (fine up to about 200,000 chunks).

```python
from ragcourt import stages
from ragcourt.testing import FakeEmbedder

stages.load_builtins()
chunks = [
    "The first retry waits 10 seconds.",
    "The dashboard shows queue age.",
    "Jobs that raise Abort are never retried.",
]
embedder = FakeEmbedder()
vectors = embedder.embed(chunks).vectors


def embed_query(text: str) -> list[float]:
    return embedder.embed([text], as_query=True).vectors[0]


search = stages.find("retriever", "dense").function(chunks, vectors, embed_query)
best_index, best_score = search("how long does the first retry wait", 3)[0]
assert best_index == 0 and 0 < best_score <= 1
```

Dense search finds answers worded differently from the question. It can miss exact names and numbers
(`max_inflight`, `HMAC-SHA256`, `9187`), which a vector blurs into "something about configuration";
chapter 6 is the remedy.

## Three details that change results

**The input limit in force.** As chapter 3 said, a model reads at most so many tokens and drops the rest
without a warning, and Ollama reads *less* than some models advertise unless asked. ragcourt asks for the
full length and measures the limit in force with one over-long text, once per model (kept in
`.ragcourt/cache/limits.json`).

**Prefixes.** Some models want a marker before questions and another before passages
(`nomic-embed-text`: `search_query: ` and `search_document: `). ragcourt adds each model's documented
prefixes. To measure without them: `ollama:model=nomic-embed-text,query_prefix=,document_prefix=`. On the
texts the maintainer tried, they changed results by a few questions either way, which is why ragcourt
lets you measure it ([models](../docs/models.md#embedding-models-limits-prefixes-counts)).

**Token counts.** Through Ollama each chunk is embedded in its own call, so the token count Ollama
reports is that chunk's own. This is what lets the audit say a chunk is over the limit, measured rather
than guessed.

## Which embedders

ragcourt compares the embedders in `[models] embedders`, by default `nomic-embed-text`, `embeddinggemma`
and `mxbai-embed-large`. Any Ollama embedding model works: write its name (`bge-m3`,
`qwen3-embedding:0.6b`). Measured on an 8 GB GPU (chapter 26):

| Model | Texts per second | Vector size | Input limit (advertised) |
|---|---|---|---|
| `all-minilm` | 125 | 384 | 512 (Ollama reads 256 by default) |
| `nomic-embed-text` | 107 | 768 | 2,048 |
| `mxbai-embed-large` | 59 | 1,024 | 512 |
| `embeddinggemma` | 51 | 768 | 2,048 |
| `bge-m3` | 44 | 1,024 | 8,192 (Ollama reads 2,048 by default) |
| `qwen3-embedding:0.6b` | 8 | 1,024 | 32,768 |

`ragcourt stages --kind model` names more embedding models worth trying (`bge-m3`,
`qwen3-embedding:4b`, `snowflake-arctic-embed2`, `granite-embedding`, the e5 and bge families through
`st`), each with its licence and download size. Listed is not ranked: `rank` says which works on your
documents.

Faster is not better: which one finds *your* answers is what `rank` measures. In the real runs the three
defaults were usually within a few points of each other, and the intervals said so.

Other embedders:

- **An endpoint**: any OpenAI-compatible server (a hosted API, vLLM, llama.cpp, LM Studio), named
  `endpoint:NAME/MODEL` once configured (chapter 19). Its sizes are estimated, unless you name its
  tokenizer and limit: `endpoint:model=endpoint:NAME/MODEL,tokenizer=tiktoken:cl100k_base,max_tokens=8191`
  (`pip install 'ragcourt[tokens]'`).
- **sentence-transformers**, in-process: the `st` embedder (`pip install 'ragcourt[local]'`, brings torch),
  for example `st:model=BAAI/bge-small-en-v1.5`. A model that is not on your machine yet is downloaded
  from huggingface.co only after `rank` has shown it with its size and you said yes; only its name is
  sent. `st` adds the model's documented question and passage prefixes, like the Ollama models.
- **Your own** (chapter 21).

## The cache

Embedding is the slow part of a search. Every vector is kept in `.ragcourt/cache/embeddings/` (plain
files: the texts' hashes and the vectors), so a second run with the same documents embeds nothing, and
changing one document embeds only its new chunks. `ragcourt cache clear` deletes it (chapter 24).

**Next:** [keyword search with BM25](06-keyword-search.md).
