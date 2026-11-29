"""The ``paragraph`` chunker: blank-line paragraphs packed up to a size, never cut inside one (change 0007).

A paragraph longer than ``size`` stays whole, so its chunk passes ``size``; ``chunker.too_small`` and the
audit's sizes show it.
"""

from __future__ import annotations

from ragcourt.stages import chunker
from ragcourt.stages.splitting import PARAGRAPH_BREAK, TokenIndex, as_strings, check_size, pack, split_on


@chunker("paragraph")
def paragraph(text: str, size: int = 512) -> list[str]:
    """Whole paragraphs joined while they fit in ``size`` tokens."""
    check_size(size)
    pieces = split_on(text, 0, len(text), PARAGRAPH_BREAK)
    return as_strings(text, pack(TokenIndex(text), pieces, size))
