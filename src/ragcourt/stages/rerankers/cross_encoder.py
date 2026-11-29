"""``cross-encoder``: a sentence-transformers cross-encoder in-process (design §7.4; extra ``local``).

The model is loaded once per run, not once per question, and read from the machine, or downloaded from
huggingface.co only after the user agreed in the plan (``stages/local_models.py``).
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import reranker
from ragcourt.stages.local_models import load, quiet_hub


@reranker("cross-encoder")
def cross_encoder(
    query: str,
    candidates: list[str],
    model: str = "cross-encoder/ms-marco-MiniLM-L6-v2",
    *,
    allow_download: bool = False,
) -> list[float]:
    """One relevance score per candidate."""
    quiet_hub()  # before the library reads its settings
    try:
        from sentence_transformers import CrossEncoder  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing(
            "The cross-encoder needs sentence-transformers: pip install 'ragcourt[local]'."
        ) from error
    encoder = load(CrossEncoder, model, allow_download=allow_download)
    pairs = [(query, text) for text in candidates]
    return [float(score) for score in encoder.predict(pairs)]
