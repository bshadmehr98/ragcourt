# Audit checks

`ragcourt audit FOLDER` cuts your documents with each chunker and checks every chunk by code
([command line](cli.md#audit)). No chat model is called. The same checks are counted for the chosen
chunker of every `rank` (`audit` in `results.json`).

## Sizes: measured or estimated

Sizes are counted in the **embedder's own tokens** when it answers: through Ollama each chunk is embedded
in its own call, and its count is the one Ollama reports. These sizes are labelled **measured**. When the
embedder does not answer (Ollama is not running), or cannot count (an endpoint), sizes are characters / 4,
rounded up, and labelled **estimated** everywhere, including in the details of `size.tiny` and
`size.over_limit`. The audit runs either way.

**The input limit** is the most tokens the embedder reads; the rest is ignored without a warning. For an
Ollama model it is measured once, in force ([models](models.md#embedding-models-limits-prefixes-counts)).
A measured count can never pass the limit, because Ollama reports how much it read: a measured count that
**reaches** the limit is a chunk that was cut, and is flagged. When the embedder does not answer, the limit
comes from a table of known models; for any other model it is unknown and `size.over_limit` is skipped,
with a note.

## The checks

In the order they are reported. Each has a stable code, for `--fail-on` and for scripts.

| Code | Flags a chunk that… | Not flagged (the near miss) | Threshold (`[audit]`) | What to do |
|---|---|---|---|---|
| `cut.mid_sentence` | ends where the source goes on with the same sentence | a last visible character that closes a sentence or a clause (`.` `!` `?` `:` `;` `}` `*` `»`, a backtick, a vertical bar, or a closing quote or bracket), an end at a blank line, a heading, a list item, a table row, a code fence or the end of the document, an end inside a code block | — | a sentence-aware chunker (`sentence`, `recursive`), or a size that fits your paragraphs |
| `context.no_heading` | lies under a heading whose text it does not contain | a chunk that starts with a heading, or repeats the nearest heading above it; text before the first heading | — | `markdown`, or a chunker that keeps headings |
| `split.table` | holds part, but not all, of a table | a table kept whole in one chunk | — | a larger size, or a structure-aware chunker |
| `split.code` | holds part, but not all, of a fenced or indented code block | a code block kept whole | — | the same |
| `boilerplate.repeated` | has at least half its non-empty lines repeated across the documents (headers, footers, menus) | a line repeated within one document only | `repeated_line_share` 0.3: a line in at least 30% of the documents (and in two or more) is boilerplate; `boilerplate_share` 0.5 | strip the boilerplate before chunking |
| `duplicate.near` | is nearly the same text as an earlier chunk: the Jaccard similarity of their word 5-grams reaches the threshold | similar but different text | `near_duplicate_jaccard` 0.9 | remove duplicates: they crowd real answers out of the top k |
| `size.tiny` | has fewer tokens than the threshold | — | `tiny_tokens` 20 | merge small pieces; a chunk this small rarely answers anything |
| `size.over_limit` | is longer than the embedder reads (measured: reaches the limit; estimated: passes it) | — | the embedder's input limit | a smaller size, or an embedder with a longer limit: **the end of this chunk is never embedded** |

What the checks see in a document:

- **Headings**: `#` to `######` lines, and lines underlined with `===`, `---`, `~~~` or `^^^` (Markdown and
  reStructuredText); HTML headings arrive as `#` lines.
- **Tables**: runs of two or more lines starting with `|` (HTML tables arrive in this form).
- **Code blocks**: fenced with three backticks or `~~~`, and indented by four spaces after a blank line
  (HTML `<pre>` arrives fenced). Nothing inside a fenced block is read as a heading or a table.

Each flag carries a short detail: the last words before a mid-sentence cut, the heading a chunk lost, the
size of a table or code block and where it starts, how many lines repeat, the similarity and the earlier
chunk, the size.

## Reading the output

```text
check                 recursive  fixed:size=128,overlap=0
--------------------  ---------  ------------------------
cut.mid_sentence      0 (0%)     23 (64%)
context.no_heading    1 (7%)     21 (58%)
split.table           0 (0%)     2 (6%)
```

(From `ragcourt demo`, on the bundled documents.) Each cell is the number of chunks a check flagged, and
its share of that chunker's chunks. Then two examples per check and chunker:

```text
- split.table: configuration.md [0:605] chunk 2: cuts a table of 10 rows at offset 225
    starts 'Larkspur Docs · version 3.2\n\n# Configuration\n\nEvery setting '
    ends   '_inflight | LARKSPUR_MAX_INFLIGHT | 200 | jobs taken but not'
```

`--show DOC` prints the whole document with the boundaries: `⟦12⟧` where chunk 12 starts, `⟧` where a
chunk ends, `⟦12 cut.mid_sentence⟧` when checks flagged it.

```text
When a worker is asked to stop, it⟧ ⟦90 cut.mid_sentence context.no_heading⟧stops taking new jobs and
waits for the running ones to finish.
```

A flag is a reason to look, not a verdict: whether a cut costs answers is what `rank` measures. A chunker
with many `cut.mid_sentence` flags often shows up in blame as `chunker.split`.

## In a script or CI

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    docs = str(corpus_path())
    assert main(["audit", docs, "--chunker", "markdown", "--embedder", "fake", "-q"]) == 0
    # A fixed 40-token window cuts sentences: --fail-on turns that into exit code 3.
    assert (
        main(["audit", docs, "--chunker", "fixed:size=40,overlap=0", "--fail-on", "cut.mid_sentence", "-q"])
        == 3
    )
```

`--json` prints the whole audit as data (its shape is in [command line](cli.md#audit)).
