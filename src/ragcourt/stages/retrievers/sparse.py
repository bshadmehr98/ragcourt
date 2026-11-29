"""The ``sparse`` retriever: learned sparse retrieval, SPLADE-style, in-process (0007; extra ``local``).

sentence-transformers' ``SparseEncoder`` (version 5 or newer) gives every chunk and the question a weight per
vocabulary term; a chunk's score is the dot product with the question's, and a chunk sharing no weighted
term is not retrieved (as with BM25). The default encoder is Apache-2.0; a non-commercial one (SPLADE v3)
can be named with ``model=``, and its licence is then yours to honour. The model is read from the machine,
or downloaded from huggingface.co only after the user agreed in the plan (``stages/local_models.py``).
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from collections.abc import Callable

from ragcourt.errors import ExtraMissing
from ragcourt.stages import retriever
from ragcourt.stages.local_models import load, quiet_hub
from ragcourt.types import Search, Vector


@retriever("sparse")
def sparse(
    chunks: list[str],
    vectors: list[Vector] | None,  # noqa: ARG001 (the retriever signature)
    embed_query: Callable[[str], Vector],  # noqa: ARG001
    model: str = "prithivida/Splade_PP_en_v1",
    *,
    allow_download: bool = False,
) -> Search:
    """Rank chunks by the dot product of their sparse term weights with the question's."""
    quiet_hub()  # before the library reads its settings
    try:
        from sentence_transformers import SparseEncoder  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing(
            "The sparse retriever needs sentence-transformers 5 or newer: pip install 'ragcourt[local]'."
        ) from error
    encoder = load(SparseEncoder, model, allow_download=allow_download)
    documents = encoder.encode_document(chunks) if chunks else []

    def search(query: str, depth: int) -> list[tuple[int, float]]:
        if not chunks:
            return []
        row = encoder.similarity(encoder.encode_query([query]), documents)[0]
        scores = [float(value) for value in row]
        matched = [index for index in range(len(scores)) if scores[index] > 0]
        order = sorted(matched, key=lambda index: (-scores[index], index))
        return [(index, scores[index]) for index in order[:depth]]

    return search
