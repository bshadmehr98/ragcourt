"""The ``llm_boundaries`` chunker: a chat model picks where chunks start; the text is never rewritten.

Change 0007, tier 3. The document's sentences (the reference rules of ``text_units``) are taken in windows
of about ``window`` tokens; each window is shown to the model numbered, with the prompt
``chunker.llm_boundaries.txt``, and the model answers the numbers of the sentences that start a new chunk
(``{"cuts": [4, 9]}``). A window always starts a chunk. A reply that cannot be read keeps the window as one
chunk. Replies are kept by ragcourt (the chat cache), so a document is cut once per model and prompt. The
model only chooses boundaries between sentences: every chunk is a span of the document.
"""

from __future__ import annotations

import json
from typing import cast

from ragcourt.errors import ConfigError
from ragcourt.stages import chunker
from ragcourt.stages.splitting import PARAGRAPH_BREAK, Span, TokenIndex, as_strings, check_size, split_on
from ragcourt.text_units import sentence_spans
from ragcourt.types import ChatRequest, ModelClient


def read_cuts(reply: str, count: int) -> set[int]:
    """The 0-based sentences that start a chunk, from a ``{"cuts": [...]}`` reply (1-based, in range)."""
    try:
        data: object = json.loads(reply[reply.find("{") : reply.rfind("}") + 1])
    except json.JSONDecodeError:
        return set()
    cuts = cast(dict[str, object], data).get("cuts") if isinstance(data, dict) else None
    listed = cast(list[object], cuts) if isinstance(cuts, list) else []
    return {item - 1 for item in listed if isinstance(item, int) and 1 < item <= count}


def windows(index: TokenIndex, sentences: list[Span], window: int) -> list[list[Span]]:
    """The sentences in runs of at most ``window`` tokens (a longer sentence is a run of its own)."""
    runs: list[list[Span]] = []
    for span in sentences:
        if runs and index.count(runs[-1][0][0], span[1]) <= window:
            runs[-1].append(span)
        else:
            runs.append([span])
    return runs


@chunker("llm_boundaries")
def llm_boundaries(
    text: str, client: ModelClient | None = None, prompt: str = "", model: str = "", window: int = 2000
) -> list[str]:
    """Chunks that start where the model says, between sentences."""
    check_size(window)
    if client is None or not prompt or not model:
        raise ConfigError("llm_boundaries needs a chat model; ragcourt gives it one in rank.")
    sentences: list[Span] = []
    for start, end in split_on(text, 0, len(text), PARAGRAPH_BREAK):
        sentences += [span for span in sentence_spans(text, start, end) if text[span[0] : span[1]].strip()]
    chunks: list[Span] = []
    for run in windows(TokenIndex(text), sentences, window):
        numbered = "\n".join(f"[{number}] {text[s:e]}" for number, (s, e) in enumerate(run, start=1))
        reply = client.chat(ChatRequest(model, prompt.replace("{{sentences}}", numbered)))
        starts = sorted({0} | read_cuts(reply, len(run)))
        for first, after in zip(starts, [*starts[1:], len(run)], strict=True):
            chunks.append((run[first][0], run[after - 1][1]))
    return as_strings(text, chunks)
