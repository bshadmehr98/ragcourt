# 6. Keyword search with BM25

**What you will learn**

- how keyword search scores a chunk, and why rare words count more;
- what BM25 finds that dense search misses, and the reverse;
- ragcourt's `bm25` retriever and its parameters.

## Search by words

Before embeddings, search engines matched **words**, and they still do it well. The classic scoring is
**BM25** (Okapi BM25). For each word of the question that a chunk contains, the chunk gets points:

- **more** when the word is **rare** across all chunks: `max_inflight` in one chunk says far more than
  `the` in all of them (this is the word's *inverse document frequency*);
- **more** when the word appears several times in the chunk, but with diminishing returns (`k1`, 1.2 by
  default, sets how fast the returns diminish);
- **less** when the chunk is long, since a long chunk contains many words by chance (`b`, 0.75 by
  default, sets how much length counts).

A chunk's score is the sum over the question's words. ragcourt's `bm25` lower-cases the text and matches
words made of letters, digits and `_`, so `max_inflight` is one word and `LARKSPUR_MAX_INFLIGHT` another.

```python
from ragcourt import stages

stages.load_builtins()
chunks = [
    "Set max_inflight to limit how many jobs a worker takes at once.",
    "The worker retries failed jobs later.",
    "Dashboards show the age of the oldest job.",
]
search = stages.find("retriever", "bm25").function(chunks, None, None)  # BM25 needs no vectors

assert search("what does max_inflight do", 3)[0][0] == 0  # the rare exact word decides
assert search("unrelated words", 3) == []  # no shared word: nothing is retrieved at all
ranked = [index for index, _ in search("worker jobs", 3)]
assert ranked == [1, 0]  # the shorter chunk first; chunk 2 has neither word
```

## What it is good and bad at

| | BM25 | Dense search (chapter 5) |
|---|---|---|
| exact identifiers, names, codes, numbers (`HMAC-SHA256`, `9187`) | finds them reliably | often blurs them |
| a short query of search terms (`retry delay seconds`) | good | good |
| a question in other words than the text ("How long until a failed job is tried again?") | misses it: no shared word | finds it |
| needs a model | no | yes, for every chunk and question |

Because each fails where the other succeeds, ragcourt's question kinds are built to show it: `exact_term`
and `keyword` questions favour BM25, `paraphrase` questions favour dense search (chapter 14). On the
FastAPI documentation (chapter 26), BM25 tied for the best overall score while scoring 0.02 on
paraphrased questions; only the per-kind columns showed it.

## In ragcourt

`bm25` is one of the default retrievers of step 3 of the search. It needs no embedder, so a pipeline with
`bm25` is written with `-` in the embedder's place: `markdown:size=512,overlap=64 | - | bm25 | none`. Its
parameters are set in a spec, `bm25:k1=1.5,b=0.5` ([stages](../docs/stages.md#retrievers)).

A learned cousin of BM25 is **sparse retrieval** (SPLADE): a small model gives each word of the
vocabulary a weight for a text, including words that are not in it but mean the same, and chunks are
ranked by the weights they share with the question. ragcourt has it as `sparse` (`pip install
'ragcourt[local]'`); like BM25 it uses no embedder.

BM25 is also one of the **probes** blame uses (chapter 17): when dense search misses a chunk that keyword
search finds, the cause is `embedder.exact_words`; when BM25 misses a chunk dense search finds, it is
`retriever.keyword_only`.

**Next:** [hybrid search: meaning and words together](07-hybrid-search.md).
