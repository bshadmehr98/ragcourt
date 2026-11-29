"""Blame of the wrapper retrievers and the stages of change 0007: each new cause is THE cause (D-073)."""

import pytest

from ragcourt.core.blame import cause, mechanisms_holding
from tests.unit.test_blame import PLANTED, facts

NEW_IN_0007 = ["retriever.rewrite", "retriever.child_split", "retriever.sparse_only", "ranking.diversified"]


@pytest.mark.parametrize("mechanism", NEW_IN_0007)
def test_each_new_mechanism_is_the_cause_of_its_planted_case(mechanism: str) -> None:
    assert cause(facts(**PLANTED[mechanism]))[0] == mechanism


def test_a_wrapper_whose_base_finds_the_chunk_is_not_the_embedder_s_fault() -> None:
    lost = facts(retriever="multi_query", base="dense", base_rank=2, rewrites=("how retries work",))
    mechanism, evidence, _ = cause(lost)
    assert mechanism == "retriever.rewrite"
    assert evidence == (
        "the base with the question ranks it 2; the rewritten search does not (it searched: how retries work)"
    )
    assert cause(facts(retriever="hyde", base="bm25")) == cause(facts(retriever="bm25"))  # as plain bm25
    assert cause(facts(retriever="hyde", base="dense"))[0] == "embedder.meaning"  # the base missed it too


def test_the_evidence_of_each_new_mechanism() -> None:
    assert cause(facts(**PLANTED["retriever.child_split"]))[1] == (
        "no child of the chunk holds the whole quote; the base on whole chunks ranks it 3"
    )
    assert cause(facts(retriever="sparse", other_embedders={"e5": 7}))[1] == (
        "the sparse encoder does not retrieve the chunk; dense search with e5 ranks it 7"
    )
    assert cause(facts(**PLANTED["ranking.diversified"]))[1] == (
        "rank 1 in the base list, 2 after MMR; it preferred chunks 0"
    )
    unsplit = facts(retriever="parent_child", child_holds=False, base_rank=None)
    assert "retriever.child_split" not in [name for name, _ in mechanisms_holding(unsplit)]


def test_a_wrapper_over_bm25_is_blamed_as_bm25_is() -> None:
    nothing = cause(facts(retriever="hyde", base="bm25"))
    assert (
        nothing
        == cause(facts(retriever="bm25"))
        == (
            "embedder.meaning",
            "no stage of this run retrieves the chunk that holds the quote",  # true: no probe found it
            (),
        )
    )
    found = cause(facts(retriever="multi_query", base="bm25", dense_rank=4))
    assert found[0] == cause(facts(retriever="bm25", dense_rank=4))[0] == "retriever.keyword_only"


def test_a_child_search_that_loses_a_chunk_whole_chunks_find_is_child_split() -> None:
    held = facts(retriever="parent_child", base="dense", child_holds=True, base_rank=3)
    mechanism, evidence, _ = cause(held)
    assert mechanism == "retriever.child_split"
    assert evidence == (
        "the base on whole chunks ranks it 3; the search over its children does not retrieve it, though one "
        "child holds the whole quote"
    )


def test_over_limit_is_not_blamed_on_parent_child() -> None:
    names = [
        name for name, _ in mechanisms_holding(facts(retriever="parent_child", limit=10, quote_end_tokens=12))
    ]
    assert "chunker.over_limit" not in names
