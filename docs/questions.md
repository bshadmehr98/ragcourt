# Questions and gold quotes

Every question comes with a **gold quote**: an exact span of one of your documents that answers it. The
quote is found in the source by code (exactly, else with runs of whitespace treated as equal); a quote
that is not found drops its question. Gold therefore never depends on a chunker, and every chunker is
judged on the same questions. A chunk **hits** a question when its span holds the whole quote.

## How a question is written

1. **Passages are chosen by code.** Each document is cut into **windows**: runs of whole paragraphs of
   about `window_chars` (2,000) characters; a longer paragraph is a window alone, and a window under 200
   characters is left out. Paragraphs repeated across the documents (in at least 30% of them, and two or
   more: headers, footers) are never part of a window. For each category, only the windows that can serve
   it are offered (table below), in a seeded order that takes one window from each document in turn, so
   one long file does not supply most of the questions.
2. **The writer drafts.** For each offered window the writer gets the category's prompt (`writer.<category>`,
   [readable](cli.md#prompts)) and replies JSON `{"question": …, "quote": …}`, the quote being one to three
   sentences copied from the passage.
3. **The draft is checked**, in the order below; the first check it fails drops it, with the reason.
4. **It stops** when the category has `per_category` questions, when its windows run out, after
   `per_category × max_requests_per_question` drafts, or (after 60 drafts) when fewer than 1 in 20 drafts
   were kept: those documents hold too few such passages.

Each kept or dropped question is written to its file as soon as it is decided, so an interrupted run
continues where it stopped.

## The six categories

One mixed set of questions cannot say which embedder is good at what, so questions are written by
category, each aimed at one known weakness of retrieval. Membership is checked, not assumed.

| Category | Tests | Windows offered | Checked by code | Checked by the judge |
|---|---|---|---|---|
| `paraphrase` | the same meaning in other words | any | the question shares under 0.15 of its content words with the quote (Jaccard) | — |
| `keyword` | a search-box query | any | 2 to 6 words, no question mark | — |
| `exact_term` | a rare identifier, name, or number with its unit, which embedders blur | windows holding a **term** found in one document only: an identifier (`max_inflight`, `HMAC-SHA256`, `--drain-timeout`), an all-capitals name, or a number with a unit (`300 seconds`, `64 MB`); the longest such term is given to the writer | the term is in the question and in the quote | — |
| `distractor` | being misled by a look-alike passage | each window paired with its most similar window of another document (content-word Jaccard 0.12 to 0.5: more alike is a near-duplicate that answers the same thing); the writer gets both and 8 of the twin's own words | the question uses at least 2 of those words | the twin passage does **not** answer it |
| `negation` | "not", "never", exceptions | windows holding a negation (`not`, `never`, `no`, `none`, `without`, `except`, `unless`, `cannot`, `can't`, `doesn't`, `isn't`, `won't`, `don't`) | the question and the quote both hold one | the question asks about a negation or exception, and the quote answers exactly that |
| `numeric` | numbers, defaults, limits, versions, dates | windows with a number in a line of prose (not in a table or code) | the quote holds a number (in figures, or a word such as `three`, `twice`) | the quote states the number asked for |
| `user` | your own questions | — | the quote is found | never judged |

A category your documents cannot support (no rare terms, no look-alike passages in other documents)
gets fewer questions, and one with fewer than `min_held_out` (30) held-out questions is **too few to
rank**: shown with its count, left out of the overall score.

## The checks, in order

| # | Check | Drops when | Drop reason |
|---|---|---|---|
| 0 | the reply | the writer's reply holds no question and quote | `reply without a question and a quote` |
| 1 | verbatim | the quote is not found in the window's document | `quote not found verbatim` |
| 2 | code rules | a quote under 6 words; a quote that is not a sentence (no word of 3 letters, or mostly code characters; a Markdown link counts as prose); a quote over 120 reference tokens; a question under 3 words (except `keyword`) | `code rules` |
| 3 | category (code) | the category's code check fails (table above) | `not of its category` |
| 4 | duplicate | its quote overlaps an earlier kept question's quote by more than half, or its content words are 80% the same as an earlier question's | `duplicate` |
| 5 | category (judge) | for `distractor`, `negation`, `numeric`: the judge's category check fails | `not of its category (distractor) (judge)` and so on |
| 6 | valid (judge) | the judge says it is not a real question, or the quote does not answer it on its own | `not valid (judge)` |
| 7 | answerable without the documents | the writer, asked the question with **no** documents, gives an answer the judge grades as stating the quote's fact: the question tests the model's memory, not your retrieval | `answerable without the documents (judge)` |

At check 7 a reply of `UNKNOWN` keeps the question without a judge call. A judge reply that cannot be
read is asked once more; unreadable twice, the question is kept and the verdict says so.

## Drop reasons

Every drop is counted by reason (in the header of `questions.jsonl` and in the summary) and kept with
its verdicts in `questions.dropped.jsonl`:

```text
ragcourt questions show --dropped                    # every drop, its reason and verdicts
ragcourt questions show --dropped --reason judge     # only the judge's drops
ragcourt questions show --dropped --reason duplicate
```

Your own questions add: `no question`, `no quote: a question without a quote cannot be scored`,
`no document '…'`, `quote not found verbatim`, `ambiguous: the quote is found more than once (…); quote
more, or give its start`, `not a JSON object with question and quote`.

## The split

When the set is complete, each category is split by a hash of each question's id and the seed: one third
**dev** (at least one when the category has two or more questions), the rest **held-out**. With the
default 90, that is 30 dev and 60 held-out. The search chooses on dev questions; every number in a
leaderboard, every interval and every blame comes from held-out questions. The split depends only on the
questions and the seed, so it does not change between runs.

## How many

`per_category` (90) per category, about 540 for six categories; `--questions N` for one run, `--quick`
for 20. More questions narrow the intervals: every leaderboard prints, per category, the smallest
difference its questions can tell apart ([metrics](metrics.md#the-smallest-difference)). Writing 434
questions from 1,985 drafts took 44 minutes on an 8 GB GPU for 160 pages of documentation, once: the set
is reused while the documents and models do not change ([files](files.md#questionsjsonl)).

## Your own questions

```text
ragcourt questions docs/ --questions-file mine.jsonl
ragcourt rank docs/ --questions-file mine.jsonl --questions 0     # only yours: no writer, no judge
```

One JSON object per line with `question` and `quote`, and `document` and `start` when the quote is found
in more than one place ([files](files.md#your-own-questions-file)). They are checked by rule 1 only, never
dropped by the judge, split like the others, and ranked in their own column, `user`.

```python
import json
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    mine = Path(folder) / "mine.jsonl"
    rows = [
        {"question": "Is the dashboard public?", "quote": "The dashboard has no login of its own."},
        {"question": "Is this in the docs?", "quote": "A sentence that is in no document."},
    ]
    mine.write_text("".join(json.dumps(row) + "\n" for row in rows))
    assert main(["questions", str(corpus_path()), "--questions-file", str(mine), "-q"]) == 0
    work = Path(folder) / ".ragcourt"
    header, *rows = (work / "questions.jsonl").read_text().splitlines()  # line 1 is the header
    kept = [json.loads(row) for row in rows]
    dropped = [json.loads(line) for line in (work / "questions.dropped.jsonl").read_text().splitlines()]
    assert [q["document"] for q in kept if q["category"] == "user"] == ["security.md"]  # found for you
    assert [d["reason"] for d in dropped if d["category"] == "user"] == ["quote not found verbatim"]
```
