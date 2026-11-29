# 17. Why a question was missed: the twenty causes

**What you will learn**

- how ragcourt names one cause for every missed question, by code;
- the twenty causes, stage by stage, and the typical fix for each;
- the probes: the extra measurements that tell causes apart.

Knowing that a pipeline scores 0.62 does not tell you what to change. For every held-out question the
chosen pipeline misses (no hit in its top k), ragcourt names **one cause**: a stage and a mechanism, with
the evidence and a fix.

```text
ragcourt explain                      # every miss
ragcourt explain --show 9468d50b1a4b  # one question: the quote among the chunk cuts
```

From the real Kubernetes run of chapter 26:

```text
[paraphrase] What auxiliary containers operate alongside the principal software unit…
  cause: retriever.keyword_only, confirmed
  evidence: BM25 does not retrieve the chunk; dense search ranks it 1
  fix: dense or hybrid retrieval: with retriever dense it reaches the top k (measured in this run)
```

The question says "auxiliary containers" for *sidecar containers*: no shared word, so keyword search
(BM25, the chosen retriever) cannot find it, while dense search ranks the chunk first.

**No model decides the cause.** It is arithmetic on positions, ranks and a few extra measurements.

## The twenty causes

They are checked in this order; the first that holds is the cause, and any later one that also holds is
printed as `also seen`. "The chunk" is the chunk that holds the whole quote.

**The chunker lost it**: no chunk holds the whole quote, or the one that does hides it.

| Cause | What happened | Typical fix |
|---|---|---|
| `chunker.too_small` | the quote is longer than any chunk | larger chunks |
| `chunker.split` | a chunk boundary cuts through the quote | a structure-aware chunker, overlap |
| `chunker.dropped` | part of the quote is in no chunk at all (the chunker skipped text) | a chunker that keeps all text |
| `chunker.over_limit` | the quote sits past the embedder's input limit inside its chunk: it was never read | smaller chunks, or an embedder with a longer limit |
| `chunker.diluted` | the quote *alone* would be retrieved, but inside its long or mixed chunk it is not | smaller or more focused chunks |

**The embedder lost it**: the chunk exists, and dense or hybrid search did not retrieve it.

| Cause | What happened | Typical fix |
|---|---|---|
| `embedder.exact_words` | keyword search (BM25) finds the chunk; the embedder does not | `hybrid` or `bm25` |
| `embedder.distracted` | a look-alike passage that does not answer was retrieved in its place | another embedder, a reranker |
| `embedder.meaning` | neither the chunk nor the quote alone is found, and keywords don't help | another embedder |

**The retriever lost it**: the search method, not the vectors.

| Cause | What happened | Typical fix |
|---|---|---|
| `retriever.rewrite` | `multi_query` or `hyde`: the plain question finds it, the rewritten one does not | the base retriever, without the rewriting |
| `retriever.child_split` | `parent_child`: the whole chunk would be found, the search over its small children does not find it (the evidence says whether one child holds the whole quote) | larger children, or the base on whole chunks |
| `retriever.keyword_only` | BM25 misses it, dense search finds it | `dense` or `hybrid` |
| `retriever.sparse_only` | the sparse encoder misses it, dense search finds it | `dense` or `hybrid` |
| `retriever.fusion` | one half of hybrid finds it, the merged list does not | other hybrid weights, or one half alone |
| `retriever.crowded` | near-duplicate chunks fill the retrieved list | remove duplicates |

**Your own pipeline lost it** (chapter 22): ragcourt cannot see inside your system.

| Cause | What happened | Typical fix |
|---|---|---|
| `retrieval.not_found` | a chunk holds the quote and your system does not return it | look at how your system embeds and searches |

**The ranking lost it**: it was retrieved, but not in the top k.

| Cause | What happened | Typical fix |
|---|---|---|
| `ranking.reranker_demoted` | it was in the top k before the reranker, not after | no reranker, or another one |
| `ranking.distracted` | the look-alike passage ranks above it | a reranker |
| `ranking.duplicates` | near-duplicates take the top k | remove duplicates |
| `ranking.diversified` | `mmr`: its base had it in the top k, and pushing near-duplicates down pushed it out | a higher `lambda_mult`, or the base |
| `ranking.not_rescued` | retrieved below k, and nothing lifted it | a reranker, or a larger k |

The exact condition of each is in [the blame reference](../docs/blame.md#the-causes).

## The probes: how causes are told apart

To separate "the chunk is too long" from "the embedder doesn't understand", ragcourt measures a few more
things for each miss:

- the **quote embedded alone**: is it retrieved when it isn't surrounded by other text? (diluted, or
  meaning)
- the chunk's **rank with BM25**: do the exact words find it? (exact words, or meaning)
- the chunk's **rank with dense search**: does meaning find what BM25 missed? (keyword only)
- the quote's **position in tokens** inside its chunk: past the embedder's limit? (over limit)
- the chunk's rank with **every embedder** measured in step 1
- ranks **before and after the reranker**
- **near-duplicates** from the audit, and for distractor questions the **look-alike passage**
- for a retriever that wraps another (`mmr`, `parent_child`, `multi_query`, `hyde`), the chunk's rank with
  its **base** alone, and for `parent_child` whether one of the chunk's **children** holds the quote

Here is the same miss seen three ways, with ragcourt's own rules:

```python
from dataclasses import replace

from ragcourt.core.blame import MEANINGS, cause
from ragcourt.core.blame.facts import Facts
from ragcourt.types import Chunk
from ragcourt.types.questions import Question

text = "intro " * 20 + "The answer is here, plainly stated. " + "tail " * 20
start = text.index("The answer")
question = Question("q", "Where is it?", "paraphrase", "d.md", start, start + 35, text[start : start + 35])
chunks = [Chunk("d.md", 0, 0, len(text), text), Chunk("d.md", 1, 0, 10, text[:10])]
# Chunk 0 holds the quote, but dense search retrieved only chunk 1, and k = 1.
missed = Facts(
    question,
    chunks,
    retrieved=(1,),
    final=(1,),
    k=1,
    retriever="dense",
    reranker="none",
    chunk_tokens=[60, 2],
    quote_tokens=7,
)

assert cause(replace(missed, quote_alone_reaches=True))[0] == "chunker.diluted"  # alone, it is found
assert cause(replace(missed, bm25_rank=2))[0] == "embedder.exact_words"  # the words find it
assert cause(missed)[0] == "embedder.meaning"  # nothing finds it
assert MEANINGS["embedder.meaning"] == "the embedder does not connect the question to its answer"
```

## Reading a cause

The recorded demo run (k = 1) has three misses, all of one cause:

```text
5409d6e92745 [keyword] job timeout old heartbeat
  quote (queues.md): If a worker is killed, its heartbeats stop, and after the job timeout the sweeper sees a running job with an old heartbeat and returns it to the queue as [...]
  cause: ranking.not_rescued, indicated
  evidence: retrieved at rank 2, below k = 1; no reranker
  fix: a reranker that lifts it, or a larger k; measured here, and it misses the top k there too: reranker llm
```

The chunk was found, second; only the first counted. The fix is a reranker, and the run measured one:
here it did not help (`indicated`), while for the two other misses it did (`confirmed`). Chapter 18 is
what those two words mean, and how to read the stage-by-stage losses of a whole run.

**Next:** [confirmed or indicated, fixes and ceilings](18-confirmed-and-ceilings.md).
