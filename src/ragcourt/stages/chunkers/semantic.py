"""The ``semantic`` chunker: sentences grouped while neighbours stay similar (change 0007).

Each sentence (the reference rules of ``text_units``) is embedded by the ``embed`` ragcourt gives, through
the cache, with the embedding model ``model`` (by default the search step's embedder, which the plan
names). A chunk ends where the similarity of two neighbouring sentences falls below the ``percentile``-th
of all of them in the document; a group longer than ``size`` tokens is packed into several chunks. The text
is never rewritten: every chunk is a span of the document.
"""

from __future__ import annotations

import itertools
from collections.abc import Callable

from ragcourt.errors import ConfigError
from ragcourt.stages import chunker
from ragcourt.stages.scoring import cosine
from ragcourt.stages.splitting import Span, TokenIndex, as_strings, check_size, pack, sentences
from ragcourt.types import Vector

Embed = Callable[[list[str]], list[Vector]]


def cut_after(similarities: list[float], percentile: float) -> set[int]:
    """The positions after which a chunk ends: similarities below the ``percentile``-th of them."""
    if not similarities:
        return set()
    ordered = sorted(similarities)
    threshold = ordered[min(len(ordered) - 1, int(len(ordered) * percentile / 100))]
    return {position for position, value in enumerate(similarities) if value < threshold}


@chunker("semantic")
def semantic(
    text: str, embed: Embed | None = None, model: str = "", size: int = 512, percentile: float = 25
) -> list[str]:
    """Sentences grouped until the meaning shifts, each group packed up to ``size`` tokens."""
    del model  # it names the model ragcourt embeds with; the stage only receives ``embed``
    check_size(size)
    if embed is None:
        raise ConfigError("The semantic chunker needs an embedding model; ragcourt gives it one in rank.")
    if not 0 <= percentile <= 100:
        raise ConfigError(f"semantic: percentile is between 0 and 100, not {percentile}.")
    spans = sentences(text)
    vectors = embed([text[start:end] for start, end in spans]) if len(spans) > 1 else []
    cuts = cut_after([cosine(a, b) for a, b in itertools.pairwise(vectors)], percentile)
    index = TokenIndex(text)
    chunks: list[Span] = []
    group: list[Span] = []
    for position, span in enumerate(spans):
        group.append(span)
        if position in cuts or position == len(spans) - 1:
            chunks += pack(index, group, size)
            group = []
    return as_strings(text, chunks)
