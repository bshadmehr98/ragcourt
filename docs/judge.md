# The judge

The judge is a chat model (the `judge` role; by default `gemma4`, the same model as the writer) that
filters questions. It is the one place ragcourt uses a model's opinion, so it is fenced in: it is shown
little, asked yes-or-no questions with a reason, and must pass a test before any verdict of it is used.

## What it is asked

| Check | Prompt | Asked for | Passes when |
|---|---|---|---|
| valid | `judge.validity` | every question | the question is a real question a person could ask, clear on its own (a short keyword search counts), **and** the quote answers it on its own |
| answerable without the documents | `judge.closed_book` | every question whose closed-book answer is not `UNKNOWN` | the answer the writer gave **without** your documents does **not** state the quote's fact (a refusal, a guess, a generic answer or another fact is "incorrect") |
| category | `judge.negation` | `negation` questions | the question asks about a negation or exception and the quote answers exactly that |
| | `judge.numeric` | `numeric` questions | the quote states the specific number the question asks for |
| | `judge.distractor` | `distractor` questions | the other, look-alike passage does **not** answer the question |

The closed-book answer itself is written by the **writer**, with the prompt `answer.closed_book`: the
question alone, and the instruction to reply `UNKNOWN` when it does not know. `UNKNOWN` keeps the question
with no judge call.

Every reply is JSON `{"verdict": …, "reason": "one sentence"}`. `yes`, `correct`, `true`, `valid`, `pass`
read as yes; `no`, `incorrect`, `false`, `invalid`, `fail` as no; anything else is unreadable. An
unreadable reply is asked once more; unreadable twice, the question is kept and the verdict says so.

## What it is shown, and what never

**Shown**: the question, the quote, the closed-book answer, and for a distractor the other passage.
**Never**: your chunks, any score, any ranking. The judge never decides why a question was missed
([blame](blame.md) is code) and never computes a number. Besides filtering, a chat model's opinion is used
in one more place: the `llm` reranker orders candidates, and is measured like any reranker.

Before the first judge call of a run, ragcourt prints this in a paragraph: which model judges and where
that choice came from, what it is asked, what it is shown and never shown, the prompts' hashes and how to
read them.

## Its self-test

A small model as judge tends to accept refusals ("I need more context") as correct answers, which would
keep questions it should drop. So before its verdicts are used, the judge answers **40 labelled cases**
with the same two prompts it will use on real questions:

| Check | Cases | Kinds |
|---|---|---|
| `closed_book` | 24 | the right fact (8), a wrong fact (5), a generic answer (5), a refusal (4), a guess (2) |
| `validity` | 16 | the quote answers (5), it does not (6), an unclear question (2), a keyword search (1), a question too broad (1), nonsense (1) |

It must agree with **90%** of them. Below that it is refused: its wrong cases are shown, nothing is
filtered by it, and the command stops with exit 1. The result is kept per model and prompt version
(`.ragcourt/judge/<hash>.json`) and printed in every run; the cases are shown one by one the first time
and whenever the judge fails. The three category prompts are not part of the self-test. The cases are a
readable file in the package, `ragcourt/prompts/judge_cases.jsonl`.

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import ScriptedReplies, offline_project

# The careful scripted judge passes; a lenient one, grading refusals as correct, is refused (exit 1).
with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["models", "test", "judge", "-q"]) == 0
with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder), ScriptedReplies(lenient=True)):
    assert main(["models", "test", "judge", "-q"]) == 1
```

Measured: `gemma4` scored 98% on the owner's machine; with a plain prompt it had graded "I need more
context" as correct, and smaller models graded `UNKNOWN` as correct again and again (design/history/0002).

```text
ragcourt models test judge       # the self-test again, case by case
ragcourt models set judge NAME   # another judge, self-tested at once
```

## Its prompts

Every prompt is a plain file. `ragcourt prompts` lists them with the first 12 hex digits of each text's
SHA-256; `ragcourt prompts show judge.validity` prints one exactly.

To change one, copy it into a folder of yours under the same file name (`judge.validity.txt`), edit it,
and set `prompts_dir = "that_folder"` in `ragcourt.toml`. Then every output names your version by its
hash, the judge's self-test runs again on it, and the question set is written afresh (the prompts' hashes
are part of its header). Placeholders are `{{question}}`, `{{quote}}`, `{{answer}}`, `{{twin}}`,
`{{passage}}`, `{{term}}`.

## Reading its verdicts

Every kept and dropped question keeps each verdict: the check, passed or not, the reason in the judge's
words, and who gave it (`code` or the judge's model).

```text
ragcourt questions show                            # every kept question with its verdicts
ragcourt questions show --dropped --reason judge   # what the judge dropped, and why
```
