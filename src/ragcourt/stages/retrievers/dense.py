"""The ``dense`` retriever: cosine similarity, exact, in memory (design §7.3).

The search is exact (no approximate index in 0.1), so a chunk is never lost to approximation (design §9.1).
Ties in score are broken by chunk index, so results are deterministic.
"""

from __future__ import annotations

from collections.abc import Callable

from ragcourt.errors import ConfigError
from ragcourt.stages import retriever
from ragcourt.stages.scoring import dot, top, unit
from ragcourt.types import Search, Vector


@retriever("dense")
def dense(chunks: list[str], vectors: list[Vector] | None, embed_query: Callable[[str], Vector]) -> Search:
    """Rank chunks by cosine similarity of their vectors to the question's."""
    if vectors is None:
        raise ConfigError("The dense retriever needs an embedder.")
    normalized = [unit(vector) for vector in vectors]
    del chunks

    def search(query: str, depth: int) -> list[tuple[int, float]]:
        question = unit(embed_query(query))
        scores = {index: dot(question, vector) for index, vector in enumerate(normalized)}
        return top(scores, depth)

    return search
