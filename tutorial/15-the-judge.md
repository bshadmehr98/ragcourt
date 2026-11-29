# 15. The judge and its self-test

**What you will learn**

- what the judge is asked, what it is shown, and what it never decides;
- why it must pass a 40-case self-test before any verdict of it is used;
- how to read its prompts, its verdicts, and change it.

The **judge** is a chat model (by default the same `gemma4` that writes the questions) that filters
questions. It is the only place ragcourt trusts a model's opinion, so it is fenced in.

## What it is asked

- **Valid**: is this a real question (a short keyword search counts), and does the quote answer it on its
  own?
- **Answerable from memory**: here is an answer the writer gave *without* your documents; does it state
  the quote's fact? If yes, the question is too easy and is dropped.
- **Of its kind**, for negation, numeric and distractor questions: is it really of that kind? (For a
  distractor: does the other, look-alike passage also answer it? It must not.)

Each answer is `yes` or `no` with a one-sentence reason, kept with the question.

**What it is shown**: the question, the quote, the memory answer, and for a distractor the other passage.
**Never**: your chunks, any score, any ranking. It never decides why a question was missed (chapter 17 is
code) and never computes a number.

**Before a run**, ragcourt prints a paragraph saying which model judges, why that one, and all of the
above. From an offline run with the fakes:

```text
The judge
=========
fake-chat (ragcourt.toml) judges the questions before any of them is used. It is asked: (1) is this
a real question, and does the quote answer it on its own? (2) given an answer the writer wrote
WITHOUT your documents, does it state the quote's fact? If it does, the question is too easy
(answerable from memory) and is dropped. For negation, distractor and numeric questions it also
checks the category. It is shown only the question, the quote, that answer and, for a distractor,
the other passage. It never sees chunks or scores, never decides blame and never computes a metric.
```

## It must pass a test first

A small model as judge tends to accept refusals ("I don't know") as correct answers, which would keep
questions it should drop. So before its verdicts are used, the judge answers **40 labelled cases**: right,
wrong, generic, refused and guessed answers; valid and invalid questions. It must agree with 90% of them.
Below that, it is refused, its wrong cases are shown, and nothing is filtered by it. The result is kept per
model and prompt version, so the test runs once, and every run prints the score.

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import ScriptedReplies, offline_project

# A careful scripted judge passes; a "lenient" one that grades refusals as correct is refused (exit code 1).
with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["models", "test", "judge", "-q"]) == 0
with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder), ScriptedReplies(lenient=True)):
    assert main(["models", "test", "judge", "-q"]) == 1
```

The self-test prints every case (expected verdict, the judge's verdict, agree or not, its reason), then
the score:

```text
check        case                   expected   judge said    agree  reason
-----------  ---------------------  ---------  ------------  -----  -------------------
closed_book  right                  correct    yes/correct   yes    scripted: correct
closed_book  refusal                incorrect  no/incorrect  yes    scripted: incorrect
validity     keyword search         yes        yes/correct   yes    scripted: yes
…
```

`gemma4` scored 98% on the owner's machine. It once disagreed on a keyword search, which is why the
prompt now says keyword searches are valid questions. With a plain prompt it had graded "I need more
context" as a correct answer; smaller models graded `UNKNOWN` as correct again and again (chapter 26).

## Reading and changing its prompts

```text
ragcourt prompts                        # every prompt any model is given, with its hash
ragcourt prompts show judge.validity    # the exact text
ragcourt models test judge              # run the self-test again, case by case
ragcourt models set judge qwen3:4b      # another judge, self-tested at once
```

To change a prompt, copy it into a folder of yours under the same name (`judge.validity.txt`), edit it,
and set `prompts_dir` in `ragcourt.toml`. Every output then names your version by its hash, the judge is
tested again on it, and the questions are written afresh. Everything about the judge, in short, is in
[the judge reference](../docs/judge.md).

**Next:** [ranking: the plan, the greedy search and the leaderboards](16-ranking.md).
