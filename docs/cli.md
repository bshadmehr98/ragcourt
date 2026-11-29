# The command line

```text
ragcourt [--version] [-h] COMMAND [options]
python -m ragcourt COMMAND [options]
```

| Command | Does | Contacts |
|---|---|---|
| [`demo`](#demo) | a live audit of the bundled documents and a recorded real run on them | nothing |
| [`setup`](#setup) | once per machine: recommend models, pull them after your yes, write `ragcourt.toml`, test the judge | Ollama |
| [`models`](#models) | show each role's model; `models set` changes one; `models test judge` | Ollama (to list and pull); the judge for its self-test |
| [`prompts`](#prompts) | list every prompt a model is given; `prompts show NAME` prints one | nothing |
| [`audit`](#audit) | check how chunkers cut your documents, by code | the embedder, only to count tokens |
| [`questions`](#questions) | write, reuse or resume the question set; `questions show` reads it | the writer and the judge |
| [`rank`](#rank) | the plan, the greedy search, leaderboards, blame, `results.json` | every role in the plan, printed first |
| [`explain`](#explain) | why each held-out question of a run was missed | nothing |
| [`report`](#report) | a run as one self-contained HTML file | nothing |
| [`doctor`](#doctor) | a model suggests (and may write) a chunker; it is measured | the doctor, the writer, the judge, an embedder |
| [`cache`](#cache) | `cache clear` deletes the cached embeddings | nothing |

`ragcourt COMMAND --help` prints the command's options and what it calls.

## Options every command takes

| Option | Default | Means |
|---|---|---|
| `--workdir DIR` | `.ragcourt/` in the current folder | where ragcourt keeps every file it writes ([files](files.md)) |
| `--config FILE` | `ragcourt.toml` in the current folder, if it exists | the settings file; a file named here must exist |
| `--stages DIR` | `ragcourt_stages/` in the current folder, if it exists | the folder of your own stages; a folder named here must exist |
| `--seed N` | `seed` from `ragcourt.toml`, else `0` | the seed of every random choice: passages, splits, bootstrap draws, model sampling (the `llm` reranker's one retry uses the seed + 1) |
| `-q`, `--quiet` | off | leave out legends and explanations under tables |
| `-h`, `--help` | | the command's help |

Before the command: `ragcourt --version` prints `ragcourt 0.1.0`.

**The current folder is the project.** `ragcourt.toml`, `ragcourt_stages/` and `.ragcourt/` are looked
for in the folder you run ragcourt from, not in the documents folder. Run it from a folder you trust
([privacy](privacy.md)).

**One ragcourt per working folder.** `audit`, `questions` (not `questions show`), `rank`, `doctor` and
`cache` hold the file `.ragcourt/lock` while they run; a second one in the same working folder is refused
(see [troubleshooting](troubleshooting.md)).

**Lists in flags.** Embedder, retriever and reranker lists are separated by commas:
`--embedders nomic-embed-text,bge-m3`. Chunker specs hold commas of their own, so chunker lists are
separated by `;`: `--chunkers "recursive:size=256,overlap=32;markdown"`. The spec syntax is in
[stages](stages.md#specs-a-stage-and-its-parameters).

**Questions are asked only at a terminal.** A question ("Start this run?", "Pull it now?", "Run this
code?") is answered no when there is no terminal to answer from (a script, CI). Use `--yes` (or
`--approve` for doctor) there.

## Exit codes

| Code | Means |
|---|---|
| 0 | done (also when you answered no and nothing was started) |
| 1 | an error ragcourt explains in one message, never a traceback: a wrong setting, a missing model, a server that does not answer, a judge that failed its self-test, a file that cannot be written |
| 2 | the command line was wrong (an unknown flag, a missing argument) |
| 3 | `audit --fail-on`: one of the named checks flagged a chunk |
| 4 | a budget refused the run or stopped it before a step (`rank --resume` continues) |
| 130 | interrupted with Ctrl-C (`rank --resume` continues) |

Errors go to standard error, prefixed `ragcourt:`. Text from documents and models is printed with
terminal control characters escaped.

## `demo`

```text
ragcourt demo [common options]
```

What ragcourt finds, with no model and no network. Prints four sections:

1. an audit of the 13 bundled documents by `recursive` and `fixed:size=128,overlap=0`, computed now, with
   estimated sizes;
2. a line saying when, with which models and on which machine the recorded run was made, then that run's
   four leaderboards and its summary (chosen pipeline, ceilings, causes of misses);
3. three of its misses, explained as `explain` prints them;
4. the path of the report it wrote.

Writes one file: `.ragcourt/demo/report.html` (under `--workdir` when given). The recorded run is shipped
in the package (`ragcourt/demo/results.json`, `recording.json`).

## `setup`

```text
ragcourt setup [--yes] [common options]
```

Once per machine:

1. Checks that Ollama answers at `ollama_url`. If not, prints how to install and start it and exits 1.
2. Reads the machine's RAM and, with `nvidia-smi`, its GPU memory, and recommends models
   ([models](models.md#setup-what-it-recommends)).
3. Prints a table of the recommended models: installed or not, download size.
4. Asks `Download N models (X GB): …? [y/N]`. `--yes` answers yes. On no it prints how to pull them by
   hand and stops (exit 0, nothing written).
5. Writes `ragcourt.toml` with one line per role, each under a comment, when the file does not exist; an
   existing file is left as it is.
6. Runs the judge's self-test, case by case ([judge](judge.md#its-self-test)); a judge below 90% is an
   error (exit 1).

| Option | Default | Means |
|---|---|---|
| `--yes` | off | pull the missing models without asking |

## `models`

```text
ragcourt models [common options]
ragcourt models set ROLE MODEL[,MODEL…] [--yes] [common options]
ragcourt models test judge [common options]
```

- **`models`** prints a table: each role, its model, where the choice came from (built-in default, the
  `ragcourt.toml` path, or a flag), whether Ollama has it installed (`yes`, `no`, `endpoint`, or `unknown
  (Ollama not answering)`), its download size (from a table of measured sizes, else `unknown`) and, for the
  judge, its recorded self-test (`98% (passed)`, `not run`). It calls no model; it asks Ollama for the list
  of installed models.
- **`models set ROLE MODEL`** writes `ROLE = MODEL` into the `[models]` section of `ragcourt.toml`
  (creating the file or the section when missing), keeping every other line and comment. ROLE is one of
  `writer`, `judge`, `embedders`, `reranker`, `doctor`. `embedders` takes several models separated by
  commas and is written as a list; the other roles take one model. Each Ollama model must be installed
  first: a missing one is offered for download (`Pull it now? [y/N]`, `--yes` answers yes); on no, nothing
  is changed (exit 1). An `endpoint:NAME/MODEL` is written as it is. Setting the judge runs its self-test
  at once.
- **`models test judge`** runs the judge's self-test again, case by case, even when a result is recorded.
  Exit 0 when it passes, 1 when it fails. Only the judge has a self-test.

| Option | Default | Means |
|---|---|---|
| `--yes` | off | with `set`: pull a missing model without asking |

## `prompts`

```text
ragcourt prompts [common options]
ragcourt prompts show NAME [common options]
```

`prompts` prints every prompt a model can be given: its name, the first 12 hex digits of its SHA-256,
and whether it is bundled or yours (from `prompts_dir`). `prompts show NAME` prints one exactly, under a
line with its hash and origin. The names: `answer.closed_book`, `doctor.describe`, `doctor.write`,
`judge.closed_book`, `judge.distractor`, `judge.negation`, `judge.numeric`, `judge.validity`,
`reranker.llm`, `retriever.hyde`, `retriever.multi_query`, `chunker.llm_boundaries` (the last three
for the stages of the same names), `writer.distractor`, `writer.exact_term`, `writer.keyword`, `writer.negation`,
`writer.numeric`, `writer.paraphrase`. Calls nothing.

## `stages`

```text
ragcourt stages [--kind KIND] [--markdown] [common options]
```

Prints every built-in stage, and the models named for one, from `stages/catalog.toml`: its kind, name,
tier (`default`: in the default search; `1`: opt-in, no new dependency; `2`: opt-in, needs an extra; `3`:
opt-in and slow), what it needs, its licence and its **level**: `supported` (registered, documented and
contract-tested offline), `smoke-tested <date> (<devices>)` (run once for real; from
`stages/smoke_runs.jsonl`) or `measured` (ranked in the demo's recorded run). The level says what was
run, never which stage is better. Then what the levels mean, the one sentence the README may say about
the stages, and your own stages with their files. Calls nothing.

| Option | Default | Means |
|---|---|---|
| `--kind KIND` | all | only `chunker`, `embedder`, `retriever`, `reranker` or `model` |
| `--markdown` | off | the table as Markdown, as [stages](stages.md#tiers-and-levels) holds it |

## `audit`

```text
ragcourt audit FOLDER [--chunker SPEC]… [--embedder NAME] [--show DOC] [--json] [--fail-on CODE…]
               [common options]
```

Cuts the documents with each chunker and checks every chunk by code ([audit checks](audit.md)). No chat
model is called.

| Option | Default | Means |
|---|---|---|
| `FOLDER` | required | a folder of documents (read recursively), or one document file |
| `--chunker SPEC` | the four native chunkers `fixed`, `markdown`, `recursive`, `sentence` with their defaults, and every chunker in your stages folder | a chunker to audit; repeat the flag for several |
| `--embedder NAME` | the first model of `[models] embedders` | whose tokens sizes are counted in, and whose input limit `size.over_limit` uses |
| `--show DOC` | off | also print document `DOC` (its path relative to `FOLDER`, with `/`) with every chunk boundary marked, once per chunker |
| `--json` | off | print the audit as JSON instead of tables |
| `--fail-on CODE…` | none | exit 3 when one of these checks flags at least one chunk (for CI); an unknown code is an error |

**Prints**: the number of documents (and those skipped, with why), how sizes were counted (`measured` by
the embedder, or `estimated` as characters / 4 when it does not answer) and the input limit; a table of
chunk sizes per chunker (chunks, median, 95th percentile, largest); a table of how many chunks (and what
share) each check flagged per chunker; two examples per check and chunker (document, offsets, chunk number,
detail, the chunk's first and last 60 characters); then the legend (not with `-q`).

When the embedder does not answer, sizes are estimated and the input limit comes from a table of known
models (`nomic-embed-text` 2,048, `mxbai-embed-large` 512, `embeddinggemma` 2,048, `bge-m3` 8,192,
`all-minilm` 512, `qwen3-embedding` 32,768, `snowflake-arctic-embed` 512); for another model the limit is
unknown and `size.over_limit` is skipped, with a note.

**`--show`** marks `⟦12⟧` where chunk 12 starts, `⟧` where a chunk ends, and `⟦12 cut.mid_sentence⟧`
when checks flagged it.

**`--json`** prints `{documents, skipped: [{path, reason}], embedder, sizes: "measured"|"estimated",
limit, note, chunkers: [{chunker, chunks, dropped_empty, size: {median, p95, max, label}, counts: {code:
n}, findings: [{code, document, chunk, start, end, detail}]}]}`.

**Writes**: only the embedding cache (the chunks' vectors, when the embedder answers) and the measured
input limit, `.ragcourt/cache/limits.json`.

```text
ragcourt audit docs/ --fail-on split.table cut.mid_sentence     # in CI: exit 3 if either fires
ragcourt audit docs/ --chunker "recursive:size=256,overlap=32" --chunker markdown --show guide.md
```

## `questions`

```text
ragcourt questions FOLDER [--questions N] [--questions-file FILE] [--writer MODEL] [--judge MODEL]
                          [common options]
ragcourt questions show [--dropped] [--reason TEXT] [common options]
```

`questions FOLDER` writes the question set for the folder ([questions](questions.md)), or reuses it when
it is complete and nothing it depends on changed, or continues it when it was interrupted. `rank` does the
same as its first step, so you only need this command to write or inspect questions on their own.

| Option | Default | Means |
|---|---|---|
| `FOLDER` | required | the documents; the word `show` instead lists the question set |
| `--questions N` | `[questions] per_category` (90) | questions per category; `0` writes none and uses only your own |
| `--questions-file FILE` | none | your own questions, JSON lines ([files](files.md#your-own-questions-file)) |
| `--writer MODEL` | the `writer` role | the question writer for this command only |
| `--judge MODEL` | the `judge` role | the judge for this command only |

**Prints**, when the set is reused: `Reusing N questions from …` and the judge's recorded self-test score.
Otherwise, before any model call: the writer and the judge with where each choice came from, then a
paragraph saying what the judge is asked and shown and what it never decides, then the judge's self-test.
While writing: one progress line per category every 10 drafts (kept, dropped, asked, time left). At the
end: a table per category of kept, dev, held-out and dropped questions, whether the category can be ranked
(`ok` or `too few to rank`), and the drops by reason with an example each.

**Writes**: `.ragcourt/questions.jsonl`, `.ragcourt/questions.dropped.jsonl`, `.ragcourt/judge/<hash>.json`.

`questions show` reads the set and prints every kept question: its id, category, split, document and
offsets, the question, the quote and each verdict with who gave it and why.

| Option | Default | Means |
|---|---|---|
| `--dropped` | off | list the dropped questions instead, each with its reason and verdicts |
| `--reason TEXT` | none | with `--dropped`: only drops whose reason contains `TEXT` (for example `judge`, `duplicate`) |

## `rank`

```text
ragcourt rank FOLDER [--resume] [--quick | --questions N] [--questions-file FILE]
                     [--writer MODEL] [--judge MODEL] [--metric NAME] [--k N]
                     [--embedders LIST] [--chunkers SPECS] [--retrievers LIST] [--rerankers LIST]
                     [--pipeline NAME [--no-search]] [--budget-minutes M] [--budget-usd X]
                     [--yes] [--html] [common options]
```

Ranks pipelines on your documents. In order: checks every setting; prints the plan and the estimate;
asks to start; checks that every Ollama model it will call is installed; writes or reuses the questions;
runs the four steps of the greedy search, each with its leaderboard; with `--pipeline`, measures your
pipeline; blames every held-out miss; writes `results.json`.

| Option | Default | Means |
|---|---|---|
| `FOLDER` | required | the documents |
| `--questions N` | `[questions] per_category` (90) | questions per category |
| `--quick` | off | a quick look: 20 questions per category; every board is indicative and names no winner; the full run (the same command without `--quick`) reuses its questions. Cannot be combined with `--questions` |
| `--questions-file FILE` | none | add your own questions ([files](files.md#your-own-questions-file)) |
| `--writer MODEL`, `--judge MODEL` | the roles in `ragcourt.toml` | another writer or judge for this run |
| `--metric NAME` | `[search] metric` (`recall_at_budget`) | the metric to choose and rank by: `hit_at_k`, `mrr`, `ndcg_at_k`, `recall_at_k`, `token_precision_at_k`, `token_iou_at_k`, `recall_at_budget` ([metrics](metrics.md)) |
| `--k N` | `[search] k` (5) | how many chunks count as returned to the language model |
| `--embedders LIST` | `[models] embedders` | the embedders of step 1, separated as `--retrievers` is |
| `--chunkers SPECS` | `[search] chunkers` | the chunkers of step 2, separated by `;`; the first is also the chunker of step 1 |
| `--retrievers LIST` | `[search] retrievers` (`dense`, `bm25`, `hybrid`, `hybrid:fusion=convex,alpha=0.5`, `mmr:base=dense,lambda_mult=0.7`) | the retrievers of step 3, separated by `,` (a piece whose first `=` comes before any `:`, such as `alpha=0.5` or `model=qwen3:4b`, stays with the spec before it) or by `;` |
| `--rerankers LIST` | `[search] rerankers` (`llm`) | the rerankers of step 4, separated as `--retrievers` is; `none` is always compared too |
| `--pipeline NAME` | none | also question your own pipeline (a `@pipeline` function in your stages folder) and blame its misses ([stages](stages.md#your-own-pipeline)) |
| `--no-search` | off | with `--pipeline`: skip the four steps and question only yours (no embedding model needed); refused without `--pipeline` and with any of the four lists |
| `--budget-minutes M` | `[budget] minutes` (none) | refuse a run estimated over M minutes, and stop before a step that would pass M |
| `--budget-usd X` | `[budget] usd` (none) | refuse a run whose estimated cost is over X dollars, or unknown |
| `--resume` | off | continue the latest unfinished run with the same plan |
| `--yes` | off | start without asking |
| `--html` | off | also write `report.html` in the run's folder |

**Starting.** Without `--yes`, `rank` asks `Start this run (about N minutes, estimated)? [y/N]`, except
for a run that is not the project's first (`.ragcourt/runs/` exists), is estimated at one minute or less
and costs nothing. Answering no prints `Not started.` and exits 0.

**Prints**, in order:

1. **The plan**: the number of documents, the metric and k; a table of roles (model, where the choice
   came from, what it does, what it is shown); the steps with their candidates; the estimated minutes;
   texts to embed and reranking calls; with `--pipeline`, what happens to your pipeline; with `--quick`,
   what a quick look can and cannot tell and how long the full run would still take.
2. `Estimated cost: at most $X.XX.`, or `unknown` when an endpoint has no price, or when a priced endpoint
   embedder would embed texts not counted before the run (a chunker that calls a model, the children of
   `parent_child`, the passages of `hyde`). Chunkers that call a model (or need a file fetched only after your
   yes, as `langchain.token` may) are not run before the plan: their chunk counts are said to be unknown,
   the estimate takes the mean of the others and says so (no "Up to"), and when no count is known the
   chunker step's time is unknown and the rest is a lower bound. `--budget-minutes` is then checked against
   that partial estimate, which the plan says.
3. When questions are still to be written: the writer and judge table, the judge paragraph and its
   self-test (as `questions` prints them), then the progress lines.
4. Per step, `Step N of 4: …`, then the leaderboard on held-out questions: each pipeline's overall mean
   and per-category means with 95% intervals, `=` on every entry tied with the top; the verdict (`Winner:
   …`, `No significant difference between … : no winner.`, or that every category is too few and the
   numbers are indicative); categories too few to rank; categories another entry leads separably; the
   smallest difference per category; the pipeline chosen on dev questions and the tie rule that chose it;
   a `Note:` when held-out questions show the choice separably behind, when the choice is separably behind
   on one category, or when a reranker call failed for some questions.
5. With `--pipeline`: the board of your pipeline beside the search's choice, and how many of its chunk
   texts were found in your documents.
6. The summary: the chosen pipeline (or yours), the ceilings per category, the misses per cause and
   category, the share of blames confirmed by a measured alternative, and the legend (not with `-q`).
7. `Results: …/results.json` and, with `--html`, `Report: …/report.html`.

**Writes**: the question files and the judge's record (as `questions`), the embedding cache,
`.ragcourt/cache/limits.json`, and the run folder `.ragcourt/runs/<run-id>/` with `plan.json`,
`progress.jsonl`, `configs/*.json`, `results.json`, `report.html` with `--html`, and `partial.json` when a
budget stopped it ([files](files.md#the-run-folder)).

**Refused before anything runs** (exit 1 or 4): an unknown metric or category; `k` under 1 or `depth`
under k; an unknown stage or parameter; a budget of 0 or less; `--quick` when `min_held_out` is 14 or less
(20 questions would then rank); an estimate over `--budget-minutes`; an estimated cost over
`--budget-usd`, or unknown with a money budget set. After the plan: an Ollama model the run needs is not
installed, or Ollama does not answer. After the questions: fewer than one dev and one held-out question
kept; `--quick` when the folder already has a question set large enough to rank.

**Resuming.** Every finished question, embedding and pipeline is written as it finishes. `--resume`
continues the latest run whose plan matches (same documents, models, candidates, settings and seed);
nothing finished is measured again. When none matches, it says so and starts a new run. Without
`--resume`, an unfinished run with the same plan is pointed out and a new run starts.

## `explain`

```text
ragcourt explain [RUN] [--show QUESTION-ID] [--json] [common options]
```

Reads a finished run's `results.json` and prints, for every held-out question its chosen pipeline missed:
the question's id, category and text; the quote and its document; the cause (`stage.mechanism`), anything
also seen, and the evidence level; the evidence; the fix. Then the counts per cause and category, and a
legend of every cause used and of `confirmed` and `indicated`. Calls nothing ([blame](blame.md)).

| Option | Default | Means |
|---|---|---|
| `RUN` | the latest finished run | a run id: a folder name in `.ragcourt/runs/` |
| `--show QUESTION-ID` | off | one miss, with the quote (between « and ») in its text and the chunk boundaries marked |
| `--json` | off | every miss as JSON: the `blames` list of `results.json` |

## `report`

```text
ragcourt report [RUN] [common options]
```

Writes `report.html` into the run's folder and prints its path. One file with inline styles and a few
lines of inline script (to filter the misses by category); it fetches nothing when opened. It holds each
leaderboard with interval bars and ties marked, the chosen pipeline and its ceilings, every miss with its
quote shown among the chunk boundaries, and the audit counts of the chosen chunker.

| Option | Default | Means |
|---|---|---|
| `RUN` | the latest finished run | a run id |

## `doctor`

```text
ragcourt doctor FOLDER [--approve SHA256] [--no-code] [--timeout S] [--questions N] [--embedder NAME]
                       [common options]
```

A chat model (the `doctor` role) looks at samples of your documents and recommends chunkers; it may write
one. Everything it suggests is measured against the chunkers of `[search] chunkers` on the same held-out
questions ([tutorial: doctor](../tutorial/23-doctor.md)).

1. Prints the doctor role, then asks the model to describe up to 8 sampled documents (about 4,000
   characters each) and recommend up to three built-in chunkers; prints what it saw and recommended, and
   any recommendation dropped because it names an unknown chunker or parameter. A recommendation that is
   already in `[search] chunkers` is measured as a baseline.
2. Unless `--no-code`: asks the model to write `def chunk(text) -> list[str]`, saves it to
   `.ragcourt/doctor/<hash>.py`, prints it in full with its SHA-256, and asks `Run this code on your
   documents? [y/N]`. Code with control or bidirectional characters is rejected without asking.
3. On yes (or `--approve` with exactly that SHA-256), runs it on each document in a separate Python
   process with a time limit, and checks that its output is a list of non-empty strings found in the
   document. A failure rejects it, with the reason.
4. Writes or reuses the questions, then measures every baseline and every suggestion with the embedder,
   `dense` retrieval and no reranker, and prints the leaderboard and one verdict per suggestion: `better
   than`, `worse than` or `no significant difference from` the best baseline, with the paired difference
   and its interval. The written chunker is named `doctor-<first 8 hex digits>`.

| Option | Default | Means |
|---|---|---|
| `FOLDER` | required | the documents |
| `--approve SHA256` | none | run the written chunker without asking, only if its SHA-256 is exactly this |
| `--no-code` | off | do not ask the model to write a chunker |
| `--timeout S` | 10 | seconds the written chunker may take per document |
| `--questions N` | `[questions] per_category` | questions per category |
| `--embedder NAME` | the first of `[models] embedders` | the embedder every chunker is measured with |

**Writes**: `.ragcourt/doctor/<hash>.py`, the question files, the cache, and a run folder with
`plan.json` and `configs/` (no `results.json`: `explain` and `report` do not read doctor's runs).

## `cache`

```text
ragcourt cache clear [common options]
```

Deletes `.ragcourt/cache/embeddings/` and `.ragcourt/cache/chat/` (the kept chat replies of stages)
and prints `Cleared <folder>.` for each. The question set, the runs, the
judge's records and the measured input limits (`cache/limits.json`) are kept.
