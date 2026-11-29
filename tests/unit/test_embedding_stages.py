"""The stages that embed what is not a chunk or a question: semantic, parent_child (change 0007)."""

import pytest

from ragcourt import ConfigError, stages
from ragcourt.stages.chunkers.semantic import cut_after
from ragcourt.stages.retrievers.parent_child import children
from ragcourt.stages.scoring import cosine as similarity
from ragcourt.testing import FakeEmbedder

EMBEDDER = FakeEmbedder()
TEXT = (
    "Cats purr when content. Cats nap in the sun. Cats chase string.\n\n"
    "Invoices are due in thirty days. Invoices carry a reference number. Late invoices cost a fee."
)


def embed(texts: list[str]) -> list[list[float]]:
    return EMBEDDER.embed(texts).vectors


def test_paragraphs_are_packed_and_never_cut() -> None:
    paragraph = stages.find("chunker", "paragraph").function
    assert paragraph(TEXT, size=200) == [TEXT]
    assert paragraph(TEXT, size=5) == [
        TEXT.split("\n\n", maxsplit=1)[0],
        TEXT.split("\n\n")[1],
    ]  # longer, still whole


def test_semantic_cuts_where_the_meaning_shifts() -> None:
    assert similarity([1.0, 0.0], [1.0, 0.0]) == 1.0 and similarity([0.0, 0.0], [1.0, 0.0]) == 0.0
    assert cut_after([0.9, 0.1, 0.8, 0.7], 25) == {1} and cut_after([], 25) == set()
    semantic = stages.find("chunker", "semantic").function
    pieces = semantic(TEXT, embed=embed, size=200, percentile=20)
    assert len(pieces) == 2 and pieces[0].startswith("Cats") and pieces[1].startswith("Invoices")
    no_cuts = semantic(TEXT, embed=embed, size=8, percentile=0)  # below the lowest: only size cuts
    assert no_cuts == stages.find("chunker", "sentence").function(TEXT, size=8)
    assert semantic("One sentence only.", embed=embed) == ["One sentence only."]
    with pytest.raises(ConfigError, match="needs an embedding model"):
        semantic(TEXT)
    with pytest.raises(ConfigError, match="percentile"):
        semantic(TEXT, embed=embed, percentile=120)


def test_parent_child_returns_each_chunk_at_its_best_child() -> None:
    chunks = [TEXT.split("\n\n", maxsplit=1)[0], TEXT.split("\n\n")[1], "Dogs bark at the mail carrier."]
    assert children(chunks[1], "sentence", 8) == [
        "Invoices are due in thirty days.",
        "Invoices carry a reference number.",
        "Late invoices cost a fee.",
    ]

    def embed_query(text: str) -> list[float]:
        return EMBEDDER.embed([text], as_query=True).vectors[0]

    parent_child = stages.find("retriever", "parent_child").function
    search = parent_child(chunks, None, embed_query, embed=embed, child="sentence", child_size=8)
    ranked = search("what does a late invoice cost", 3)
    assert ranked[0][0] == 1 and len({index for index, _ in ranked}) == len(ranked)
    lexical = parent_child(chunks, None, embed_query, base="bm25", child_size=8)("late fee", 3)
    assert lexical[0][0] == 1
    with pytest.raises(ConfigError, match="needs an embedder"):
        parent_child(chunks, None, embed_query)
