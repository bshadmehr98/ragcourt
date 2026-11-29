# Blame: why a question was missed

A **miss** is a held-out question with no hit in the chosen pipeline's top k. For every miss, `rank`
gives one **cause**: a stage and a mechanism (`chunker.split`), with the **evidence** (numbers from the
run), an **evidence level** (`confirmed` or `indicated`) and a **fix**. It is arithmetic on spans, ranks,
scores and a few extra measurements, the **probes**; no model is asked. `ragcourt explain` prints them
([command line](cli.md#explain)); `results.json` keeps them ([files](files.md#resultsjson)).

```text
bd990271dcae [paraphrase] How does the system handle tasks that are supposed to execute sequentially?
  quote (queues.md): Jobs that must run one after another should be enqueued one after another, …
  cause: ranking.not_rescued, confirmed
  evidence: retrieved at rank 2, below k = 1; no reranker
  fix: a reranker that lifts it, or a larger k: with reranker llm it reaches the top k (measured in this run)
```

(From the recorded run `ragcourt demo` replays, made with k = 1.)

## The causes

The checks run in this order; the first that holds is the cause, and every later one that also holds is
printed as `also seen`. When none holds, the cause is `ranking.not_rescued` if the chunk holding the
quote was retrieved, else `embedder.meaning` (`retrieval.not_found` for your own pipeline). So every miss
has exactly one cause.

"The chunk" below is the chunk that holds the whole quote (the best ranked one, when several do).

**Stage `chunker`: no chunk holds the whole quote, or the one that does hides it**

| Cause | Holds when | Evidence | Fix it suggests |
|---|---|---|---|
| `chunker.too_small` | no chunk holds the quote, and the quote has more tokens than the largest chunk | the quote's size and the largest chunk's | a chunker with larger chunks |
| `chunker.split` | no chunk holds the quote, every character of it is in some chunk, and a chunk ends inside it | the words on each side of the cut | a chunker that keeps this passage whole |
| `chunker.dropped` | no chunk holds the quote, and some of its characters are in no chunk at all (the chunker skipped text) | how many characters are in no chunk | a chunker that keeps all of the text |
| `chunker.over_limit` | the chunk exists, and the quote ends past the embedder's input limit inside it (not for `bm25` or `sparse`) | the quote's last token position in its chunk, and the limit | a smaller chunk size, or an embedder with a longer input limit |
| `chunker.diluted` | the chunk exists and was not retrieved (not `bm25` or `sparse`), but the quote embedded **alone** scores at least as high as the last retrieved chunk | the chunk's size | a smaller or section-aware chunker |

**Stage `embedder`: the chunk exists, and dense or hybrid search did not retrieve it** (only when the
retriever, or a wrapper's base, searches by vectors, and a wrapper's base did not find the chunk itself:
otherwise the loss is the wrapper's own cause below)

| Cause | Holds when | Evidence | Fix it suggests |
|---|---|---|---|
| `embedder.exact_words` | the retriever is `dense`, BM25 on the same chunks retrieves the chunk, and dense search does not | BM25's rank; the term of an `exact_term` question | hybrid retrieval, or an embedder that finds exact terms |
| `embedder.distracted` | chunks of the question's look-alike passage (a `distractor`) were retrieved | the look-alike's rank | a reranker, or an embedder that ranks the answer above its look-alike |
| `embedder.meaning` | neither the chunk nor the quote alone is retrieved, and BM25 does not find it either | the chunk's rank under every embedder of step 1 | another embedder (or "no tested embedder connects this question to its answer") |

**Stage `retriever`: the search method, not the vectors**

| Cause | Holds when | Evidence | Fix it suggests |
|---|---|---|---|
| `retriever.rewrite` | the retriever is `multi_query` or `hyde`, it misses the chunk, and its base retriever with the question itself retrieves it (whatever else holds) | the base's rank, and what was searched instead | the base retriever, without the rewriting |
| `retriever.child_split` | the retriever is `parent_child`, it misses the chunk, and the base on whole chunks retrieves it (whether or not a child holds the whole quote) | the base's rank, and whether a child holds the quote | a larger `child_size`, or the base on whole chunks |
| `retriever.keyword_only` | the retriever is `bm25`, it misses the chunk, and dense search (with the chosen embedder, or one of step 1) retrieves it | dense search's rank | dense or hybrid retrieval |
| `retriever.sparse_only` | the retriever is `sparse`, it misses the chunk, and dense search (with the chosen embedder, or one of step 1) retrieves it | dense search's rank | dense or hybrid retrieval |
| `retriever.fusion` | the retriever is `hybrid`, it misses the chunk, and its dense or its BM25 half retrieves it | both halves' ranks | other fusion weights, or the half that finds it |
| `retriever.crowded` | it misses the chunk, and more than half of what it retrieved are near-duplicates (audit `duplicate.near`) | how many | removing the near-duplicates |

**Stage `retrieval`: only for your own pipeline**

| Cause | Holds when | Evidence | Fix it suggests |
|---|---|---|---|
| `retrieval.not_found` | your pipeline does not return the chunk (or its chunks are not listed and none returned holds the quote) | BM25's rank over your chunks, when they are listed | look at how your pipeline embeds and searches |

**Stage `ranking`: retrieved, but below k in the end**

| Cause | Holds when | Evidence | Fix it suggests |
|---|---|---|---|
| `ranking.reranker_demoted` | it was in the top k before the reranker, and below k after | its ranks before and after | no reranker, or another one |
| `ranking.distracted` | chunks of the look-alike passage rank above it | both ranks | a reranker |
| `ranking.duplicates` | more than half of the top k are near-duplicates | how many, and its rank | removing the near-duplicates |
| `ranking.diversified` | the retriever is `mmr`, its base retriever had the chunk in the top k, and the re-ordering put it below | its rank in the base list and after MMR, and the chunks MMR preferred | a higher `lambda_mult`, or the base retriever |
| `ranking.not_rescued` | it was retrieved below k and nothing lifted it | its rank, and whether there was a reranker | a reranker that lifts it, or a larger k |

## The probes

To tell causes apart, a few more things are measured for each miss, all through the cache and used only
for diagnosis, never in a score:

| Probe | Tells apart |
|---|---|
| the quote embedded alone, compared with the score of the last retrieved chunk | `chunker.diluted` from `embedder.meaning` |
| the chunk's rank by BM25 on the same chunks | `embedder.exact_words` from `embedder.meaning` |
| the chunk's rank by dense search with the chosen embedder | `retriever.keyword_only`, `retriever.fusion` |
| the quote's last token position in its chunk, counted by the embedder (only for chunks at the limit) | `chunker.over_limit` |
| the chunk's rank under every embedder of step 1 (from the search) | `retriever.keyword_only`; the evidence of `embedder.meaning` |
| ranks before and after the reranker | the `ranking` causes |
| near-duplicates (the audit's `duplicate.near` with your `[audit]` thresholds) | `retriever.crowded`, `ranking.duplicates` |
| the chunks of a distractor's look-alike passage | `embedder.distracted`, `ranking.distracted` |
| the chunk's rank by a wrapper retriever's base on the same chunks (one more search, no model call) | `retriever.rewrite`, `retriever.child_split`, `ranking.diversified` |
| whether a child of the chunk holds the whole quote (cut as `parent_child` cuts it) | `retriever.child_split` |

## Confirmed or indicated

The fix comes from the measurements the search already made: each step varies one stage, so the run
holds pipelines that differ from the chosen one in one stage.

- **`confirmed`**: a pipeline measured in this run that differs from the chosen one **only in the blamed
  stage** has the question in its top k. The fix names it:
  `… : with reranker llm it reaches the top k (measured in this run)`. For `chunker.over_limit` a
  different embedder counts as the blamed stage too.
- **`indicated`**: the probes point to the cause, but no such pipeline found the question. The fix says
  which of the measured alternatives also miss it (`measured here, and it misses the top k there too:
  retriever dense, retriever hybrid`), or, when one that differs in one more stage finds it, names it
  with `(another stage differs too)`, or, when nothing was measured, says `not measured` and gives the
  flag that would measure it (`ragcourt rank DOCS --chunkers …`).

For **your own pipeline**, `confirmed` means a pipeline ragcourt measured in the same run finds the
question (the search's choice is named first). That shows the question can be found on your documents,
not which stage of your system lost it, and the fix says it differs in more than one stage.

The summary prints the share of confirmed blames. More candidates per step means more confirmed causes.

## Ceilings

For the chosen pipeline, on held-out questions, per category and overall:

| Column | The share of questions… |
|---|---|
| `chunker` | with no `chunker` cause: their answer is whole and readable in some chunk |
| `retrieval` | with no `chunker`, `embedder`, `retriever` (or `retrieval`) cause: also retrieved within the depth |
| `hit@k` | with no cause at all: in the top k |

```text
group       questions  chunker  retrieval  hit@k
overall            45     1.00       0.96   0.82
paraphrase          8     1.00       0.75   0.13
```

Each column can only go down from left to right, and each drop is the share lost to that stage. Above (a
real run on 25 pages of the Kubernetes docs), the chunker lost nothing, retrieval 4% and ranking 14%: a
reranker is the thing to try. Paraphrase questions lose a quarter already at retrieval: an embedder or
retriever problem. The overall row pools every held-out question, so it is not the mean of the rows below.

## Seeing one miss in its text

`ragcourt explain --show ID` prints one miss with the quote between « and » in its surroundings and the
chosen chunking's boundaries marked:

```text
⟦59⟧Larkspur Docs · version 3.2

# Timeouts

«Every running job has a timeout.» When a job runs longer than its timeout, Larkspur stops it and records
the attempt as failed. …
```

[One question](one-question.md) follows such a miss from its document to its blame.

## The rule order in code

```python
from dataclasses import replace

from ragcourt.core.blame import cause
from ragcourt.core.blame.facts import Facts
from ragcourt.types import Chunk
from ragcourt.types.questions import Question

text = "intro " * 20 + "The answer is here, plainly stated. " + "tail " * 20
start = text.index("The answer")
question = Question("q", "Where?", "paraphrase", "d.md", start, start + 35, text[start : start + 35])
chunks = [Chunk("d.md", 0, 0, len(text), text), Chunk("d.md", 1, 0, 10, text[:10])]
# Chunk 0 holds the quote; dense search retrieved only chunk 1, so the answer was lost before ranking.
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

assert cause(replace(missed, quote_alone_reaches=True))[0] == "chunker.diluted"  # the quote alone is found
assert cause(replace(missed, bm25_rank=2))[0] == "embedder.exact_words"  # keyword search finds it
assert cause(missed)[0] == "embedder.meaning"  # nothing finds it
```
