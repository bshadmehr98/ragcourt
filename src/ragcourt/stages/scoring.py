"""Vector and score arithmetic the built-in stages share (design §7.3).

Unit vectors and dot products (cosine for unit vectors), scores scaled to 0..1, reciprocal-rank fusion and
the top of a list with ties broken by index, so every stage ranks the same way and deterministically.
"""

from __future__ import annotations

import math

from ragcourt.types import Vector

Ranked = list[tuple[int, float]]


def unit(vector: Vector) -> Vector:
    """The vector scaled to length 1 (a zero vector stays zero)."""
    length = math.sqrt(sum(value * value for value in vector))
    return [value / length for value in vector] if length else vector


def dot(first: Vector, second: Vector) -> float:
    """The dot product of two vectors."""
    return float(sum(a * b for a, b in zip(first, second, strict=False)))


def cosine(first: Vector, second: Vector) -> float:
    """The cosine of two vectors (0 when one is all zeros)."""
    return dot(unit(first), unit(second))


def normalised(ranked: Ranked) -> dict[int, float]:
    """A list's scores scaled to 0..1 (all 1 when they are equal)."""
    if not ranked:
        return {}
    scores = [score for _, score in ranked]
    low, high = min(scores), max(scores)
    return {index: (score - low) / (high - low) if high > low else 1.0 for index, score in ranked}


def fuse(lists: list[Ranked], weights: list[float], k: int = 60) -> dict[int, float]:
    """Reciprocal-rank fusion: each list adds ``weight / (k + rank)`` to each chunk it holds."""
    fused: dict[int, float] = {}
    for ranked, weight in zip(lists, weights, strict=True):
        for rank, (index, _) in enumerate(ranked, start=1):
            fused[index] = fused.get(index, 0.0) + weight / (k + rank)
    return fused


def top(scores: dict[int, float], depth: int) -> Ranked:
    """The ``depth`` best (index, score) pairs, best first, ties by index."""
    order = sorted(scores, key=lambda index: (-scores[index], index))
    return [(index, scores[index]) for index in order[:depth]]
