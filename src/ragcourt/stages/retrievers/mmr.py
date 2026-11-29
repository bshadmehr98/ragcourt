"""The ``mmr`` retriever: maximal marginal relevance over a base list (change 0007, design §7.3).

The base retriever's list is re-ordered: each next chunk is the one with the best
``lambda_mult * relevance - (1 - lambda_mult) * similarity`` to the chunks already chosen, where relevance
is the base score scaled to 0..1 and similarity the cosine of the chunk vectors. ``lambda_mult=1`` keeps
the base order; lower values push near-duplicates down. (The record's ``lambda`` is a Python keyword, so
the parameter is named as in LangChain.) Scores are the new ranks, best first.
"""

from __future__ import annotations

from collections.abc import Callable

from ragcourt.errors import ConfigError
from ragcourt.stages import retriever
from ragcourt.stages.wrappers import base_search
from ragcourt.types import Search, Vector


def _unit(vector: Vector) -> Vector:
    length = sum(value * value for value in vector) ** 0.5
    return [value / length for value in vector] if length else vector


def _cosine(first: Vector, second: Vector) -> float:
    return sum(a * b for a, b in zip(first, second, strict=False))


def diversify(ranked: list[tuple[int, float]], vectors: list[Vector], lambda_mult: float) -> list[int]:
    """The indices of ``ranked`` in maximal-marginal-relevance order (ties by the base order).

    Each candidate's likeness to the chunks already chosen is kept and updated with the one chosen last,
    so a list of n candidates costs n * n / 2 cosines, not n cubed.
    """
    if not ranked:
        return []
    scores = [score for _, score in ranked]
    low, high = min(scores), max(scores)
    relevance = [(score - low) / (high - low) if high > low else 1.0 for score in scores]
    units = [_unit(vectors[index]) for index, _ in ranked]
    likeness = [0.0] * len(ranked)
    chosen: list[int] = []
    left = list(range(len(ranked)))
    while left:
        best = max(
            left,
            key=lambda at: (lambda_mult * relevance[at] - (1 - lambda_mult) * likeness[at], -at),
        )
        chosen.append(best)
        left.remove(best)
        for position in left:
            likeness[position] = max(likeness[position], _cosine(units[position], units[best]))
    return [ranked[position][0] for position in chosen]


@retriever("mmr")
def mmr(
    chunks: list[str],
    vectors: list[Vector] | None,
    embed_query: Callable[[str], Vector],
    base: str = "dense",
    lambda_mult: float = 0.7,
) -> Search:
    """The base list re-ordered by maximal marginal relevance."""
    if vectors is None:
        raise ConfigError("The mmr retriever needs an embedder: it compares chunk vectors.")
    if not 0 <= lambda_mult <= 1:
        raise ConfigError(f"mmr: lambda_mult is between 0 and 1, not {lambda_mult}.")
    searched = base_search(base, chunks, vectors, embed_query)

    def search(query: str, depth: int) -> list[tuple[int, float]]:
        order = diversify(searched(query, depth), vectors, lambda_mult)
        return [(index, float(len(order) - place)) for place, index in enumerate(order)]

    return search
