# 24. Files, the cache and long runs

**What you will learn**

- what ragcourt writes, and where;
- how the cache and the question set make later runs fast;
- how a long run survives Ctrl-C, a crash or a budget, and how `--resume` continues it;
- time and money budgets.

## Everything is a plain file

Everything ragcourt keeps is a plain file in `.ragcourt/` in the folder you run it from (or `--workdir
DIR`). No database. You can open every file.

| Path | Holds |
|---|---|
| `questions.jsonl` | the question set: a header line, then one question per line with its quote, split and verdicts |
| `questions.dropped.jsonl` | every dropped question, with its reason |
| `cache/embeddings/<model>-<hash>/` | the cached vectors (`model.json`, `keys.txt`, `vectors.f32`) |
| `cache/limits.json` | each model's measured input limit |
| `cache/chat/<model>-<hash>/replies.jsonl` | the kept chat replies of stages: rewritten questions, chunk starts, `llm` reranker orders |
| `judge/<hash>.json` | the judge's self-test, per model and prompt version |
| `runs/<run-id>/plan.json` | what the run was going to do |
| `runs/<run-id>/progress.jsonl` | each step as it starts and ends |
| `runs/<run-id>/configs/*.json` | every measured pipeline, question by question |
| `runs/<run-id>/results.json` | the leaderboards, the chosen pipeline, every blame |
| `runs/<run-id>/report.html` | the report: one file that fetches nothing |
| `doctor/<hash>.py` | code a model wrote, kept for you to read |
| `lock` | while a command writes this folder, the id of its process: a second ragcourt here is refused |

The run id is the time the run started, `20261129-100540`. The formats of `questions.jsonl` and
`results.json`, field by field, are in [the files reference](../docs/files.md).

These files contain your documents' text (questions and quotes). **Don't commit `.ragcourt/`** for
private documents; add it to `.gitignore`.

```python
import json
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["rank", str(corpus_path()), "--yes", "-q"]) == 0
    work = Path(folder) / ".ragcourt"
    run = next(work.glob("runs/*"))
    assert {path.name for path in run.iterdir()} >= {"plan.json", "progress.jsonl", "configs", "results.json"}
    results = json.loads((run / "results.json").read_text())
    print("chosen:", results["chosen"])
    print("misses:", len(results["blames"]), "confirmed share:", results["confirmed_share"])
```

## Later runs are fast

The slow parts of a run are writing questions and embedding chunks, and both are kept:

- **The question set** is reused while your documents, the writer, the judge, the seed, the kinds and the
  prompts don't change. If a document changes, each question whose quote is still in it is kept (at its
  new place) and only the rest are written again.
- **The embedding cache** keeps every vector by a hash of its text and the model's identity (its version
  and settings). A second run on the same documents embeds nothing; a changed document embeds only its new
  chunks; a new chunker embeds only its own chunks.

- **Chat replies** of stages (`multi_query`, `hyde`, `llm_boundaries`, and the `llm` reranker) are kept in
  `cache/chat/`. They are asked at temperature 0 with the run's seed, so a kept reply is the reply: a
  second identical run asks nothing again.

So after the first full run, measuring a new chunker or retriever takes a minute or two.

```text
ragcourt cache clear       # the embeddings and the kept chat replies
rm -r .ragcourt            # everything ragcourt wrote
```

## Long runs

- **Progress**: one line per step as it starts and ends, and while questions are written a line per kind
  with kept, dropped and asked so far and the time left. The same goes to `progress.jsonl`.
- **Resume**: every finished question, embedding and pipeline is written as it finishes. Ctrl-C (exit 130)
  or a budget stop (exit 4) keeps all of it, and `ragcourt rank my_docs/ --resume` continues; nothing
  finished is measured twice. If the documents, models or settings changed since, no stopped run matches,
  and a new run starts (it still reuses the questions and the cache), so results never mix.
- **A failing server**: a call the server refuses even after three retries skips that one passage (asked
  again next run) or keeps that question's retrieval order (counted under the board); five refused calls
  in a row stop the run, and `--resume` continues once the server is fixed.
- **Interrupted writes**: a crash in the middle of writing a file loses at most its last line; the cache
  and question files repair themselves on the next run.

## Budgets

- **Time**: `--budget-minutes 30` (or `[budget] minutes`) refuses a run whose estimate is over it, and
  stops before a step that would go over, keeping what is done (exit 4, `--resume` continues).
- **Money**: `--budget-usd 2` (or `[budget] usd`) refuses a run whose estimated cost is over it. The cost
  covers endpoint embeddings, from your `[prices]`; local models cost nothing; an endpoint without a price
  makes the cost unknown, and an unknown cost with a money budget refuses the run.

The time budget is checked before each step, not during one, and the estimate comes from speeds measured
on an 8 GB GPU (the plan says so).

**Next:** [privacy and safety](25-privacy-and-safety.md).
