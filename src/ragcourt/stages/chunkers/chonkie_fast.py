"""``chonkie.fast``: chonkie's byte-based FastChunker, a thin adapter (change 0007; extra ``chonkie``).

``size`` is in bytes, as chonkie counts it; pieces are cut at its delimiters (new lines, full stops,
question marks).
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker


@chunker("chonkie.fast")
def chonkie_fast(text: str, size: int = 2048) -> list[str]:
    """Pieces of at most ``size`` bytes, cut at a delimiter."""
    try:
        from chonkie import FastChunker  # noqa: PLC0415 (an optional extra, imported only when used)
    except ImportError as error:
        raise ExtraMissing("chonkie.fast needs chonkie: pip install 'ragcourt[chonkie]'.") from error
    return [chunk.text for chunk in FastChunker(chunk_size=size).chunk(text) if chunk.text.strip()]
