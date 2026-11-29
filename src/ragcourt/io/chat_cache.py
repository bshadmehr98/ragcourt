"""Chat replies a stage uses, kept in plain files (change 0007, design §10.2).

``multi_query``, ``hyde``, ``llm_boundaries`` and the ``llm`` reranker call a chat model at temperature 0
with a fixed seed, so the same prompt gets the same reply: it is asked once and kept. One folder per model
identity under ``.ragcourt/cache/chat/`` holds ``replies.jsonl``, one ``{"key", "reply"}`` line per call,
keyed by the SHA-256 of the request; it is only appended to, and a torn last line is trimmed on loading.
A rewritten question depends on the question, the model and the prompt, never on the chunker, so one call
serves every pipeline and every later run.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from ragcourt.types import ChatRequest, Embedded, ModelClient, ModelInfo

REPLIES = "replies.jsonl"


def request_key(request: ChatRequest) -> str:
    """What makes two calls the same: the prompt, the reply format and the sampling."""
    parts = [request.prompt, request.json_reply, request.temperature, request.seed]
    return hashlib.sha256(json.dumps(parts).encode("utf-8")).hexdigest()


def load_replies(path: Path) -> dict[str, str]:
    """The kept replies; a last line without its newline is torn, and cut off the file."""
    if not path.is_file():
        return {}
    text = path.read_text(encoding="utf-8")
    lines = text.split("\n")[:-1]
    kept = "".join(line + "\n" for line in lines)
    if len(kept) != len(text):
        path.write_text(kept, encoding="utf-8")
    replies: dict[str, str] = {}
    for line in lines:
        row = json.loads(line)
        replies[str(row["key"])] = str(row["reply"])
    return replies


@dataclass
class CachedChat:
    """Implements ``ModelClient``: chat from the kept replies, every other call passed on; counts calls."""

    inner: ModelClient
    root: Path
    stores: dict[str, dict[str, str]] = field(default_factory=dict[str, dict[str, str]])
    folders: dict[str, Path] = field(default_factory=dict[str, Path])
    calls: int = 0

    def _folder(self, model: str) -> Path:
        """The model's folder, named by the model, the server's name for it (an endpoint's URL and model,
        so two servers never share replies, as in the embedding cache) and the digest it reports."""
        if model not in self.folders:
            info = self.inner.show(model)
            identity = hashlib.sha256(f"{model}|{info.name}|{info.digest or ''}".encode()).hexdigest()[:16]
            slug = "".join(char if char.isalnum() else "-" for char in model)[:40]
            self.folders[model] = self.root / f"{slug}-{identity}"
        return self.folders[model]

    def chat(self, request: ChatRequest) -> str:
        """The kept reply, or the model's, kept before it is returned."""
        if request.model not in self.stores:
            self.stores[request.model] = load_replies(self._folder(request.model) / REPLIES)
        store, key = self.stores[request.model], request_key(request)
        if key not in store:
            reply = self.inner.chat(request)
            self.calls += 1
            folder = self._folder(request.model)
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / REPLIES).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"key": key, "reply": reply}) + "\n")
            store[key] = reply
        return store[key]

    def embed(self, model: str, texts: list[str]) -> Embedded:
        """Passed on: embeddings have their own cache."""
        return self.inner.embed(model, texts)

    def show(self, model: str) -> ModelInfo:
        """Passed on."""
        return self.inner.show(model)

    def rerank(self, model: str, query: str, documents: list[str]) -> list[float]:
        """Passed on."""
        return self.inner.rerank(model, query, documents)
