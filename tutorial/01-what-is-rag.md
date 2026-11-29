# 1. What RAG is, and why retrieval fails

**What you will learn**

- what retrieval-augmented generation is, and why it exists;
- the four stages of a retrieval pipeline;
- the ways each stage can lose an answer;
- what ragcourt does about it.

## A model that has not read your documents

A language model knows what was in its training data. It has never read your product's documentation,
your company's runbooks or last week's meeting notes. Ask it "how long does Larkspur wait before retrying
a failed job?" and it can only guess.

**RAG** (retrieval-augmented generation) answers a question about *your* documents in two moves:

1. **Retrieve**: find the few passages of your documents that hold the answer.
2. **Generate**: give those passages to a language model with the question; it writes the answer from
   them.

```text
question ──► retrieve ──► "The first retry waits 10 seconds, and each later retry waits
                           three times as long as the one before"  ──► model ──► "10 seconds,
                                                                                   then 30, then 90."
```

If step 1 brings back the wrong passages, step 2 cannot answer well, however good the model is: it
either says it does not know or, worse, makes something up. Most RAG failures are retrieval failures.
ragcourt is about step 1: it measures how well your retrieval finds the right passages, and tells you why
it fails when it does.

## The retrieval pipeline

Retrieval is itself four stages, and each can lose the answer:

```text
your documents
   │  1. chunker   cuts each document into pieces ("chunks")
   ▼
chunks
   │  2. embedder  turns every chunk (and later the question) into a vector of numbers
   ▼
vectors
   │  3. retriever finds the 50 chunks most likely to answer the question
   ▼
50 candidates
   │  4. reranker  re-orders them, so the best few come first
   ▼
the top k chunks (k = 5 by default) go to the language model
```

A **pipeline** is one choice for each stage, for example *markdown chunker · nomic-embed-text embedder ·
hybrid retriever · no reranker*. There are many choices at every stage (chapters 4 to 8), and which one
is best depends on your documents and your questions. Blog posts and public leaderboards were measured on
someone else's text.

## How an answer gets lost

- The **chunker** cut the answer in half, or buried it in a long chunk about something else.
- The chunk is longer than the **embedder** can read, and the answer sits in the part it never read.
- The **embedder** does not see that the question and the answer mean the same thing, or blurs an exact
  name like `max_inflight`.
- The **retriever** searched by meaning when the question needed exact words, or the other way round.
- A passage that *looks* like the answer, but is not, took its place.
- The **reranker** pushed the right chunk out of the top k.
- Near-duplicate chunks filled the top k, so there was no room for the answer.

Each of these needs a different fix. Knowing that "recall is 0.71" does not tell you which one you have.

## What ragcourt does about it

1. It writes test questions about your documents, each with a **gold answer**: an exact quote from your
   text (chapters 10 and 14).
2. It runs many pipelines on those questions and measures how often each one returns the quote
   (chapters 11 and 16).
3. It says which pipeline is best, and whether "best" is real or luck (chapter 12).
4. For every question the best pipeline still misses, it says which stage lost it, by what mechanism, and
   what would fix it (chapters 17 and 18).

Everything runs with local models on your machine by default; nothing is sent anywhere you did not
configure.

## How this tutorial is built

Part 1 (chapters 1 to 12) explains RAG retrieval from zero: what you need to know before building RAG at
all. It uses ragcourt's own code for small examples, but the ideas hold for any RAG system. Part 2
(13 to 18) is how ragcourt measures. Part 3 (19 to 25) is making it yours: models, settings, your own
stages, doctor, files and privacy. Part 4 is what real runs showed, and a glossary.

**Next:** [install ragcourt and see it work](02-install-and-first-run.md).
