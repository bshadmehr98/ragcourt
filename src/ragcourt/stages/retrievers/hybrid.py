"""The ``hybrid`` retriever: dense and BM25 fused, by rank or by score (design §7.3, change 0007).

``fusion=rrf`` (the default): each list contributes ``weight / (k + rank)``; ``k`` is 60 as in the original
paper. ``fusion=convex``: each list's scores are min-max normalised to 0..1 and summed as
``alpha * dense + (1 - alpha) * bm25``; a chunk missing from a list scores 0 there. The two lists are taken
to the same depth as the fused one, so a chunk in either list can be fused.
"""

from __future__ import annotations

from collections.abc import Callable

from ragcourt import stages
from ragcourt.errors import ConfigError
from ragcourt.stages import retriever
from ragcourt.stages.scoring import Ranked, fuse, normalised, top
from ragcourt.types import Search, Vector


def convex(dense: Ranked, keyword: Ranked, alpha: float) -> dict[int, float]:
    """``alpha`` times the normalised dense score plus ``1 - alpha`` times the normalised BM25 score."""
    first, second = normalised(dense), normalised(keyword)
    return {
        index: alpha * first.get(index, 0.0) + (1 - alpha) * second.get(index, 0.0)
        for index in first.keys() | second.keys()
    }


@retriever("hybrid")
def hybrid(  # noqa: PLR0913 (each parameter is a key of the spec: hybrid:fusion=convex,alpha=0.5)
    chunks: list[str],
    vectors: list[Vector] | None,
    embed_query: Callable[[str], Vector],
    k: int = 60,
    dense_weight: float = 1.0,
    bm25_weight: float = 1.0,
    fusion: str = "rrf",
    alpha: float = 0.5,
) -> Search:
    """Fuse the dense and BM25 rankings."""
    if fusion not in ("rrf", "convex") or not 0 <= alpha <= 1:
        raise ConfigError(f"hybrid: fusion is rrf or convex (not {fusion!r}), alpha between 0 and 1.")
    dense = stages.find("retriever", "dense").function(chunks, vectors, embed_query)
    keyword = stages.find("retriever", "bm25").function(chunks, vectors, embed_query)

    def search(query: str, depth: int) -> list[tuple[int, float]]:
        lists = [dense(query, depth), keyword(query, depth)]
        if fusion == "convex":
            return top(convex(lists[0], lists[1], alpha), depth)
        return top(fuse(lists, [dense_weight, bm25_weight], k), depth)

    return search
