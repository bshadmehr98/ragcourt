# 18. Confirmed or indicated, fixes and ceilings

**What you will learn**

- when a cause is `confirmed` by a measurement, and when it is only `indicated`;
- where the fixes come from;
- ceilings: how much each stage costs a whole run, and which stage to work on first;
- how to see one miss on its own text.

## Confirmed or indicated

Every blame carries an **evidence level**:

- **`confirmed`**: a pipeline measured in this same run that differs *only* in the blamed stage has the
  question in its top k. The fix names it: `with retriever dense it reaches the top k (measured in this
  run)`. This is as close to proof as a measurement gets.
- **`indicated`**: the probes point to the cause, but no such pipeline found the question. The fix says
  so: `not measured`, with the command that would measure it, or `measured here, and it misses the top k
  there too` when the alternatives tried did not help.

When a measured pipeline that changes the blamed stage *and* one other finds the answer (`with retriever
hybrid and reranker none it reaches the top k (another stage differs too)`), that is strong evidence but
not a confirmation, so the level stays `indicated`.

Where the alternatives come from: the greedy search (chapter 16) varies one stage per step, so the run
already holds, for the chosen pipeline, neighbours that differ in one stage. More candidates per step mean
more confirmed causes. The summary of a run prints the share:

```text
67% of blames are confirmed by a measured alternative; the rest by probes.
```

(From the demo recording: two of its three misses were confirmed by the `llm` reranker measured in
step 4.) In the Kubernetes run of chapter 26, 38% were confirmed.

## Where the fixes come from

Each cause has a fix (the tables of chapter 17), and ragcourt fills it in from the run where it can:

| Fix says | Means |
|---|---|
| `…: with reranker llm it reaches the top k (measured in this run)` | confirmed: that change alone finds it |
| `…: with retriever hybrid and reranker none it reaches the top k (another stage differs too)` | indicated, but a measured pipeline close to yours finds it |
| `…; measured here, and it misses the top k there too: retriever dense, retriever hybrid` | indicated: what was tried does not help; look further |
| `… (not measured: ragcourt rank DOCS --chunkers … would measure it)` | indicated: nothing was tried; this command would |
| `no tested embedder connects this question to its answer` | `embedder.meaning`, and every embedder measured misses it |

## Ceilings: what each stage costs

For the chosen pipeline, on held-out questions, per kind and overall. From the Kubernetes run:

```text
group       questions  chunker  retrieval  hit@k
overall            45     1.00       0.96   0.82
paraphrase          8     1.00       0.75   0.13
```

Read left to right:

- **chunker**: the share of questions whose answer is whole in some chunk (no chunker cause).
- **retrieval**: the share also retrieved within the depth of 50 (no embedder or retriever cause).
- **hit@k**: the share that made the top k.

Each column can only go down, and each drop is the share lost to that stage. Above, the chunker loses
nothing, retrieval loses 4% and ranking loses 14%, so a reranker is the thing to try (and in that run it
was the one step with a clear winner). On paraphrase questions retrieval already loses a quarter: an
embedder or retriever problem, and only 1 in 8 reaches the top 5.

## One miss on its own text

`ragcourt explain --show ID` prints a miss with the quote between « and » in its document, and the chosen
chunking's boundaries marked (`⟦59⟧` where chunk 59 starts, `⟧` where a chunk ends). From an offline run
with the fakes on the bundled documents:

```text
⟦59⟧Larkspur Docs · version 3.2

# Timeouts

«Every running job has a timeout.» When a job runs longer than its timeout, Larkspur stops it and records
the attempt as failed. The default timeout is 300 seconds, and a job can set its own when it is enqueued.

## How a job is⟧ ⟦60⟧stopped
```

The quote is whole inside chunk 59, so the chunker is not to blame; the retriever never returned that
chunk. [One question, from its document to its blame](../docs/one-question.md) follows this miss through
every step.

## What to do with the results

1. Look at the **ceilings**: the biggest drop names the stage to work on.
2. Look at the **causes** of that stage, and their **fixes**; a `confirmed` fix is a measured one.
3. Measure the fix: `rank` again with that candidate (`--chunkers`, `--retrievers`, `--rerankers`); the
   questions and the cached embeddings are reused, so it is quick.
4. Read the **notes** under each board: a kind of question the choice fails may matter more to your users
   than the overall score.

**Next:** Part 3 begins: [models, roles and setup](19-models-and-setup.md).
