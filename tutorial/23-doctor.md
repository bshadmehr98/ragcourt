# 23. Doctor: letting a model suggest a chunker

**What you will learn**

- what `ragcourt doctor` asks a model to do;
- how code a model wrote is shown, approved, isolated and validated before it is trusted;
- how its suggestions are measured, and how to read the verdicts.

```text
ragcourt doctor my_docs/
```

`doctor` asks a chat model (the `doctor` role) to look at your documents and suggest how to chunk them.
Then, as everywhere in ragcourt, the suggestion is **measured**, not trusted.

## What happens

1. **Sample**: up to 8 documents (picked by size and type, with a fixed seed), each cut to about 4,000
   characters.
2. **Describe**: the model reports what it sees (headings, tables, code, lists, boilerplate, paragraph
   length) and recommends up to three built-in chunkers with parameters. A recommendation naming an
   unknown chunker or parameter is dropped and reported; one already in `[search] chunkers` is measured as
   a baseline.
3. **Write** (skip with `--no-code`): the model may write one chunker, a Python function
   `chunk(text) -> list[str]` using only the standard library. It is saved to `.ragcourt/doctor/<hash>.py`.
4. **Ask**: the code is printed in full with its SHA-256, and you are asked whether to run it. It never
   runs without your yes, or `--approve SHA256` matching exactly that file:

   ```text
   ragcourt doctor my_docs/ --approve 3f9a…    # the full hash printed before
   ```

   Code holding invisible control characters (which could hide part of it from you) is rejected without
   asking.
5. **Run apart**: in a separate Python process (`python -I`), in an empty temporary folder, with an
   environment without keys or proxies, one document at a time, with a time limit (10 s per document,
   `--timeout`) and an output size limit. This protects against hangs and crashes; it is **not** a security
   sandbox. Your approval is the safety step, so read the code.
6. **Validate**: the output must be a list of non-empty strings, each found in the document. Otherwise the
   chunker is rejected and the first failure is shown.
7. **Measure**: the recommendations and the written chunker join the chunkers of `[search] chunkers` on the
   same questions, each with the first embedder, `dense` retrieval and no reranker. A suggestion is called
   **better** only when the paired interval on held-out questions says so; otherwise the output says
   "no significant difference" or "worse", with the numbers.

## Run offline

From `examples/doctor.py`: a scripted doctor recommends `sentence:size=120` and writes a chunker that cuts
at blank lines. The first run shows the code and does not run it; the second approves its exact hash.

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.core.doctor import code_hash
from ragcourt.testing import ScriptedReplies, corpus_path, offline_project

ADVICE = '{"structure": {"headings": "Markdown"}, "recommendations": [{"chunker": "sentence:size=120"}]}'
CODE = "def chunk(text):\n    return [part for part in text.split('\\n\\n') if part.strip()]\n"


class Doctor(ScriptedReplies):
    """The scripted writer and judge, plus the doctor's advice and code."""

    def __call__(self, prompt: str) -> str:
        if prompt.startswith("You advise on how to chunk"):
            return ADVICE
        if prompt.startswith("Write a Python chunker"):
            return CODE
        return super().__call__(prompt)


with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder), Doctor()):
    assert main(["doctor", str(corpus_path()), "-q"]) == 0  # shown, not run: nobody approved it
    assert main(["doctor", str(corpus_path()), "--approve", code_hash(CODE), "-q"]) == 0
```

## Reading the verdicts

From that example (the scripted models and the fake embedders, so the numbers say nothing about real
models):

```text
sentence:size=120: no significant difference from the best baseline, fixed:size=60,overlap=0 (-0.10 [-0.20, +0.00]).
doctor-19bf2b3c: no significant difference from the best baseline, fixed:size=60,overlap=0 (+0.00 [-0.10, +0.10]).
```

The numbers are the difference from the best built-in and its paired 95% interval (chapter 12), over the
kinds of question the leaderboard ranks. Both intervals contain 0: on these few questions neither
suggestion can be told apart from the best built-in, so neither is called better. With an interval all
above 0 the verdict would be "better than", all below 0 "worse than". The written chunker is named
`doctor-<first 8 hex digits of its hash>` in leaderboards.

A model's opinion of your documents is a good place to start; it is not evidence. This is why every
suggestion goes through the same measurement as everything else. To keep a suggestion, add its spec to
`[search] chunkers`, or copy the written chunker into a stage of your own (chapter 21).

**Next:** [files, the cache and long runs](24-files-and-long-runs.md).
