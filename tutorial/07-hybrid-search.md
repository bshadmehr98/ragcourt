# 7. Hybrid search: meaning and words together

**What you will learn**

- why combining dense search and BM25 helps;
- reciprocal-rank fusion, the simple way to merge two ranked lists;
- ragcourt's `hybrid` retriever and its weights.

## Two lists, one answer

Dense search and BM25 fail in opposite places (chapter 6). **Hybrid search** runs both and merges their
results, so a chunk near the top of either list rises. The two lists cannot be merged by score: a cosine
similarity of 0.8 and a BM25 score of 12.3 are on different scales. So hybrid search merges by **rank**.

## Reciprocal-rank fusion

In **reciprocal-rank fusion** (RRF), each list gives each chunk `weight / (k + rank)`, rank 1 being the
top; a chunk's fused score is the sum over the lists. `k` (60, as in the original paper) keeps the top
few ranks from dominating: rank 1 gives 1/61, rank 2 gives 1/62, rank 10 gives 1/70.

```python
from ragcourt.stages.retrievers.hybrid import fuse

dense = [(0, 0.91), (1, 0.85), (2, 0.40)]  # (chunk, score): chunk 0 first by meaning
bm25 = [(2, 11.5), (0, 7.2)]  # chunk 2 first by words; chunk 1 shares no word
scores = fuse([dense, bm25], [1.0, 1.0], 60)

assert scores[0] == 1 / 61 + 1 / 62  # high in both lists
assert scores[2] == 1 / 63 + 1 / 61  # last by meaning, first by words
assert scores[1] == 1 / 62  # in one list only
assert sorted(scores, key=scores.get, reverse=True) == [0, 2, 1]
```

Chunk 0, second in BM25 but first by meaning, wins; chunk 2 climbs from last to second because the words
matched; chunk 1, found only by meaning, falls behind both.

## In ragcourt

`hybrid` is one of the default retrievers of step 3. It needs an embedder (for its dense half). Both
halves are taken to the same depth as the fused list (50), so any chunk in either list can be fused.

| Parameter | Default | Means |
|---|---|---|
| `k` | 60 | the constant of the fusion |
| `dense_weight` | 1.0 | how much the dense list counts |
| `bm25_weight` | 1.0 | how much the BM25 list counts |
| `fusion` | `rrf` | `rrf` adds `weight / (k + rank)`; `convex` scales each list's scores to 0..1 and adds them as `alpha × dense + (1 − alpha) × BM25` |
| `alpha` | 0.5 | with `fusion=convex`: how much the dense list counts |

To compare weightings, list them as retrievers:

```text
ragcourt rank my_docs/ --retrievers dense,hybrid,hybrid:dense_weight=2
```

A parameter after a comma stays with its spec, so `--retrievers 'dense,hybrid:dense_weight=2,bm25_weight=0.5'`
is two retrievers. The default search tries both fusions: `hybrid` and `hybrid:fusion=convex,alpha=0.5`.

## Around a search: wrappers

Some retrievers wrap another one, their **base** (`base=dense` by default), and change what it does:

| Retriever | What it does | Costs |
|---|---|---|
| `mmr` | re-orders the base's list so near-duplicates do not fill the top: each next chunk is the most relevant one that is least like those already chosen (`lambda_mult=0.7`; 1 keeps the base order) | nothing; in the default search |
| `parent_child` | cuts each chunk into small children, searches the children, and returns each chunk at the rank of its best child ("small-to-big"; `child=sentence` for sentence windows) | one more embedding of the children |
| `multi_query` | a chat model rewrites the question `n` ways (3); the question and every rewording are searched, and the lists fused | one chat call per question, kept |
| `hyde` | a chat model writes a short passage that would answer the question, and that passage is searched instead | one chat call per question, kept |

The chat model of `multi_query` and `hyde` sees only the question, never your documents or the answer.
What it wrote is kept in the results, and blame says when the rewriting lost a chunk the plain question
would have found (`retriever.rewrite`, chapter 17).

Hybrid search is often the safe choice when your users ask both ways: on the Kubernetes and FastAPI
documentation (chapter 26) BM25 and hybrid tied overall, but only hybrid kept working on paraphrased
questions. When hybrid misses a chunk that one of its halves found, blame says so:
`retriever.fusion` (chapter 17).

**Next:** [reranking: putting the best first](08-reranking.md).
