"""``st``: a sentence-transformers model in-process, a thin adapter (design §7.4; extra ``local``).

The model is read from the machine, or downloaded from huggingface.co only after the user agreed in the
plan (``stages/local_models.py``). Questions and chunks get the model's documented prefixes, as with the
``ollama`` embedder (D-042): from the table below, else the model's own ``query`` and ``document`` prompts;
``query_prefix`` and ``document_prefix`` change or turn them off.
"""

# pyright: basic, reportMissingImports=false
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ragcourt.errors import ExtraMissing
from ragcourt.stages import embedder
from ragcourt.stages.local_models import load, quiet_hub
from ragcourt.types import Embedded

AUTO = "auto"
E5: tuple[str, str] = ("query: ", "passage: ")
BGE_QUERY = "Represent this sentence for searching relevant passages: "
# Documented prefixes (for questions, for passages), by hub id, from each model card.
KNOWN_PREFIXES: dict[str, tuple[str, str]] = {
    "intfloat/e5-base-v2": E5,
    "intfloat/e5-large-v2": E5,
    "intfloat/multilingual-e5-base": E5,
    "intfloat/multilingual-e5-large": E5,
    "intfloat/multilingual-e5-large-instruct": (
        "Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery: ",
        "",
    ),
    "BAAI/bge-small-en-v1.5": (BGE_QUERY, ""),
    "BAAI/bge-base-en-v1.5": (BGE_QUERY, ""),
    "BAAI/bge-large-en-v1.5": (BGE_QUERY, ""),
}


@dataclass(frozen=True)
class SentenceTransformerEmbedder:
    """Implements ``Embedder`` with a sentence-transformers model and its own tokenizer."""

    model: str
    encoder: Any
    max_tokens: int | None
    query_prefix: str = ""
    document_prefix: str = ""
    tokenizer: str = "the model's own (sentence-transformers)"

    def embed(self, texts: list[str], *, as_query: bool = False) -> Embedded:
        """Vectors and the tokenizer's counts (cut at the limit, like the model reads them)."""
        prefix = self.query_prefix if as_query else self.document_prefix
        sent = [prefix + text for text in texts]
        vectors = [list(map(float, vector)) for vector in self.encoder.encode(sent)]
        counts = [len(self.encoder.tokenizer(text)["input_ids"]) for text in sent]
        return Embedded(vectors, counts)


def known_prefixes(model: str, prompts: dict[str, str] | None = None) -> tuple[str, str]:
    """The documented (question, passage) prefixes of a model: the table, else its own prompts, else none."""
    if model in KNOWN_PREFIXES:
        return KNOWN_PREFIXES[model]
    own = prompts or {}
    return own.get("query", ""), own.get("document", own.get("passage", ""))


@embedder("st")
def st(
    model: str = "sentence-transformers/all-MiniLM-L6-v2",
    query_prefix: str = AUTO,
    document_prefix: str = AUTO,
    *,
    allow_download: bool = False,
) -> SentenceTransformerEmbedder:
    """A local sentence-transformers model with its documented prefixes."""
    quiet_hub()  # before the library reads its settings
    try:
        from sentence_transformers import SentenceTransformer  # noqa: PLC0415 (an optional extra)
    except ImportError as error:
        raise ExtraMissing(
            "The st embedder needs sentence-transformers: pip install 'ragcourt[local]'."
        ) from error
    encoder = load(SentenceTransformer, model, allow_download=allow_download)
    default_query, default_document = known_prefixes(model, getattr(encoder, "prompts", None))
    return SentenceTransformerEmbedder(
        model,
        encoder,
        encoder.max_seq_length,
        default_query if query_prefix == AUTO else query_prefix,
        default_document if document_prefix == AUTO else document_prefix,
    )
