"""The ``hyde`` retriever: a chat model writes a passage that would answer the question; it is searched
in the question's place (hypothetical document embeddings, change 0007).

The prompt is ``retriever.hyde.txt``, given by ragcourt with the one client (replies are kept); the model is
the writer's unless ``model`` names one. The passage is embedded as a document (the ``embed`` ragcourt
gives, through the cache), not as a question, and searched by the base retriever. It is noted for the
results and for blame (``retriever.rewrite``). The model sees only the question; an empty or unreadable
reply searches the question itself.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import cast

from ragcourt.errors import ConfigError
from ragcourt.stages import retriever
from ragcourt.stages.wrappers import base_search
from ragcourt.types import ChatRequest, ModelClient, Search, Vector

Embed = Callable[[list[str]], list[Vector]]
Note = Callable[[str, list[str]], None]


def read_passage(reply: str) -> str:
    """The passage of a ``{"passage": "..."}`` reply, or "" when there is none."""
    try:
        data: object = json.loads(reply[reply.find("{") : reply.rfind("}") + 1])
    except json.JSONDecodeError:
        return ""
    passage = cast(dict[str, object], data).get("passage") if isinstance(data, dict) else None
    return passage.strip() if isinstance(passage, str) else ""


@retriever("hyde")
def hyde(  # noqa: PLR0913 (three inputs of every retriever, four injected, two spec keys)
    chunks: list[str],
    vectors: list[Vector] | None,
    embed_query: Callable[[str], Vector],
    client: ModelClient | None = None,
    prompt: str = "",
    embed: Embed | None = None,
    keep_rewrite: Note | None = None,
    base: str = "dense",
    model: str = "",
) -> Search:
    """Search a hypothetical answer passage instead of the question."""
    if client is None or not prompt or not model:
        raise ConfigError("hyde needs a chat model; ragcourt gives it one in rank.")

    def as_document(text: str) -> Vector:
        return embed([text])[0] if embed is not None else embed_query(text)

    searched = base_search(base, chunks, vectors, as_document)

    def search(query: str, depth: int) -> list[tuple[int, float]]:
        text = prompt.replace("{{question}}", query)
        passage = read_passage(client.chat(ChatRequest(model, text)))
        if keep_rewrite is not None:
            keep_rewrite(query, [passage] if passage else [])
        return searched(passage or query, depth)

    return search
