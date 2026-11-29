"""``chonkie.semantic``: chonkie's SemanticChunker, a thin adapter (change 0007; extras chonkie, local).

ragcourt loads the sentence-transformers model, from the machine or after the user's yes
(``stages/local_models.py``), and hands it to chonkie, so chonkie fetches nothing of its own. Compare the
native ``semantic`` chunker, which embeds through ragcourt's cache with any embedder.
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker
from ragcourt.stages.local_models import load, quiet_hub


@chunker("chonkie.semantic")
def chonkie_semantic(
    text: str,
    model: str = "sentence-transformers/all-MiniLM-L6-v2",
    size: int = 512,
    threshold: float = 0.8,
    *,
    allow_download: bool = False,
) -> list[str]:
    """chonkie's semantic groups of sentences, of at most ``size`` tokens."""
    quiet_hub()  # before the library reads its settings
    try:
        from chonkie import SemanticChunker  # noqa: PLC0415 (optional extras)
        from chonkie.embeddings import SentenceTransformerEmbeddings  # noqa: PLC0415
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415
    except ImportError as error:
        raise ExtraMissing("chonkie.semantic needs them: pip install 'ragcourt[chonkie,local]'.") from error
    encoder = load(SentenceTransformer, model, allow_download=allow_download)
    splitter = SemanticChunker(
        embedding_model=SentenceTransformerEmbeddings(encoder), chunk_size=size, threshold=threshold
    )
    return [chunk.text for chunk in splitter.chunk(text) if chunk.text.strip()]
