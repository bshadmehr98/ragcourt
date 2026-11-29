# 21. Your own chunker, embedder, retriever or reranker

**What you will learn**

- how to add a stage of your own in one file, with one decorator;
- what each kind of stage receives and returns;
- how its parameters are set from a spec;
- the rules: names, folders, and what runs where.

Your own code is measured exactly like the built-ins: same questions, same leaderboards, same blame. A
stage is one decorated Python function in a file in `ragcourt_stages/` in your project (or the folder
`stages_dir` or `--stages` names). Every `.py` file there is imported, in sorted order, on every command
but `demo`.

## A chunker

```python
from ragcourt.stages import chunker, find


@chunker("by_paragraph")
def by_paragraph(text: str, min_chars: int = 200) -> list[str]:
    """One chunk per paragraph, skipping paragraphs shorter than min_chars."""
    return [part for part in text.split("\n\n") if len(part) >= min_chars]


assert find("chunker", "by_paragraph").function is by_paragraph
```

Save it as `ragcourt_stages/by_paragraph.py`, then:

```text
ragcourt audit my_docs/ --chunker "by_paragraph:min_chars=400"
ragcourt rank my_docs/ --chunkers "by_paragraph;by_paragraph:min_chars=400;markdown"
```

Parameters are keyword arguments with defaults, set by name in the spec (`by_paragraph:min_chars=400`).
A wrong name lists the right ones. Every chunk must be text found in the document (chapter 4); ragcourt
finds where. `ragcourt audit` with no `--chunker` lists your chunkers beside the built-ins, so you can see
how they cut before ranking.

The same, run offline end to end:

```python
import tempfile
from pathlib import Path

from ragcourt.cli import main
from ragcourt.testing import corpus_path, offline_project

STAGE = """
from ragcourt.stages import chunker


@chunker("by_paragraph")
def by_paragraph(text: str, min_chars: int = 200) -> list[str]:
    return [part for part in text.split("\\n\\n") if len(part) >= min_chars]
"""

with tempfile.TemporaryDirectory() as folder, offline_project(Path(folder)):
    (Path(folder) / "ragcourt_stages").mkdir()
    (Path(folder) / "ragcourt_stages" / "by_paragraph.py").write_text(STAGE)
    assert main(["audit", str(corpus_path()), "--chunker", "by_paragraph:min_chars=100", "-q"]) == 0
```

## The other kinds

| Kind | Decorator | Your function |
|---|---|---|
| chunker | `@chunker("name")` | `(text, **params) -> list[str]` |
| embedder | `@embedder("name")` | `(**params) -> Embedder`: an object with `model`, `max_tokens`, `tokenizer` and `embed(texts, *, as_query=False)` returning `Embedded(vectors, token_counts)`; add a `client` parameter to be given ragcourt's model client |
| retriever | `@retriever("name")` | `(chunks, vectors, embed_query, **params) -> search`, where `search(query, depth)` returns `(chunk index, score)` pairs, best first |
| reranker | `@reranker("name")` | `(query, candidates, **params) -> list[float]`: one score per candidate, higher is better |

A retriever that, say, boosts chunks whose first line shares a word with the question:

```python
from collections.abc import Callable

from ragcourt.stages import retriever


@retriever("title_boost")
def title_boost(
    chunks: list[str],
    vectors: list[list[float]],
    embed_query: Callable[[str], list[float]],
    boost: float = 0.2,
) -> Callable[[str, int], list[tuple[int, float]]]:
    def search(query: str, depth: int) -> list[tuple[int, float]]:
        q = embed_query(query)
        words = set(query.lower().split())
        scores = []
        for index, vector in enumerate(vectors):
            score = sum(a * b for a, b in zip(q, vector))
            title_words = set(chunks[index].split("\n", 1)[0].lower().split())
            bonus = boost if words & title_words else 0.0
            scores.append((index, score + bonus))
        return sorted(scores, key=lambda pair: -pair[1])[:depth]

    return search
```

`--retrievers dense,title_boost,title_boost:boost=0.5` measures it against dense search on your questions.

An embedder of your own is a factory: ragcourt calls it with its parameters and gets an object back. It
must return each text's token count when it can (`None` when it cannot: sizes are then estimated), say
its input limit in `max_tokens`, and never cache (ragcourt's cache wraps it). Exact signatures are in
[the stages reference](../docs/stages.md#your-own-stage-in-one-file).

## What ragcourt can give your stage

A stage asks for something by having a keyword parameter with that name, and ragcourt passes it; such a
parameter cannot be set in a spec.

| Parameter | What you get |
|---|---|
| `client` | the one model client, to call a chat or embedding model through ragcourt (and its kept replies) |
| `embed` | `embed(texts)`: vectors of texts embedded as documents, through the embedding cache |
| `allow_download` | `True` only when you agreed in the plan to download a model your stage runs |
| `keep_rewrite` | for a retriever: `keep_rewrite(question, texts)` notes what you searched in the question's place |
| `prompt`, `seed` | for a reranker: the `reranker.llm` prompt (or your reranker's own file) and the run's seed |

A chunker that groups sentences by meaning, given `embed`:

```python
from ragcourt.stages import chunker
from ragcourt.testing import FakeEmbedder


@chunker("two_topics")
def two_topics(text: str, embed=None) -> list[str]:
    """Split once, before the paragraph least like the one before it."""
    parts = [part for part in text.split("\n\n") if part.strip()]
    if embed is None or len(parts) < 3:
        return parts
    vectors = embed(parts)
    likeness = [sum(a * b for a, b in zip(x, y)) for x, y in zip(vectors, vectors[1:])]
    cut = likeness.index(min(likeness)) + 1
    return ["\n\n".join(parts[:cut]), "\n\n".join(parts[cut:])]


def fake_embed(texts: list[str]) -> list[list[float]]:
    return FakeEmbedder().embed(texts).vectors


text = "Cats purr.\n\nCats nap.\n\nInvoices are due monthly."
assert two_topics(text, embed=fake_embed) == ["Cats purr.\n\nCats nap.", "Invoices are due monthly."]
```

In `rank`, ragcourt gives it `embed` with the search step's embedder. A chunker that calls a model is
not run before the plan is shown.

A built-in stage is the same file in `src/ragcourt/stages/<kind>s/` plus one entry in
`src/ragcourt/stages/catalog.toml` (its tier, what it needs, its licence); `ragcourt stages` and the
contract tests read that list. Your own stages need no entry.

## Rules

- A name is letters, digits, `_`, `.` and `-`. Two stages of one kind with the same name are an error
  naming both files and lines.
- A file can import a helper from the same folder: `from ragcourt_stages.helpers import paragraphs`.
- Your stages run in-process like any Python you write, on every command run from that folder, so don't
  run ragcourt inside a folder you downloaded (chapter 25). Code a *model* wrote is treated differently
  (chapter 23).

**Next:** [measuring the retrieval system you already have](22-your-own-pipeline.md).
