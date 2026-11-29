# Files

Everything ragcourt keeps is a plain file in one folder, `.ragcourt/` in the folder you run it from (or
the folder `--workdir` names). There is no database. The files hold text of your documents (questions and
quotes), so **do not commit `.ragcourt/`** for private documents: add it to `.gitignore`.

```text
.ragcourt/
  questions.jsonl                 the question set: a header line, then one question per line
  questions.dropped.jsonl         every dropped question, with its reason and verdicts
  judge/<hash>.json               the judge's self-test, per model and prompt version
  cache/
    embeddings/<model>-<hash>/    model.json, keys.txt, vectors.f32: the embedding cache
    chat/<model>-<hash>/          replies.jsonl: the chat replies of stages, kept
    limits.json                   each Ollama model's measured input limit
  runs/<run-id>/
    plan.json                     what the run was going to do, and its hash
    progress.jsonl                one line as each step starts and ends
    configs/<hash>.json           each measured pipeline, question by question
    results.json                  everything explain and the report read
    report.html                   with --html or `ragcourt report`
    partial.json                  only when a budget stopped the run
  doctor/<hash>.py                code a model wrote, kept for you to read
  demo/report.html                written by `ragcourt demo`
  lock                            while a command writes here: the id of its process
```

Files written line by line (`questions.jsonl`, `questions.dropped.jsonl`, `progress.jsonl`, the cache) are
only appended to while a command runs; a crash in the middle of a write loses at most the last line, and
the next run trims it. A file with a `format_version` newer than this ragcourt reads is refused with a
message.

## `questions.jsonl`

The first line is a header; every other line is one kept question. Written as questions are kept (so an
interrupted run loses nothing), then rewritten whole, with the splits, when the set is complete.

**Header**

| Field | Holds |
|---|---|
| `format_version` | `"1"` |
| `corpus_hash` | a hash of every document's id and text |
| `writer`, `judge` | the models that wrote and judged the set |
| `seed` | the seed |
| `per_category`, `categories` | how many of which categories were wanted |
| `user_questions` | the path of your questions file, or `null` |
| `prompts` | every prompt's name and the hash of its text |
| `complete` | `true` once every category is done and the splits are assigned |
| `dropped` | when complete: per category, the number of drops per reason |

The set is **reused** by `questions` and `rank` while it is complete and its header matches (documents,
writer, judge, seed, `per_category`, categories, your questions file, prompts). When only the documents
changed, every question whose quote is still found is kept at its new place and the rest are written
again. When only `per_category` changed, the set is extended (or reused). When the writer, judge, seed,
categories, questions file or a prompt changed, a new set is written.

**Each question**

| Field | Holds |
|---|---|
| `id` | 12 hex digits, from the document, the quote's offsets and the question's text |
| `question` | the question's text |
| `category` | `paraphrase`, `keyword`, `exact_term`, `distractor`, `negation`, `numeric` or `user` |
| `document` | the document's id: its path relative to the documents folder, with `/` |
| `start`, `end` | the gold quote's character offsets, `[start, end)`, in the document's text as ragcourt reads it (for HTML and PDF, the extracted text; line endings as `\n`; a byte-order mark dropped) |
| `quote` | the gold quote: the document's text between `start` and `end` |
| `split` | `dev` or `held-out` |
| `term` | for `exact_term`, the term the question must use (for `distractor`, the words offered from the twin); else `null` |
| `twin` | for `distractor`, `{document, start, end}` of the look-alike passage; else `null` |
| `verdicts` | every check passed, in order: `{check, passed, reason, by}`, `by` being `code` or the judge's model |
| `offer` | which offered passage (or which line of your file) it came from, so a resumed run skips it |

```python
import json
import tempfile
from pathlib import Path

from ragcourt import load_documents
from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["questions", str(corpus_path()), "-q"]) == 0
    header_line, first_line, *_ = (Path(folder) / ".ragcourt" / "questions.jsonl").read_text().splitlines()
    header, first = json.loads(header_line), json.loads(first_line)  # line 1 is the header
    assert header["format_version"] == "1" and header["complete"] is True
    assert set(first) == {
        "id",
        "question",
        "category",
        "document",
        "start",
        "end",
        "quote",
        "split",
        "term",
        "twin",
        "verdicts",
        "offer",
    }
    # Offsets are into the text ragcourt reads (HTML extracted, line endings \n), not the raw file.
    texts = {document.id: document.text for document in load_documents(corpus_path()).documents}
    assert texts[first["document"]][first["start"] : first["end"]] == first["quote"]
```

## `questions.dropped.jsonl`

One line per dropped question: `{category, reason, question, quote, verdicts, offer}`. The reasons are
listed in [questions](questions.md#drop-reasons). `ragcourt questions show --dropped` prints them.

## Your own questions file

`--questions-file FILE` (for `questions` and `rank`) reads JSON lines, one question per line:

```text
{"question": "How long is a job kept after it finishes?", "quote": "Finished jobs are kept for 7 days."}
{"question": "default port", "quote": "The dashboard listens on port 8080.", "document": "dashboard.md"}
{"question": "When is the retry delay doubled?", "quote": "the delay doubles", "document": "retries.md", "start": 1204}
```

| Field | Required | Means |
|---|---|---|
| `question` | yes | the question's text |
| `quote` | yes | text of the document that answers it, found exactly or with runs of whitespace treated as equal |
| `document` | when the quote is found in more than one document | the document's id (its path relative to the documents folder) |
| `start` | when the quote is found more than once in its document | the quote's character offset in that document |

Your questions get the category `user`: they are never dropped by the judge, never checked against
memory, split like the others, and ranked in a column of their own. A question that cannot be placed is
dropped with its reason ([questions](questions.md#your-own-questions)). A dataset with gold character
spans converts directly: each span's text is the `quote`, its document and offset are `document` and
`start`.

## `judge/<hash>.json`

The judge's self-test: `{model, prompts: {name: hash}, results: [{check, kind, question, expected,
verdict, reason}]}`. The file name is a hash of the model and the hashes of the two judge prompts, so
another model or a changed prompt runs the self-test again. `verdict` is `true`, `false` or `null`
(unreadable).

## The embedding cache

`cache/embeddings/` holds one folder per embedder **identity**: the model's name and every setting that
changes its vectors (for an Ollama model its digest, its prefixes and its limit in force). The folder is
named after the model and a hash of the identity.

| File | Holds |
|---|---|
| `model.json` | `{identity, version, dimension}` |
| `keys.txt` | one line per text: `sha256 token_count` (the hash of the text with a mark for question or chunk; `-1` when the count is unknown) |
| `vectors.f32` | the vectors as 32-bit floats, in the order of `keys.txt` |

A cached text is never sent to the model again: a second run on the same documents embeds nothing, and a
changed document embeds only its new chunks. `ragcourt cache clear` deletes `cache/embeddings/` and
`cache/chat/`.

## The chat cache

`cache/chat/` keeps the replies of the stages that call a chat model (`multi_query`, `hyde`,
`llm_boundaries`, the `llm` reranker), one folder per model, the server that serves it (an endpoint's
address) and the digest it reports. Its
`replies.jsonl` has one line per call, `{"key", "reply"}`, the key being the SHA-256 of the prompt, the
reply format, the temperature and the seed. The calls are at temperature 0 with the run's seed, so a kept
reply is what the model would say again: a second identical run asks nothing, and one rewritten question
serves every pipeline. It is only appended to; a torn last line is cut off when it is read.

`cache/limits.json` maps `model@digest` to the input limit measured in force for that Ollama model, so the
limit is measured once per model version.

## The run folder

`runs/<run-id>/`, the run id being the start time, `YYYYMMDD-HHMMSS` (with `-2`, `-3` … when two start in
the same second).

| File | Holds |
|---|---|
| `plan.json` | `{hash, plan}`: the plan (below) and its hash; `--resume` continues a run whose hash matches |
| `progress.jsonl` | `{time, step, event}` lines, `event` being `start` or `end` (with `chosen` at a step's end); steps `questions`, `embedder`, `chunker`, `retriever`, `reranker`, `pipeline`, `done` |
| `configs/<hash>.json` | one measured pipeline: `{spec, costs, results: {question id: {question, retrieved, final, metrics, rewrites}}}`, `retrieved` and `final` being chunk numbers before and after the reranker, `rewrites` what a `multi_query` or `hyde` retriever searched in the question's place (empty otherwise) |
| `results.json` | the finished run (below) |
| `report.html` | the HTML report |
| `partial.json` | after a budget stop: `{plan, steps, stopped_before}` |

Doctor writes a run folder too, with `plan.json` and `configs/` and no `results.json`.

## `results.json`

Everything `explain` and `report` read. JSON, `format_version` `"1"`.

| Key | Holds |
|---|---|
| `format_version`, `complete`, `run` | `"1"`, `true`, the run id |
| `plan` | `corpus_hash`, `documents`; `questions` `{reused, to_write, total}`; `roles` `[{role, models, source}]`; `candidates` `{embedders, chunkers, retrievers, rerankers}`; `chunks` (chunks per chunker); `metric`; `settings` `{k, depth, budget_tokens}`; `seed`; and when used `pipeline` `{name, file, chunks_known}`, `no_search`, `quick` `{per_category, full_run_minutes}` |
| `estimate` | `minutes`, `question_calls`, `embed_texts`, `rerank_calls`, `step_minutes` per step, `stage_calls` (the chat calls of chunkers and retrievers) |
| `questions` | `total`, `by_category` `{category: {dev, held-out}}`, `min_held_out` |
| `steps` | per step: `step`, `evaluated` (pipeline labels), `chosen`, `tied_on_dev` |
| `boards` | per step: `stage`, `metric`, `rows` `[{label, overall, categories, tied_with_top}]` (each value `{mean, low, high}`), `winner` (a label or `null`), `smallest_difference` per category, `too_few` `{category: held-out count}`, `category_leaders` `{category: label}`, `indicative` |
| `configurations` | every measured pipeline once: `label`, `spec` `{chunker, embedder, retriever, reranker, pipeline}`, `costs`, `held_out` and `dev` (the mean of every metric), and for a query-rewriting retriever `rewrites` `{question id: [texts searched]}` (optional) |
| `chosen`, `chosen_spec` | the chosen pipeline's label and spec (your pipeline's with `--pipeline`) |
| `ceilings` | per group (`overall` and each category): `{questions, chunker, retrieval, hit_at_k}` |
| `blames` | per held-out miss: `question` (id), `text`, `category`, `document`, `quote`, `context` (the quote's surroundings with chunk boundaries marked), `stage`, `mechanism`, `evidence`, `also_seen`, `level`, `fix` ([blame](blame.md)) |
| `confirmed_share` | the share of blames that are `confirmed`, or `null` with no miss |
| `held_out_ranks` | per held-out question: `{first_hit, hit_at_k}`, `first_hit` being the rank of the first hit (0 for none) |
| `audit` | the audit of the chosen chunking: `{chunker, chunks, counts: {check: n}}`; `null` for your own pipeline |
| `time_minutes`, `cost_usd` | how long the run took; what it cost (`null` when a price is unknown) |
| `pipeline`, `search_chosen` | with `--pipeline`: `{name, chunks_known, texts, not_found, several}`, and the search's choice |

A pipeline's **label** is `chunker | embedder | retriever | reranker`, with `-` for the embedder of a
`bm25` or `sparse` pipeline (they use none): `markdown:size=512,overlap=64 | nomic-embed-text | hybrid | llm`. Your
own pipeline's label is `your pipeline NAME`.

**`costs`** of a pipeline: `vectors` (chunks embedded), `chunk_tokens_median`, `chunk_tokens_p95`,
`tokens_measured` (whether those sizes are the embedder's counts or estimates), `tokens_per_query`
(reference tokens in the top k), `latency_ms_p50`, `latency_ms_p95` (per question, embeddings excluded),
`index_ms`, `cost_usd` (`null` when unknown), `rerank_failures` (questions whose reranker call failed and
kept their retrieval order), `unreadable_replies` (windows whose reply `llm_boundaries` could not read, each
kept as one chunk).

```python
import json
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["rank", str(corpus_path()), "--yes", "-q"]) == 0
    results = json.loads(next(Path(folder).glob(".ragcourt/runs/*/results.json")).read_text())
    assert results["format_version"] == "1"
    assert [step["step"] for step in results["steps"]] == ["embedder", "chunker", "retriever", "reranker"]
    labels = set()
    for board in results["boards"]:
        labels |= {row["label"] for row in board["rows"]}
    assert results["chosen"] in labels
    assert set(results["ceilings"]["overall"]) == {"questions", "chunker", "retrieval", "hit_at_k"}
    assert all(blame["level"] in ("confirmed", "indicated") for blame in results["blames"])
```

## Other files

- **`doctor/<hash>.py`**: the chunker a model wrote, named by the first 16 hex digits of its SHA-256,
  kept so you can read it. It runs only after you approve that exact hash.
- **`demo/report.html`**: the report of the recorded run `ragcourt demo` shows.
- **`lock`**: the process id of the ragcourt writing this folder. A lock left by a process that no longer
  runs is taken over; on Windows a stale lock must be deleted by hand.

## Clearing

```text
ragcourt cache clear       # the embeddings and the kept chat replies
rm -r .ragcourt            # everything ragcourt wrote
```
