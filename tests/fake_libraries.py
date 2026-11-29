"""Stand-ins for the libraries of the ``local`` extra, so their adapters are tested without torch (D-053).

``install`` puts a fake ``sentence_transformers`` module in ``sys.modules`` and points the Hugging Face
cache at an empty folder. Every model load is recorded with its arguments, so a test can see that nothing
was loaded, or that a model on the machine was read with ``local_files_only=True``.
"""

from __future__ import annotations

import sys
import types
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest

from ragcourt.stages import local_models
from ragcourt.testing import FakeEmbedder

EMBEDDER = FakeEmbedder()


@dataclass
class Loads:
    """What the fake libraries were asked to load and encode."""

    models: list[tuple[str, str, bool]] = field(default_factory=list)  # (class, model, local_files_only)
    encoded: list[str] = field(default_factory=list)
    cache: Path = Path()

    def put_on_machine(self, model: str) -> None:
        """Make ``model`` look downloaded before."""
        (self.cache / f"models--{model.replace('/', '--')}" / "snapshots" / "abc").mkdir(parents=True)


def _loaded(loads: Loads, kind: str, model: str, options: dict[str, Any]) -> None:
    if options.get("trust_remote_code"):
        raise AssertionError("trust_remote_code must never be passed as True")
    if "needs-code" in model:
        raise ValueError(f"{model} requires you to execute code: set the option trust_remote_code=True")
    loads.models.append((kind, model, bool(options.get("local_files_only"))))


def _sentence_transformer(loads: Loads) -> type:
    class SentenceTransformer:
        max_seq_length = 128

        def __init__(self, model: str, **options: Any) -> None:
            _loaded(loads, "SentenceTransformer", model, options)
            self.prompts = {"query": "own-query: ", "document": "own-doc: "} if "prompted" in model else {}

        def encode(self, texts: list[str]) -> list[list[float]]:
            loads.encoded += texts
            return EMBEDDER.embed(list(texts)).vectors

        def tokenizer(self, text: str) -> dict[str, list[int]]:
            return {"input_ids": [0] * len(text.split())}

    return SentenceTransformer


def _cross_encoder(loads: Loads) -> type:
    class CrossEncoder:
        def __init__(self, model: str, **options: Any) -> None:
            _loaded(loads, "CrossEncoder", model, options)

        def predict(self, pairs: list[tuple[str, str]]) -> list[float]:
            asked = set(pairs[0][0].lower().split()) if pairs else set()
            return [float(len(asked & set(text.lower().split()))) for _, text in pairs]

    return CrossEncoder


def _sparse_encoder(loads: Loads) -> type:
    class SparseEncoder:
        def __init__(self, model: str, **options: Any) -> None:
            _loaded(loads, "SparseEncoder", model, options)

        def _weights(self, texts: list[str]) -> list[dict[str, float]]:
            return [dict.fromkeys(text.lower().split(), 1.0) for text in texts]

        def encode_document(self, texts: list[str]) -> list[dict[str, float]]:
            loads.encoded += texts
            return self._weights(texts)

        def encode_query(self, texts: list[str]) -> list[dict[str, float]]:
            return self._weights(texts)

        def similarity(
            self, queries: list[dict[str, float]], documents: list[dict[str, float]]
        ) -> list[list[float]]:
            def dot(query: dict[str, float], doc: dict[str, float]) -> float:
                return sum(weight * doc.get(term, 0.0) for term, weight in query.items())

            rows: list[list[float]] = []
            for query in queries:
                rows.append([dot(query, doc) for doc in documents])
            return rows

    return SparseEncoder


def _colbert(loads: Loads) -> types.ModuleType:
    class ColBERT:
        def __init__(self, model: str, **options: Any) -> None:
            _loaded(loads, "ColBERT", model, options)

        def encode(self, texts: list[str], *, is_query: bool) -> list[list[list[float]]]:
            del is_query
            return [EMBEDDER.embed(text.split() or [""]).vectors for text in texts]

    models = types.ModuleType("pylate.models")
    models.ColBERT = ColBERT  # type: ignore[attr-defined]
    return models


def _transformers(loads: Loads) -> types.ModuleType:
    """A stand-in for transformers' two loaders, so chonkie.neural's consent path runs without torch."""

    class Loader:
        def __init__(self, kind: str) -> None:
            self.kind = kind

        def from_pretrained(self, model: str, **options: Any) -> object:
            _loaded(loads, self.kind, model, options)
            return object()

    module = types.ModuleType("transformers")
    module.AutoModelForTokenClassification = Loader("AutoModelForTokenClassification")  # type: ignore[attr-defined]
    module.AutoTokenizer = Loader("AutoTokenizer")  # type: ignore[attr-defined]
    return module


def install(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Loads:
    """The fake ``sentence_transformers`` in ``sys.modules`` and an empty hub cache; returns the record."""
    loads = Loads(cache=tmp_path / "hf-cache")
    loads.cache.mkdir()
    monkeypatch.setenv("HF_HUB_CACHE", str(loads.cache))
    module = types.ModuleType("sentence_transformers")
    module.SentenceTransformer = _sentence_transformer(loads)  # type: ignore[attr-defined]
    module.CrossEncoder = _cross_encoder(loads)  # type: ignore[attr-defined]
    module.SparseEncoder = _sparse_encoder(loads)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "sentence_transformers", module)
    pylate = types.ModuleType("pylate")
    pylate.models = _colbert(loads)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "pylate", pylate)
    monkeypatch.setitem(sys.modules, "pylate.models", pylate.models)  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "transformers", _transformers(loads))
    local_models._load_once.cache_clear()
    return loads
