"""``llamaindex.sentence``: LlamaIndex's SentenceSplitter, a thin adapter (change 0007; extra ``llamaindex``).

LlamaIndex is given ragcourt's reference units in place of its own: tokens (``text_units``) for its sizes,
so no tiktoken file is fetched and sizes match the native chunkers'; and the reference sentence rules for
its sentence step, in place of NLTK's punkt (which reads data files LlamaIndex ships, and which recent NLTK
refuses to open when the installer hard-linked them).
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from ragcourt.errors import ExtraMissing
from ragcourt.stages import chunker
from ragcourt.text_units import sentence_spans, token_spans


def reference_tokens(text: str) -> list[str]:
    """The reference tokens of a text, as LlamaIndex's tokenizer."""
    return [text[start:end] for start, end in token_spans(text)]


def reference_sentences(text: str) -> list[str]:
    """The text cut where each reference sentence starts, so the pieces join back to the text."""
    starts = sorted({0, *(start for start, _ in sentence_spans(text))})
    return [
        text[start:end]
        for start, end in zip(starts, [*starts[1:], len(text)], strict=True)
        if text[start:end]
    ]


@chunker("llamaindex.sentence")
def llamaindex_sentence(text: str, size: int = 1024, overlap: int = 200) -> list[str]:
    """Sentences packed up to ``size`` tokens: LlamaIndex's default splitter."""
    try:
        from llama_index.core.node_parser import SentenceSplitter  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing("llamaindex.sentence needs it: pip install 'ragcourt[llamaindex]'.") from error
    splitter = SentenceSplitter(
        chunk_size=size,
        chunk_overlap=overlap,
        tokenizer=reference_tokens,
        chunking_tokenizer_fn=reference_sentences,
    )
    return [piece for piece in splitter.split_text(text) if piece.strip()]
