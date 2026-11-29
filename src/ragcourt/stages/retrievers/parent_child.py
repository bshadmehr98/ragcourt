"""The ``parent_child`` retriever: small-to-big retrieval (change 0007, design §7.3).

Each chunk is cut into children by the chunker ``child`` (``recursive`` by default, ``sentence`` for
sentence-window retrieval) at ``child_size`` tokens; the children are embedded by the ``embed`` ragcourt
gives (through the cache, with the pipeline's embedder) and searched by the base retriever; a chunk scores
as its best child, and the chunk, not the child, is returned. So it is measured and blamed on the chunks
of the chunking, like any retriever.
"""

from __future__ import annotations

from collections.abc import Callable

from ragcourt import stages
from ragcourt.errors import ConfigError
from ragcourt.stages import retriever
from ragcourt.stages.specs import offered
from ragcourt.stages.wrappers import base_search, check_base
from ragcourt.types import Search, Vector

Embed = Callable[[list[str]], list[Vector]]


def children(text: str, child: str, child_size: int) -> list[str]:
    """One chunk's children, by the chunker ``child`` (found through the registry), without overlap."""
    function = stages.find("chunker", child).function
    return function(text, size=child_size, **offered(function, {"overlap": 0}))


@retriever("parent_child")
def parent_child(  # noqa: PLR0913 (three inputs of every retriever, the injected embed, three spec keys)
    chunks: list[str],
    vectors: list[Vector] | None,
    embed_query: Callable[[str], Vector],
    embed: Embed | None = None,
    base: str = "dense",
    child_size: int = 128,
    child: str = "recursive",
) -> Search:
    """Search the children; return each chunk at the rank of its best child."""
    del vectors  # the chunks' own vectors are not used: their children are searched
    check_base(base)
    needs_vectors = base != "bm25"
    if embed is None and needs_vectors:
        raise ConfigError("parent_child needs an embedder for its children; ragcourt gives it one in rank.")
    texts: list[str] = []
    parent: list[int] = []
    for number, chunk in enumerate(chunks):
        pieces = children(chunk, child, child_size) or [chunk]
        texts += pieces
        parent += [number] * len(pieces)
    child_vectors = embed(texts) if embed is not None and needs_vectors else None
    searched = base_search(base, texts, child_vectors, embed_query)

    def search(query: str, depth: int) -> list[tuple[int, float]]:
        found: list[tuple[int, float]] = []
        seen: set[int] = set()
        for index, score in searched(query, len(texts)):
            if parent[index] not in seen:
                seen.add(parent[index])
                found.append((parent[index], score))
        return found[:depth]

    return search
