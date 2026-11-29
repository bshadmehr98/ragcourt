# 16. Ranking: the plan, the greedy search and the leaderboards

**What you will learn**

- what `ragcourt rank` shows before it calls any model;
- why it searches greedily, one stage at a time, and what that costs;
- how to read a leaderboard and the notes under it;
- how to choose what to compare, and how long a run takes.

```text
ragcourt rank my_docs/
```

## The plan comes first

Before any model is called, `rank` prints:

- each **role** (writer, judge, embedders, reranker): its model, where that choice came from (built-in
  default, `ragcourt.toml`, or a flag), what it does and what it is shown;
- the **steps** and what each one compares;
- an **estimate**: minutes (from speeds measured on an 8 GB GPU), texts to embed, reranking calls, and the
  money cost (local models cost nothing).

From an offline run with the fakes:

```text
step           what
-------------  ------------------------------------------------------------------------------------------------------
1. questions   write up to 36 questions of 36, about 432 model calls
2. embedders   fake-embed, fake; recursive:size=200,overlap=20, dense, no reranker
3. chunkers    recursive:size=200,overlap=20, fixed:size=60,overlap=0, markdown:size=300,overlap=0; the best embedder
4. retrievers  dense, bm25, hybrid, hybrid:fusion=convex,alpha=0.5, mmr:base=dense,lambda_mult=0.7; the best chunker and embedder
5. rerankers   none, llm; the best so far

About 5 minutes, estimated from measured speeds (less with a warm cache).
Up to 323 texts to embed and 36 reranking calls. Local models cost nothing.
```

Under it come the **prefixes** each embedder puts before a question and a chunk; any stage that calls a
chat model (`multi_query`, `hyde`, `llm_boundaries`) with its model, its prompt file and what the model is
shown; and any model that would run inside ragcourt (`st`, `cross-encoder`, `colbert`, `sparse`) with
whether it is already on your machine, and if not where it would come from and its size.

Then it asks `Start this run?`. A model still to download is asked about next; answer no and nothing
runs. `--yes` skips the question (and is needed where there is no terminal to
answer, such as CI). Then it checks every Ollama model it needs is installed, before writing a single
question.

## Why not try every combination?

The defaults alone, three embedders × five chunkers × five retrievers × two rerankers, make 150
pipelines, each embedding all your chunks and answering hundreds of questions. Instead ragcourt searches **greedily**, one stage at a
time, keeping the best so far:

| Step | Varies | Keeps fixed |
|---|---|---|
| 1. embedders | every embedder | the first chunker, `dense`, no reranker |
| 2. chunkers | every chunker | the best embedder, `dense`, no reranker |
| 3. retrievers | `dense`, `bm25`, `hybrid`, `hybrid:fusion=convex,alpha=0.5`, `mmr:base=dense,lambda_mult=0.7` | the best chunker and embedder |
| 4. rerankers | none and each reranker | the best of everything above |

With the defaults that is 3 + 5 + 5 + 2 = 15 board entries, 12 distinct pipelines (each step's choice
comes back as one entry of the next), instead of 150. The cost: a combination that only shines together (say a tiny chunker with one particular embedder) can be
missed. Embedders go first because they change everything else's numbers the most.

At each step the best is **chosen on dev** questions and the **leaderboard** shows held-out results
(chapter 12). Because each step changes one stage, the run also holds the alternatives blame needs to
*confirm* a cause (chapter 18).

## Reading a leaderboard

From the recorded run `ragcourt demo` replays (real local models, 13 short documents, k = 1), the
retriever step. The board is trimmed here: of its five kinds of question only two columns are shown, and
the lines under it for the other three kinds (too few to rank) and the smallest differences are left out;
`ragcourt demo` prints it whole.

```text
Leaderboard: retrievers (recall_at_budget, held-out)
====================================================
   pipeline                                                           overall            negation           paraphrase
-  -----------------------------------------------------------------  -----------------  -----------------  -----------------
   recursive:size=512,overlap=64 | mxbai-embed-large | hybrid | none  0.94 [0.87, 1.00]  0.83 [0.50, 1.00]  0.89 [0.67, 1.00]
=  recursive:size=512,overlap=64 | mxbai-embed-large | dense | none   0.91 [0.82, 1.00]  0.67 [0.33, 1.00]  0.89 [0.67, 1.00]
   recursive:size=512,overlap=64 | - | bm25 | none                    0.86 [0.76, 0.94]  0.83 [0.50, 1.00]  0.47 [0.14, 0.78]
Every category has too few held-out questions to rank: these numbers are indicative; no winner.
negation: too few to rank (6 held-out questions).
paraphrase: too few to rank (9 held-out questions).
Chosen for the next step (on dev questions): recursive:size=512,overlap=64 | mxbai-embed-large | hybrid | none (tied on dev with 2 more; kept the cheaper, then the higher on dev, then the smaller)
```

- A **pipeline** is written `chunker | embedder | retriever | reranker` (`-` for no embedder: BM25 needs
  none).
- Each cell is the mean and its 95% interval; one column per kind of question; **overall** is the mean of
  the kinds.
- `=` marks entries tied with the top. The last row has no `=`: it is clearly behind (look at `bm25` on
  paraphrase questions, 0.47: chapter 6 in one number).
- Here every kind has under 30 held-out questions, so the board is **indicative** and names no winner.
  On your documents with 90 questions per kind, the line is `Winner: …` or `No significant difference
  between … : no winner.`
- The chosen pipeline can differ from the top row: it was chosen on dev questions, the table shows
  held-out ones, and they are tied. If held-out questions show the choice clearly behind, a `Note:` says
  so, and another names any kind of question the choice fails (chapter 12). Read the notes.

## After the four steps

- **Chosen pipeline**: your answer, the last step's choice.
- **Ceilings** and **why questions were missed** (chapters 17 and 18).
- The share of blames confirmed by a measured alternative.
- `.ragcourt/runs/<run-id>/results.json` with everything, and `report.html` with `--html` or
  `ragcourt report` ([files](../docs/files.md#resultsjson)).

## Choosing what to compare

```text
ragcourt rank my_docs/ --embedders nomic-embed-text,bge-m3
ragcourt rank my_docs/ --chunkers "markdown;sentence:size=200;recursive:size=1024,overlap=128"
ragcourt rank my_docs/ --retrievers dense,hybrid --rerankers llm
ragcourt rank my_docs/ --metric hit_at_k --k 3
ragcourt rank my_docs/ --quick                  # a quick look: 20 per kind, minutes, no winner named
ragcourt rank my_docs/ --questions 150          # more questions per kind: narrower intervals
```

Chunker specs carry commas, so they are separated by `;`. In the other lists a `key=value` after a comma
(even `model=qwen3:4b`) stays with the spec before it: `--retrievers 'dense,mmr:base=dense,lambda_mult=0.5'` is two retrievers.
The default retriever step tries five: `dense`, `bm25`, `hybrid`, `hybrid:fusion=convex,alpha=0.5` and
`mmr:base=dense,lambda_mult=0.7`. The others (`parent_child`, `multi_query`, `hyde`, `sparse`; chapter
7) are tried when you name them. The same lists can live in `ragcourt.toml`
(chapter 20). Every flag is in [the command-line reference](../docs/cli.md#rank).

**A quick look** (`--quick`) writes 20 questions per kind. With so few, every board is indicative and names
no winner, but the misses, their causes and the ceilings are all there, in minutes. The full run, the same
command without `--quick`, reuses those questions and writes the rest.

## How long it takes

Measured on an 8 GB GPU with the defaults (chapter 26): about 2 minutes for a dozen short pages with a few
questions per kind, about 70 minutes for 160 pages of documentation (FastAPI's) with the full 540
questions: 44 minutes writing questions, 4 minutes embedding, 20 minutes for the `llm` reranker. The plan
shows the estimate before anything starts. Later runs reuse the questions and the cached embeddings: the
FastAPI run again took about 22 minutes, nearly all of it the reranker; without `llm` in `--rerankers`, a
new chunker is measured in a minute or two.

A long run is never lost: Ctrl-C or a budget stop keeps every finished step, and `--resume` continues
(chapter 24).

**Next:** [why a question was missed: the twenty causes](17-why-questions-fail.md).
