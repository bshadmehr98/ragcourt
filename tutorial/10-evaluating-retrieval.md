# 10. Evaluating retrieval: test questions and gold answers

**What you will learn**

- why you need questions whose answers you know before you can compare anything;
- why a gold answer should be an exact quote, a span of the document, not a chunk;
- when a chunk counts as a hit;
- what makes a test question good or useless.

## You cannot compare what you do not measure

"Pipeline A feels better" is not a measurement. To compare retrieval pipelines you need a set of
**test questions**, each with its **gold answer**: what the retriever should bring back. Then each
pipeline answers every question, and you count how often it brought the gold answer back, and how high.

Where test questions come from:

- **Your users' real questions**, with the passage that answers each: the best, when you have them.
- **Written by a model** from your documents: fast and plentiful, but they must be checked hard (below).
- **A public dataset** with gold answers: useful to test a tool, but it is someone else's text.

ragcourt writes questions with a local model and checks them, and takes your own too (both in
chapter 14).

## Gold answers are spans

A common way to mark the gold answer is "chunk 17 answers this". That ties the test set to one chunker:
change the chunk size and chunk 17 is something else, so you cannot compare chunkers on it.

ragcourt's gold answer is an **exact quote**: one to three sentences copied from the document. Its
position is found by code (exactly, or with spaces and line breaks ignored), so the gold answer is a
**span** of the document (chapter 3), whatever the chunking. A quote that is not found in the document
drops its question: a gold answer you cannot point at is not gold.

A chunk is a **hit** for a question when its span holds the **whole** quote.

```python
from ragcourt.core.relevance import is_hit
from ragcourt.types import Chunk
from ragcourt.types.questions import Question

text = "Every running job has a timeout. The default timeout is 300 seconds. A job can set its own."
start = text.index("The default")
question = Question(
    "q1",
    "What is the default job timeout?",
    "numeric",
    "timeouts.md",
    start,
    start + 35,
    text[start : start + 35],
)

whole = Chunk("timeouts.md", 0, 0, 69, text[:69])  # holds the whole quote
cut = Chunk("timeouts.md", 1, 0, 50, text[:50])  # ends inside it
assert question.quote == "The default timeout is 300 seconds."
assert is_hit(whole, question) and not is_hit(cut, question)
```

Because gold is a span, every chunker is judged on the same questions, and a quote cut across a chunk
boundary is visible as exactly that (`chunker.split`, chapter 17). For partial credit, the token metrics
of chapter 11 count how much of the quote a chunk holds.

## What makes a question useless

A model writing questions makes predictable mistakes, and a bad question makes a bad measurement:

- **The quote does not answer it**, or the question is not a real question ("max_inflight"). It measures
  nothing.
- **It can be answered from memory.** If the model already knows the answer without your documents ("What
  does HTTP 404 mean?"), the question tests the model, not your retrieval. ragcourt asks the writer to
  answer each question *without* the documents, and drops the question when it gets the fact right.
- **It is not of the kind it claims.** A "negation" question with no negation in it, counted as hard,
  would blame the embedder for the writer's mistake.
- **It is a duplicate** of another question, so one passage counts twice.

## One mixed set hides weaknesses

One average over mixed questions cannot say *what* a pipeline is bad at. An embedder that is fine on
paraphrases and blurs every identifier can score the same as one that does the reverse. So questions are
better written by **kind**, each aimed at one known weakness: questions in other words (paraphrase),
search-box queries (keyword), rare exact terms, look-alike passages (distractor), negations, and numbers.
A leaderboard with one column per kind then says "this embedder loses exact identifiers" instead of one
blurred number. Chapter 14 shows ragcourt's six kinds.

## Dev and held-out

One more rule, explained in chapter 12: the questions used to *choose* a pipeline must not be the ones
used to *report* its score. ragcourt splits them once: a third **dev**, two thirds **held-out**.

**Next:** [the metrics, one by one](11-metrics.md).
