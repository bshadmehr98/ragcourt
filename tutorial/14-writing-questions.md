# 14. How ragcourt writes and checks questions

**What you will learn**

- how a local model writes test questions with exact quotes, and how passages are chosen for it;
- the six kinds of questions, and how ragcourt checks a question is really of its kind;
- the filters every question passes, and how to read why one was dropped;
- how many questions are written, and how to add your own.

Chapter 10 said what a good test question is. This chapter is how ragcourt gets hundreds of them.

## Passages are chosen by code

The **writer** (a chat model, `gemma4` by default) is never shown your whole folder. ragcourt cuts each
document into **windows** of whole paragraphs, about 2,000 characters each, and offers them one at a
time. For each window it asks for one question of one kind and a quote that answers it, copied
character for character, and the writer replies JSON of this shape:

```text
{"question": "…", "quote": "one to three sentences copied from the passage"}
```

The prompts are plain files: `ragcourt prompts show writer.paraphrase` prints the one for paraphrases.

Windows are taken from the documents, never from a chunker's output, so no question depends on a
chunker. Headers and footers repeated across your documents are never offered. Windows are offered one
document at a time in turn, so a very long file (a changelog, say) does not supply most of the questions.

## Six kinds of questions

| Kind | Example | Tests | Offered only… | Checked by |
|---|---|---|---|---|
| `paraphrase` | "How long until a failed job is tried again?" → "The first retry waits 10 seconds" | meaning, not words | any window | code: the question shares almost no words with the quote |
| `keyword` | `retry delay seconds` | a search-box query | any window | code: 2 to 6 words, no question mark |
| `exact_term` | "What does LARKSPUR_MAX_INFLIGHT limit?" | rare names, identifiers, numbers with units, which embedders blur | windows with a term found in one document only; the term is chosen by code | code: the term is in the question and the quote |
| `distractor` | worded with the vocabulary of a look-alike passage that does *not* answer it | being misled by a look-alike | pairs of similar windows from different documents | code: uses two of that passage's own words; judge: that passage does not answer it |
| `negation` | "Which jobs are never retried?" | "not", "never", exceptions | windows with a negation | code: a negation in question and quote; judge |
| `numeric` | "What is the default job timeout?" | numbers, defaults, limits, dates | windows with a number in prose | code: the quote states a number; judge: it is the one asked |
| `user` | your own questions | what you care about | — | the quote is found |

Why offer only some windows: asked for a negation about a passage with no negation, a model invents one.
In a test before ragcourt was written, `gemma4` wrote questions of the asked kind only 1 to 3 times in 8
for the hard kinds (chapter 26). So the passages are chosen by code, and every question's kind is
checked.

## Every question is checked, in order

1. **The quote is found verbatim** in the document (or with spaces and line breaks ignored). Not found:
   dropped. Found: the gold answer is that span (chapter 10).
2. **Code rules**: the quote has at least 6 words, is a sentence (not a bare name or a line of code), is
   at most 120 tokens; the question has at least 3 words (except keyword searches).
3. **Of its kind**, by code (the table above).
4. **Not a duplicate** of an earlier question: the same quote, or nearly the same words.
5. **Of its kind**, by the judge, for `distractor`, `negation` and `numeric`.
6. **Valid**, by the judge: a real question, answered by the quote on its own (chapter 15).
7. **Not answerable from memory**: the writer answers the question *without* your documents. If that
   answer already states the quote's fact (the judge decides), the question tests the model's memory, not
   your retrieval, and it is dropped. An answer of `UNKNOWN` keeps it.

Every drop is counted by reason, and every verdict keeps its reason:

```text
ragcourt questions my_docs/                          # write them alone (rank does it for you)
ragcourt questions show                              # every kept question, its quote and verdicts
ragcourt questions show --dropped --reason judge     # what the judge dropped, and why
```

```python
import json
import tempfile
from pathlib import Path

from ragcourt import load_documents
from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["questions", str(corpus_path()), "-q"]) == 0
    work = Path(folder) / ".ragcourt"
    header, *rows = (work / "questions.jsonl").read_text().splitlines()  # line 1 is the header
    kept = [json.loads(row) for row in rows]
    dropped = [json.loads(line) for line in (work / "questions.dropped.jsonl").read_text().splitlines()]

question = kept[0]
# Offsets are into the text ragcourt reads (HTML extracted, line endings \n), not the raw file.
texts = {document.id: document.text for document in load_documents(corpus_path()).documents}
assert texts[question["document"]][question["start"] : question["end"]] == question["quote"]
assert question["verdicts"][0]["check"] == "code rules"
assert {item["reason"] for item in dropped} <= {"duplicate", "code rules", "not of its category"}
```

(The scripted writer of the fakes repeats itself, so most of its drops are duplicates; a real model's
drops are spread over every reason.)

## How many

90 per kind by default, about 540 in all: 30 dev and 60 held-out per kind (chapter 12). A kind with fewer
than 30 held-out questions is shown as **too few to rank** and left out of the overall score. Small
document sets often cannot support every kind (there may be no look-alike passages in other documents),
and ragcourt says so rather than guess. A kind that keeps fewer than 1 in 20 drafts after 60 tries stops
there and says so: on documentation that repeats itself, the look-alike passage often answers the
question too, and asking on would cost an hour for a kind that stays too few to rank.

On the FastAPI documentation (160 pages), writing the questions took 44 minutes on an 8 GB GPU: 1,985
drafts, 434 kept. It is done once: the questions are saved in `.ragcourt/questions.jsonl` and reused
while your documents, models and prompts don't change. If a run is interrupted, it continues where it
stopped. While it writes, a line per kind shows progress (here from an offline run with the fakes, 6
per kind):

```text
  paraphrase: 6/6 kept, 3 dropped, 9 asked; done
  exact_term: 1/6 kept, 8 dropped, 9 asked; done
```

`--quick` writes 20 per kind instead, for a first look in minutes (chapter 16).

## Your own questions

If you know questions your users ask, add them:

```text
ragcourt rank my_docs/ --questions-file mine.jsonl
ragcourt rank my_docs/ --questions-file mine.jsonl --questions 0    # only yours: no writer, no judge
```

`mine.jsonl` has one JSON object per line:

```text
{"question": "How long is a job kept after it finishes?", "quote": "Finished jobs are kept for 7 days."}
{"question": "default port", "quote": "The dashboard listens on port 8080.", "document": "dashboard.md"}
```

The quote must be in your documents, exactly (spaces and line breaks may differ). Add `"document"` when it
appears in more than one file, and `"start"` (its character offset there) when it appears more than once
in the same file. Your questions are the kind `user`: never dropped by the judge, never checked against
memory, ranked in their own column. A quote that is not found, or found in two places without a
`document`, is dropped with the reason. A public dataset with gold character spans converts directly
([files](../docs/files.md#your-own-questions-file)).

**Next:** [the judge and its self-test](15-the-judge.md).
