# 9. How much the model reads: k, depth and the context budget

**What you will learn**

- what k and depth are, and how they trade off;
- why the language model's context is a budget, and how big chunks spend it;
- `recall_at_budget`, the measure ragcourt ranks by, and why.

## k and depth

Two numbers decide how much of the retrieved list matters:

- **depth** (50 in ragcourt): how many candidates the retriever returns, and the reranker re-orders.
- **k** (5 by default): how many of them, from the top, are given to the language model in the end.

A chunk at rank 6 was found, but with k = 5 the model never reads it: for the user, it is as if it had
never been found. A larger k gives the answer more chances to be in, and gives the model more text to read
past, more cost and more time. ragcourt's blame tells the two apart: a chunk the retriever never returned
is a retrieval problem; one returned below k is a ranking problem (chapter 17).

```text
ragcourt rank my_docs/ --k 3          # measure as if your system gives the model 3 chunks
```

## The context budget

A language model's context is not free: every token it reads costs time and money, and a long context of
loosely related text makes answers worse, not better. So the real question is not "is the answer
somewhere in the top k?" but "is the answer in the **text the model reads**, given a budget?"

This changes how chunkers compare. Measured by "is the quote in the top 5?", the biggest chunks always
win: a chunker that returns each document whole has every answer in its top 5. Measured within a budget
of, say, 400 tokens, it loses: those 400 tokens are mostly not the answer.

## `recall_at_budget`

ragcourt's default metric reads the ranked chunks in order until 400 reference tokens have been read (the
last chunk is cut at the budget), and counts the share of the quote's tokens it read. A chunker wins only
by putting the answer in less text, near the top.

```python
from ragcourt.core.metrics import Ranking, all_metrics
from ragcourt.core.relevance import token_map
from ragcourt.types import Chunk
from ragcourt.types.questions import Question

text = "filler words " * 300 + "The first retry waits 10 seconds. " + "more filler " * 300
start = text.index("The first retry")
end = start + len("The first retry waits 10 seconds.")
question = Question("q", "How long is the first retry?", "numeric", "d.md", start, end, text[start:end])
tokens = token_map({"d.md": text})

whole = [Chunk("d.md", 0, 0, len(text), text)]  # a "chunker" that returns the document whole
small = [Chunk("d.md", 0, start - 20, start + 60, text[start - 20 : start + 60])]
for chunks in (whole, small):
    assert all_metrics(Ranking(question, chunks, chunks, 5, 400), tokens)["recall_at_k"] == 1.0

assert all_metrics(Ranking(question, whole, whole, 5, 400), tokens)["recall_at_budget"] == 0.0
assert all_metrics(Ranking(question, small, small, 5, 400), tokens)["recall_at_budget"] == 1.0
```

Both "chunkers" hold the answer in their top 5 (`recall_at_k` is 1 for both). Within 400 tokens, the
whole document gives nothing of the answer (it sits after 600 tokens of filler), the small chunk all of
it.

The budget is a setting, `[search] budget_tokens` (chapter 20); choose it near what your system really
gives the model. Ranking by another metric is a flag: `--metric hit_at_k` (chapter 11).

**Next:** [evaluating retrieval: test questions and gold answers](10-evaluating-retrieval.md).
