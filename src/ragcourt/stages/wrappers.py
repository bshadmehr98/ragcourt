"""What the wrapper retrievers share: building their base retriever (change 0007, design §7.3).

A wrapper (``mmr``, ``parent_child``, ``multi_query``, ``hyde``) names a base retriever, ``base=dense``,
found through the registry as ``hybrid`` finds ``dense`` and ``bm25``, so no stage imports another. One
level only: a base is ``dense``, ``bm25`` or ``hybrid``, never a wrapper or a stage that runs a model,
so blame can always compare a wrapper with its base and the base needs no download.
"""

from __future__ import annotations

from collections.abc import Callable

from ragcourt import stages
from ragcourt.errors import ConfigError
from ragcourt.stages.specs import takes
from ragcourt.types import Search, Vector

BASES = ("dense", "bm25", "hybrid")  # a base runs no model of its own, so it needs no consent (0007)


def is_wrapper(name: str) -> bool:
    """True for a retriever that names a base retriever."""
    return takes(stages.find("retriever", name).function, "base")


def check_base(base: str) -> None:
    """Refuse a base other than ``dense``, ``bm25`` or ``hybrid``, before anything runs."""
    if base not in BASES:
        raise ConfigError(f"base={base} cannot be a base; a wrapper's base is dense, bm25 or hybrid.")


def base_search(
    base: str, chunks: list[str], vectors: list[Vector] | None, embed_query: Callable[[str], Vector]
) -> Search:
    """The base retriever built on these chunks."""
    check_base(base)
    built: Search = stages.find("retriever", base).function(chunks, vectors, embed_query)
    return built
