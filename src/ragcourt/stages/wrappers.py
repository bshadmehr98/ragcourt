"""What the wrapper retrievers share: building their base retriever (change 0007, design §7.3).

A wrapper (``mmr``, ``parent_child``, ``multi_query``, ``hyde``) names a base retriever, ``base=dense``,
found through the registry as ``hybrid`` finds ``dense`` and ``bm25``, so no stage imports another. One
level only: a wrapper's base is never a wrapper, so blame can always compare a wrapper with its base.
"""

from __future__ import annotations

import inspect
from collections.abc import Callable

from ragcourt import stages
from ragcourt.errors import ConfigError
from ragcourt.types import Search, Vector


def is_wrapper(name: str) -> bool:
    """True for a retriever that names a base retriever."""
    return "base" in inspect.signature(stages.find("retriever", name).function).parameters


def base_search(
    base: str, chunks: list[str], vectors: list[Vector] | None, embed_query: Callable[[str], Vector]
) -> Search:
    """The base retriever built on these chunks; a wrapper as a base is refused."""
    if is_wrapper(base):
        raise ConfigError(f"base={base} is itself a wrapper; a wrapper's base is dense, bm25 or hybrid.")
    built: Search = stages.find("retriever", base).function(chunks, vectors, embed_query)
    return built
