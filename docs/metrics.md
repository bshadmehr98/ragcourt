# Metrics, intervals and ties

## Words

- A chunk is a **hit** for a question when its span, in the quote's document, holds the whole gold
  quote.
- **k** (`[search] k`, 5) is how many chunks count as given to the language model; **depth** (50) is how
  many the retriever returns.
- **Tokens** here are **reference tokens**: words (runs of letters, digits and `_`) and single punctuation
  marks of the source text, the same for every embedder, so chunkers and embedders compare fairly. A
  token belongs to a chunk when it lies wholly inside its span.

## The metrics

Computed per question on the final ranked list (after the reranker), then averaged. Every metric is
computed and saved for every pipeline; `--metric` (or `[search] metric`) chooses the one the search
chooses and ranks by.

| Name | Per question | Rewards | Misses |
|---|---|---|---|
| `hit_at_k` | 1 if a hit is in the top k, else 0 | "would the model have seen the answer?"; its mean is the share answered | where in the top k the hit is; a chunk with most of the quote |
| `mrr` | 1 / the rank of the first hit within the depth, else 0 | putting the answer first | partial answers |
| `ndcg_at_k` | DCG of the top k over the best DCG this chunking allows; a chunk's gain is the share of the quote's tokens it holds, discounted by log₂(rank + 1) | partial answers and order together | — |
| `recall_at_k` | the share of the quote's tokens covered by the top-k chunks together | an answer split over two retrieved chunks | the noise read with it; large chunks win |
| `token_precision_at_k` | quote tokens in the top-k chunks over all tokens in them (overlaps counted once) | little text to read past | finding the answer at all |
| `token_iou_at_k` | quote tokens covered over the union of the quote's tokens and the top-k chunks' tokens | the top k being exactly the quote | — |
| `recall_at_budget` (default) | read the ranked chunks in order until `budget_tokens` (400) tokens have been read, the last one cut at the budget; the share of the quote's tokens read | putting the answer in little text | — |

`ndcg_at_k`'s ideal is the best k chunks of the same chunking in the quote's document; for your own
pipeline without `@pipeline_chunks`, a chunk that holds the whole quote.

**Why `recall_at_budget` is the default.** With `hit_at_k` or `recall_at_k`, the biggest chunks always
win: a whole document holds every quote. A language model's context is not free. With a fixed budget a
chunker wins only by putting the answer in less text, so chunk sizes compare fairly.

## A worked example

The document is `a b c d e f g h i j`; the gold quote is `c d e`. The pipeline returned chunk 1 = `a b c`,
then chunk 2 = `c d e f`. k = 2, budget 4 tokens.

```python
from ragcourt.core.metrics import Ranking, all_metrics
from ragcourt.core.relevance import token_map
from ragcourt.types import Chunk
from ragcourt.types.questions import Question

text = "a b c d e f g h i j"
question = Question("q", "Q?", "keyword", "d.md", 4, 9, "c d e")
chunks = [Chunk("d.md", 0, 0, 5, "a b c"), Chunk("d.md", 1, 4, 11, "c d e f")]
m = all_metrics(Ranking(question, chunks, chunks, 2, 4), token_map({"d.md": text}))

assert m["hit_at_k"] == 1.0  # chunk 2 holds the whole quote and is in the top 2
assert m["mrr"] == 0.5  # the first hit is at rank 2
assert m["recall_at_k"] == 1.0  # every quote token is in the top 2
assert round(m["token_precision_at_k"], 2) == 0.5  # 3 of the 6 distinct tokens returned are quote tokens
assert round(m["token_iou_at_k"], 2) == 0.5  # 3 shared, 6 in either
assert round(m["recall_at_budget"], 2) == 0.67  # 4 tokens read (a b c d): 2 of the 3 quote tokens
```

## Held-out only

Questions are split once into **dev** (a third) and **held-out** (two thirds) per category
([questions](questions.md#the-split)). Each step of the search chooses its pipeline on dev questions;
every number in a leaderboard, every interval and every blame is computed on held-out questions, so
choosing the best of many does not flatter the reported score.

## The overall score

Each category gets its mean; **overall** is the mean of the category means, so every category weighs the
same whatever its size. Categories too few to rank are left out of it (below).

## Intervals

Every mean comes with a **95% interval** from a bootstrap: the held-out questions of a category are drawn
again at random, with replacement, as many as there are, and the mean recomputed, `resamples` (2,000)
times; the interval runs from the 2.5th to the 97.5th percentile of those means. The overall interval
resamples inside each category and averages, as the overall score does. The draws are seeded (the seed and
the category's name), so the same run gives the same interval. Printed `0.62 [0.50, 0.78]`.

## Ties: "no significant difference"

Two entries are compared **paired**: on each bootstrap draw, the difference between them is computed on
the same drawn questions. If the 95% interval of that difference contains 0, they cannot be told apart.

- Every entry is compared with the top entry this way; those it cannot be told from are marked `=`.
- When the second entry is tied with the top, the board says `No significant difference between … : no
  winner.` Otherwise `Winner: …`.
- **Category leaders**: when another entry is separably better than the top on one category, the board
  says `On <category>, <entry> leads (separably).`

## The smallest difference

Per category, half the width of the paired interval of the top two entries:
`Smallest difference these questions can tell apart: keyword 0.30, paraphrase 0.17`. Differences smaller
than that cannot be seen with these questions; more questions (`--questions N`) narrow it.

## Too few to rank

A category with fewer than `min_held_out` (30) held-out questions is printed with its count
(`exact_term: too few to rank (3 held-out questions).`) and left out of the overall score and of the
ties. When **every** category is too few, all are used for the overall, the board is marked
**indicative** and names no winner, as every board of a quick look does.

## Choosing on dev

At each step the search keeps the entry with the best overall score on dev questions. Among the entries
tied with it on dev (paired, as above), it keeps the cheaper in money (an unknown cost counts as the most
expensive), then the higher on dev, then the one giving the language model fewer tokens per question,
then the first listed, and says so:

```text
Chosen for the next step (on dev questions): … (tied on dev with 2 more; kept the cheaper, then the higher on dev, then the smaller)
```

Under the board, a `Note:` says when held-out questions show the choice separably behind the top (the
dev questions were too few to see it), and when the choice is separably behind another entry of its step
on one category:

```text
Note: on paraphrase questions this choice scores 0.02, separably below markdown:size=512,overlap=64 |
mxbai-embed-large | dense | none (0.22). If those questions matter to you, prefer it.
```

## Costs

Measured for every pipeline and kept in `results.json` ([files](files.md#resultsjson)): chunks embedded,
chunk sizes (median, 95th percentile; measured or estimated), reference tokens in the top k per question,
latency per question (p50, p95, embeddings excluded), the time to build the index, the money cost (local
models cost nothing; an endpoint without a price is unknown, never zero), and how many reranker calls
failed.
