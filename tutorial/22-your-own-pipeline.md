# 22. Measuring the retrieval system you already have

**What you will learn**

- how to measure an existing retrieval system (a vector database, a framework's retriever) without
  rebuilding it;
- what ragcourt can and cannot say about a system it did not build;
- how its misses are blamed.

## One function

If you already run a retrieval system, you don't have to rebuild it from ragcourt's stages. Wrap it in one
function: a question and a depth in, your chunk texts out, best first.

```text
# ragcourt_stages/mine.py
from ragcourt.stages import pipeline, pipeline_chunks

@pipeline("mine")
def mine(query: str, depth: int) -> list[str]:
    hits = my_index.search(query, limit=depth)   # your vector database, your framework
    return [hit.text for hit in hits]            # the chunk texts, best first

@pipeline_chunks("mine")                          # optional, and worth it
def mine_chunks() -> list[str]:
    return [chunk.text for chunk in my_index.all_chunks()]
```

```text
ragcourt rank my_docs/ --pipeline mine --no-search    # only your system: no embedding model needed
ragcourt rank my_docs/ --pipeline mine                # and beside the best pipeline ragcourt finds
ragcourt explain                                      # why each question your system missed was missed
```

ragcourt asks your function every question (with depth 50), finds where each returned text lies in your
documents, and scores your system on the same held-out questions, with the same metrics and intervals as
any pipeline. Without `--no-search` it first runs its own search and puts your system on a board beside
the best pipeline it found. The run is then about **your** system: the summary, the ceilings, `explain`
and the report show its misses.

Run offline, with a tiny keyword index standing in for your database (from `examples/own_pipeline.py`):

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

MINE = f"""
from pathlib import Path

from ragcourt.stages import pipeline, pipeline_chunks

CHUNKS = []
for path in sorted(Path({str(corpus_path())!r}).glob("*.md")):
    CHUNKS += [part.strip() for part in path.read_text().split("\\n\\n") if len(part.strip()) > 80]


@pipeline("mine")
def mine(query: str, depth: int) -> list[str]:
    words = set(query.lower().split())

    def shared_words(chunk: str) -> int:
        return len(words & set(chunk.lower().split()))

    return sorted(CHUNKS, key=shared_words, reverse=True)[:depth]


@pipeline_chunks("mine")
def mine_chunks() -> list[str]:
    return CHUNKS
"""

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    (Path(folder) / "ragcourt_stages").mkdir()
    (Path(folder) / "ragcourt_stages" / "mine.py").write_text(MINE)
    assert main(["rank", str(corpus_path()), "--pipeline", "mine", "--no-search", "--yes", "-q"]) == 0
    assert main(["explain", "-q"]) == 0
```

## What ragcourt cannot see

- **Text that is not text of your documents.** If your system rewrites chunks, or adds a title or a
  summary to each, the text is found nowhere, so it cannot hold a quote. It keeps its rank and its words
  count against token precision and the token budget; how many such texts there were is said under the
  board. A text found in more than one place is counted the same way. If no text at all is found, the run
  stops and says so.
- **Inside your system.** ragcourt sees ranks, not your embedder or your search method. So a chunk your
  system does not return is `retrieval.not_found`, not an `embedder` or `retriever` cause. Returned below
  k, it gets the `ranking` causes as usual.
- **Your chunks, unless you list them.** With `@pipeline_chunks`, a quote cut in two by your chunking is
  traced to your chunker (`chunker.split` and the others), and BM25 over your chunks is a probe. Without
  it, such a miss is `retrieval.not_found` with a note.

A miss is `confirmed` when a pipeline ragcourt measured in the same run finds the question; the fix names
it. That shows the question can be found on your documents, not which stage of your system lost it.

Your function runs in-process like any stage of yours (chapter 21), once per question; the plan says so
before it is called. What it contacts is your code's business: the question's text goes wherever your
code sends it. Nothing in your system is chosen or tuned. One pipeline per run. The details are in
[the stages reference](../docs/stages.md#your-own-pipeline).

**Next:** [doctor: letting a model suggest a chunker](23-doctor.md).
