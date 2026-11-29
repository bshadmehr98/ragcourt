"""The ``multi_query`` retriever: a chat model rewords the question; every wording is searched (0007).

The prompt is ``retriever.multi_query.txt``, given by ragcourt with the one client (replies are kept, so a
question is reworded once, ever); the model is the writer's unless ``model`` names one. The question and
its ``n`` rewordings are searched by the base retriever, and the lists are fused by reciprocal rank
(k = 60). The rewordings are noted for the results and for blame (``retriever.rewrite``). The model sees
only the question, never a quote or a document.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import cast

from ragcourt.errors import ConfigError
from ragcourt.stages import retriever
from ragcourt.stages.wrappers import base_search
from ragcourt.types import ChatRequest, ModelClient, Search, Vector

Note = Callable[[str, list[str]], None]


def read_queries(reply: str, count: int) -> list[str]:
    """Up to ``count`` distinct rewordings from a ``{"queries": [...]}`` reply; none when unreadable."""
    try:
        data: object = json.loads(reply[reply.find("{") : reply.rfind("}") + 1])
    except json.JSONDecodeError:
        return []
    listed = cast(dict[str, object], data).get("queries") if isinstance(data, dict) else None
    if not isinstance(listed, list):
        return []
    texts = [item.strip() for item in cast(list[object], listed) if isinstance(item, str) and item.strip()]
    return list(dict.fromkeys(texts))[:count]


def rank_fusion(lists: list[list[tuple[int, float]]], depth: int) -> list[tuple[int, float]]:
    """Reciprocal-rank fusion (k = 60) of several ranked lists, best first, ties by index."""
    fused: dict[int, float] = {}
    for ranked in lists:
        for rank, (index, _) in enumerate(ranked, start=1):
            fused[index] = fused.get(index, 0.0) + 1 / (60 + rank)
    order = sorted(fused, key=lambda index: (-fused[index], index))
    return [(index, fused[index]) for index in order[:depth]]


@retriever("multi_query")
def multi_query(  # noqa: PLR0913 (three inputs of every retriever, three injected, three spec keys)
    chunks: list[str],
    vectors: list[Vector] | None,
    embed_query: Callable[[str], Vector],
    client: ModelClient | None = None,
    prompt: str = "",
    keep_rewrite: Note | None = None,
    base: str = "dense",
    n: int = 3,
    model: str = "",
) -> Search:
    """Search the question and its rewordings, and fuse the lists."""
    if client is None or not prompt or not model:
        raise ConfigError("multi_query needs a chat model; ragcourt gives it one in rank.")
    searched = base_search(base, chunks, vectors, embed_query)

    def search(query: str, depth: int) -> list[tuple[int, float]]:
        text = prompt.replace("{{question}}", query).replace("{{n}}", str(n))
        queries = read_queries(client.chat(ChatRequest(model, text)), n)
        if keep_rewrite is not None:
            keep_rewrite(query, queries)
        return rank_fusion([searched(wording, depth) for wording in [query, *queries]], depth)

    return search
