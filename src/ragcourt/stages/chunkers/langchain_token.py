"""``langchain.token``: LangChain's TokenTextSplitter on tiktoken, a thin adapter (change 0007).

Extras ``langchain`` and ``tokens``. Windows of ``size`` tiktoken tokens; tiktoken reads its encoding's file
from its own cache and fetches it the first time it is used (that library's behaviour, as with the
``endpoint`` embedder's counting). A window that ends inside a character the encoding splits decodes to
text that is not in the document, and ragcourt stops with ``ChunkNotInSource`` naming it.
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker

REPLACEMENT = "\ufffd"  # what a decoder gives for the bytes of a character cut between windows


@chunker("langchain.token")
def langchain_token(
    text: str, size: int = 512, overlap: int = 64, encoding: str = "cl100k_base"
) -> list[str]:
    """Windows of ``size`` tokens of the tiktoken ``encoding``."""
    try:
        from langchain_text_splitters import TokenTextSplitter  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing(
            "langchain.token needs LangChain and tiktoken: pip install 'ragcourt[langchain,tokens]'."
        ) from error
    splitter = TokenTextSplitter(encoding_name=encoding, chunk_size=size, chunk_overlap=overlap)
    pieces = splitter.split_text(text)
    if REPLACEMENT not in text:
        pieces = [piece.strip(REPLACEMENT) for piece in pieces]
    return [piece for piece in pieces if piece.strip()]
