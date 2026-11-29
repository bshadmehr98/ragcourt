"""``langchain.token``: LangChain's TokenTextSplitter on tiktoken, a thin adapter (change 0007).

Extras ``langchain`` and ``tokens``. Windows of ``size`` tiktoken tokens. tiktoken reads its encoding's
file from its own cache, and fetches it from openaipublic.blob.core.windows.net when it is missing: ragcourt
lets that happen only after the user's yes in the plan (``allow_download``, ``stages/tiktoken_files.py``).
A window that starts or ends inside a character the encoding splits into several tokens (a symbol, an
emoji, most CJK) decodes the partial bytes to U+FFFD, which is not in the document; those replacement
characters are cut off the window's ends, so every piece is text of the document (the cut character is
then in no chunk, which blame shows as ``chunker.dropped``).
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker
from ragcourt.stages.tiktoken_files import check_encoding

REPLACEMENT = "�"  # what a decoder gives for the bytes of a character cut between windows


@chunker("langchain.token")
def langchain_token(
    text: str,
    size: int = 512,
    overlap: int = 64,
    encoding: str = "cl100k_base",
    *,
    allow_download: bool = False,
) -> list[str]:
    """Windows of ``size`` tokens of the tiktoken ``encoding``."""
    try:
        from langchain_text_splitters import TokenTextSplitter  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing(
            "langchain.token needs LangChain and tiktoken: pip install 'ragcourt[langchain,tokens]'."
        ) from error
    check_encoding(encoding, allow_download=allow_download)
    pieces = TokenTextSplitter(encoding_name=encoding, chunk_size=size, chunk_overlap=overlap).split_text(
        text
    )
    if REPLACEMENT not in text:
        pieces = [piece.strip(REPLACEMENT) for piece in pieces]
    return [piece for piece in pieces if piece.strip()]
