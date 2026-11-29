"""``langchain.character``: LangChain's CharacterTextSplitter, a thin adapter (0007; extra ``langchain``)."""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker


@chunker("langchain.character")
def langchain_character(
    text: str, size: int = 2000, overlap: int = 200, separator: str = "\n\n"
) -> list[str]:
    """Pieces split on ``separator`` and merged up to ``size`` characters, as many projects use it."""
    try:
        from langchain_text_splitters import CharacterTextSplitter  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing("langchain.character needs it: pip install 'ragcourt[langchain]'.") from error
    splitter = CharacterTextSplitter(separator=separator, chunk_size=size, chunk_overlap=overlap)
    return splitter.split_text(text)
