"""``colbert``: late interaction, scored by MaxSim over token vectors (change 0007; extra ``colbert``).

PyLate's ColBERT model encodes the question and each candidate into one vector per token; a candidate's
score is the sum, over the question's tokens, of the best dot product with any of its tokens (MaxSim). The
adapter only encodes through PyLate and adds up the products. The model is read from the machine, or
downloaded from huggingface.co only after the user agreed in the plan (``stages/local_models.py``), and
loaded once per run. ColBERT as a retriever (a multi-vector index) is not built: it fits neither the
``Embedder`` kind nor the cache.
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from typing import Any

from ragcourt.errors import ExtraMissing
from ragcourt.stages import reranker
from ragcourt.stages.local_models import load


def _dot(first: Any, second: Any) -> float:
    return float(sum(a * b for a, b in zip(first, second, strict=False)))


def maxsim(query_tokens: Any, document_tokens: Any) -> float:
    """The sum over the question's token vectors of the best dot product with a document token vector."""
    total = 0.0
    for query in query_tokens:
        total += max((_dot(query, token) for token in document_tokens), default=0.0)
    return total


@reranker("colbert")
def colbert(
    query: str,
    candidates: list[str],
    model: str = "answerdotai/answerai-colbert-small-v1",
    *,
    allow_download: bool = False,
) -> list[float]:
    """One MaxSim score per candidate."""
    try:
        from pylate import models  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing("The colbert reranker needs PyLate: pip install 'ragcourt[colbert]'.") from error
    encoder = load(models.ColBERT, model, allow_download=allow_download)
    question = encoder.encode([query], is_query=True)[0]
    documents = encoder.encode(candidates, is_query=False)
    return [maxsim(question, document) for document in documents]
