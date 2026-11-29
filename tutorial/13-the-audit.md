# 13. The audit: checking chunks by code

**What you will learn**

- what `ragcourt audit` does, and why it needs no chat model;
- the eight checks, and what each one means for retrieval;
- measured and estimated sizes;
- how to see the cuts on your own text, and how to use the audit in CI.

```text
ragcourt audit my_docs/
ragcourt audit my_docs/ --chunker "recursive:size=256,overlap=32" --chunker markdown
ragcourt audit my_docs/ --show guide.md
```

The audit cuts your documents with each chunker and checks every chunk **by code**: no question, no
chat model, seconds. With no `--chunker`, it audits the four native chunkers with their defaults (chapter
4) and every chunker of your own. It is the first thing to run on new documents: it shows problems a
ranking would only show as a lower score.

## The eight checks

| Check | Flags a chunk that… | Why it matters | What to do |
|---|---|---|---|
| `cut.mid_sentence` | ends in the middle of a sentence the next chunk finishes | the answer may be split in two | a sentence-aware chunker, or a size that fits your paragraphs |
| `context.no_heading` | sits under a heading it does not contain | "Set it to 30" means nothing without "Timeouts" | `markdown`, or a chunker that keeps headings |
| `split.table` | holds some but not all rows of a table | a row and its column names end up apart | a larger size, or a structure-aware chunker |
| `split.code` | holds part of a code block | half an example is misleading | the same |
| `boilerplate.repeated` | is at least half lines that repeat in 30% or more of your documents (headers, footers, menus) | noise that matches many questions | remove boilerplate before chunking |
| `duplicate.near` | is 90% the same text (word 5-grams) as an earlier chunk | duplicates crowd real answers out of the top k | remove duplicates |
| `size.tiny` | has fewer than 20 tokens | too little to answer anything | merge small pieces |
| `size.over_limit` | is longer than the embedder reads | **the end of the chunk is never embedded**, silently | a smaller size, or an embedder with a longer limit |

Each check has a near miss it must not flag: a sentence that really ends, a chunk that starts with its
heading, a table kept whole. The thresholds are settings (`[audit]`, chapter 20), and every detail is in
[the audit reference](../docs/audit.md).

## Reading it

Here is part of the audit `ragcourt demo` computes on the bundled documents, with two chunkers:

```text
Chunk sizes (tokens)
====================
chunker                   chunks  median  p95  max  sizes
------------------------  ------  ------  ---  ---  ---------
recursive                     14     339  518  518  estimated
fixed:size=128,overlap=0      36     148  163  173  estimated

Findings: chunks flagged (share)
================================
check                 recursive  fixed:size=128,overlap=0
--------------------  ---------  ------------------------
cut.mid_sentence      0 (0%)     23 (64%)
context.no_heading    1 (7%)     21 (58%)
split.table           0 (0%)     2 (6%)
```

`fixed` at 128 tokens ends 64% of its chunks mid-sentence and leaves 58% without their heading; `recursive`
almost never does. That does not yet say `fixed` retrieves worse (that is what `rank` measures), but it
says where to look. Under the tables, two examples per check and chunker:

```text
- split.table: configuration.md [0:605] chunk 2: cuts a table of 10 rows at offset 225
    starts 'Larkspur Docs · version 3.2\n\n# Configuration\n\nEvery setting '
    ends   '_inflight | LARKSPUR_MAX_INFLIGHT | 200 | jobs taken but not'
```

## Sizes: measured or estimated

Sizes are counted in the **embedder's own tokens** when the embedder answers (through Ollama, each
chunk's count is the one Ollama reports): labelled **measured**. Without an embedder (Ollama is not
running, say), sizes are characters / 4 and labelled **estimated**, everywhere. The audit still runs. The
demo's sizes are estimated: it contacts no model.

**The input limit** in force is measured once per model (chapter 3). A chunk whose measured count
reaches the limit was cut, and is flagged `size.over_limit`. When the embedder does not answer, the limit
comes from a table of well-known models, or is unknown and the check is skipped, with a note.

## Seeing the cuts

`--show guide.md` prints the document with the boundaries marked. From the bundled `timeouts.md`, cut by a
40-token `fixed` chunker:

```text
## The drain timeout

When a worker is asked to stop, it⟧ ⟦90 cut.mid_sentence context.no_heading⟧stops taking new jobs and waits for the running ones to finish. The
`--drain-timeout` option, 30 seconds by default, sets how long it waits. Jobs still running after the
drain⟧ ⟦91 cut.mid_sentence context.no_heading⟧timeout are returned to their queue and attempted again by another worker, and the attempt is not
counted against them.
```

`⟦90 …⟧` is where chunk 90 starts, with the checks it fails; `⟧` is where a chunk ends. Here the chunker
cut a sentence in half and left the chunk without its heading, `## The drain timeout`.

## In a script or CI

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    docs = str(corpus_path())
    assert main(["audit", docs, "--chunker", "markdown", "--embedder", "fake", "-q"]) == 0
    code = main(
        ["audit", docs, "--chunker", "fixed:size=40,overlap=0", "--fail-on", "cut.mid_sentence", "-q"]
    )
    assert code == 3  # a check named by --fail-on fired
```

```text
ragcourt audit docs/ --fail-on split.table cut.mid_sentence
```

exits with code 3 when one of those checks fires, so a CI job can fail the build when a change to the
documents or the chunker starts cutting tables. `--json` gives the whole audit as data.

**Next:** [how ragcourt writes and checks questions](14-writing-questions.md).
