# 2. Install ragcourt and see it work

**What you will learn**

- how to install ragcourt and what it needs;
- how to see real output in a minute, with no model;
- how to run every command offline with the bundled fakes, which the rest of the tutorial uses;
- the commands of a first real run.

## What you need

- Python 3.11 or newer.
- For real runs, [Ollama](https://ollama.com): it runs language and embedding models on your own machine.
  ragcourt uses it by default, so nothing is sent to the internet. You do not need it for this chapter.

```text
pip install git+https://github.com/bshadmehr98/ragcourt
```

(ragcourt 0.1 is not on PyPI yet; from its first release this is `pip install ragcourt`, and an extra such
as `pdf` is `pip install 'ragcourt[pdf]'`. From the repository an extra is
`pip install 'ragcourt[pdf] @ git+https://github.com/bshadmehr98/ragcourt'`. The extras are listed in
[the install reference](../docs/install.md): `pdf`, `tokens`, `chonkie`, `langchain`, `llamaindex`,
and two that bring torch, `local` (sentence-transformers 5 or newer) and `colbert`.)

## See it first

```text
ragcourt demo
```

In under a minute, with no model and no network, `demo` prints:

1. an **audit** of a small bundled set of documents, computed on the spot: how two chunkers cut them;
2. a real **ranking** of those documents, recorded once with local models on a laptop (the output says
   when and on which machine): four leaderboards, one per stage;
3. three questions the best pipeline missed, each with the stage that lost it;
4. the path of the same results as one HTML page.

Here is one of those missed questions, as `demo` prints it:

```text
d75e6294fdd4 [negation] What does the sweeper never do regarding dead jobs?
  quote (scheduling.md): Dead jobs are never deleted by the sweeper.
  cause: ranking.not_rescued, confirmed
  evidence: retrieved at rank 2, below k = 1; no reranker
  fix: a reranker that lifts it, or a larger k: with reranker llm it reaches the top k (measured in this run)
```

Don't worry if the words are new: by chapter 18 every one of them will be. The point for now: the right
passage was found, but second, and only the first one counted (that recording used k = 1), and a
reranker measured in the same run would have lifted it.

## The bundled documents

ragcourt ships 13 short made-up documents about a fictional job queue called **Larkspur**: how jobs are
queued, retried, timed out and scheduled. They are in Markdown, plain text, reStructuredText and HTML, and
hold on purpose every case the audit and the blame know (tables, code blocks, repeated headers,
look-alike passages, rare terms). The rest of the tutorial uses them for examples. Their folder is
`ragcourt.testing.corpus_path()`.

```text
Larkspur Docs · version 3.2

# Timeouts

Every running job has a timeout. When a job runs longer than its timeout, Larkspur stops it and records
the attempt as failed. The default timeout is 300 seconds, and a job can set its own when it is enqueued.
```

## Try every command offline

`ragcourt.testing` also ships **fakes**: a scripted model that writes and judges questions the way a
careful model would, a fake embedder that turns text into vectors without a model, and a fake Ollama
server. `offline_project(folder)` sets them up in a folder, so every command runs in seconds with no model
and no network:

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    assert main(["audit", str(corpus_path()), "--embedder", "fake", "-q"]) == 0  # how chunkers cut
    assert main(["rank", str(corpus_path()), "--yes", "-q"]) == 0  # questions, the search, the blame
    assert main(["explain", "-q"]) == 0  # why each missed question was missed
```

`main(argv)` is the command line itself: `main(["rank", folder, "--yes"])` is `ragcourt rank folder
--yes`, and returns its exit code. Every Python block in this tutorial runs like this, and ragcourt's
tests run all of them, so what you read is what the code does. The fakes are not good models: their
numbers tell you nothing about real models. For real-looking numbers, the tutorial quotes the recorded
run of `demo` and the real runs of chapter 26. The [examples folder](../examples/README.md) has one such
script per feature.

## Your first real run

With Ollama running:

```text
ragcourt setup                   # once: picks local models that fit your machine, asks before downloading
ragcourt audit my_docs/          # seconds: how each chunker cuts your text (chapter 13)
ragcourt rank my_docs/ --quick   # minutes: where the misses are; names no winner (chapter 16)
ragcourt rank my_docs/           # about an hour: the full ranking; reuses the quick look's questions
ragcourt explain                 # why each missed question was missed (chapter 17)
ragcourt report                  # the same results as one HTML page
```

`my_docs/` is a folder of `.md`, `.txt`, `.rst` or `.html` files (subfolders too; hidden files and
folders are skipped), or PDFs after `pip install 'ragcourt[pdf]'` ([PDF](../docs/pdf.md)). Run ragcourt
from your project folder: it keeps its files in `.ragcourt/` there (chapter 24).

**Next:** [documents, text and tokens](03-documents-and-tokens.md).
