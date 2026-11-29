"""Blame: each mechanism's planted case and near miss, the order, fixes, levels and ceilings (§9)."""

from dataclasses import replace

import pytest

from ragcourt.core.blame import MEANINGS, MECHANISM_NAMES, cause, mechanisms_holding
from ragcourt.core.blame.facts import Facts
from ragcourt.core.ceilings import ceilings
from ragcourt.core.fixes import FIXES, fix_for
from ragcourt.types import Chunk
from ragcourt.types.questions import Question, Span
from ragcourt.types.results import Blame, Costs, Evaluation, PipelineSpec, QuestionResult

TEXT = "x" * 100 + " The quote sits here and answers it. " + "y" * 100
START, END = 101, 136
QUESTION = Question("q1", "Where?", "keyword", "d.md", START, END, TEXT[START:END], "held-out")


def chunks(*spans: tuple[int, int]) -> list[Chunk]:
    return [Chunk("d.md", number, start, end, TEXT[start:end]) for number, (start, end) in enumerate(spans)]


HOLDING = chunks((0, 100), (90, 150), (150, 237))  # chunk 1 holds the quote


def facts(**changes: object) -> Facts:
    base = Facts(
        QUESTION,
        HOLDING,
        retrieved=(0, 2),
        final=(0, 2),
        k=1,
        retriever="dense",
        reranker="none",
        chunk_tokens=[25, 15, 22],
        quote_tokens=8,
    )
    return replace(base, **changes)  # type: ignore[arg-type]


PLANTED = {
    "chunker.too_small": {"chunks": chunks((0, 110), (110, 237)), "chunk_tokens": [5, 5]},
    "chunker.split": {"chunks": chunks((0, 120), (120, 237))},
    "chunker.dropped": {"chunks": chunks((0, 105), (130, 237))},
    "chunker.over_limit": {"limit": 10, "quote_end_tokens": 12},
    "chunker.diluted": {"quote_alone_reaches": True},
    "embedder.exact_words": {"bm25_rank": 3},
    "embedder.distracted": {"twin_chunks": frozenset({0})},
    "embedder.meaning": {"other_embedders": {"other": None}},
    "retriever.rewrite": {"retriever": "hyde", "base_rank": 4, "rewrites": ("a passage",)},
    "retriever.child_split": {"retriever": "parent_child", "child_holds": False, "base_rank": 3},
    "retriever.keyword_only": {"retriever": "bm25", "dense_rank": 2},
    "retriever.sparse_only": {"retriever": "sparse", "dense_rank": 2},
    "retriever.fusion": {"retriever": "hybrid", "bm25_rank": 4},
    "retriever.crowded": {"retriever": "bm25", "duplicates": frozenset({0, 2})},
    "retrieval.not_found": {"external": True},
    "ranking.reranker_demoted": {"retrieved": (1, 0), "final": (0, 1), "reranker": "llm"},
    "ranking.distracted": {"retrieved": (0, 1), "final": (0, 1), "twin_chunks": frozenset({0})},
    "ranking.duplicates": {
        "retrieved": (0, 2, 1),
        "final": (0, 2, 1),
        "k": 2,
        "duplicates": frozenset({0, 2}),
    },
    "ranking.diversified": {"retriever": "mmr", "retrieved": (0, 1), "final": (0, 1), "base_rank": 1},
    "ranking.not_rescued": {"retrieved": (0, 1), "final": (0, 1)},
}
NEAR_MISSES = {
    "chunker.too_small": {"chunks": chunks((0, 120), (120, 237)), "chunk_tokens": [50, 50]},
    "chunker.split": {},
    "chunker.dropped": {"chunks": chunks((0, 120), (120, 237))},
    "chunker.over_limit": {"limit": 20, "quote_end_tokens": 12},
    "chunker.diluted": {"quote_alone_reaches": False},
    "embedder.exact_words": {"bm25_rank": None},
    "embedder.distracted": {"twin_chunks": frozenset({5})},
    "embedder.meaning": {"quote_alone_reaches": True},
    "retriever.rewrite": {"retriever": "hyde"},
    "retriever.child_split": {"retriever": "parent_child", "child_holds": False, "base_rank": None},
    "retriever.keyword_only": {"retriever": "bm25"},
    "retriever.sparse_only": {"retriever": "sparse"},
    "retriever.fusion": {"retriever": "hybrid"},
    "retriever.crowded": {"retriever": "bm25", "duplicates": frozenset({0})},
    "retrieval.not_found": {"external": True, "retrieved": (0, 1), "final": (0, 1)},
    "ranking.reranker_demoted": {"retrieved": (0, 1), "final": (0, 1), "reranker": "llm"},
    "ranking.distracted": {"retrieved": (0, 1), "final": (0, 1)},
    "ranking.duplicates": {"retrieved": (0, 1), "final": (0, 1), "k": 1},
    "ranking.diversified": {"retriever": "mmr", "retrieved": (0, 1), "final": (0, 1), "base_rank": 2},
    "ranking.not_rescued": {"retrieved": (1, 0), "final": (1, 0)},
}


def test_every_mechanism_has_a_planted_case_and_a_meaning() -> None:
    assert sorted(PLANTED) == sorted(MECHANISM_NAMES) == sorted(MEANINGS) == sorted(FIXES)


@pytest.mark.parametrize("mechanism", MECHANISM_NAMES)
def test_the_planted_case_gives_the_mechanism(mechanism: str) -> None:
    found = [name for name, _ in mechanisms_holding(facts(**PLANTED[mechanism]))]
    assert mechanism in found


@pytest.mark.parametrize("mechanism", MECHANISM_NAMES)
def test_the_near_miss_does_not(mechanism: str) -> None:
    found = [name for name, _ in mechanisms_holding(facts(**NEAR_MISSES[mechanism]))]
    assert mechanism not in found


def test_one_cause_the_first_in_order_and_the_rest_also_seen() -> None:
    mechanism, evidence, also = cause(facts(limit=10, quote_end_tokens=12, quote_alone_reaches=True))
    assert mechanism == "chunker.over_limit" and "token 12" in evidence and "chunker.diluted" in also


def test_a_miss_always_gets_a_cause() -> None:
    assert cause(facts(retrieved=(0, 1), final=(0, 1), k=1))[0] == "ranking.not_rescued"
    assert cause(facts(quote_alone_reaches=True, retriever="bm25"))[0] == "embedder.meaning"


def evaluation(spec: PipelineSpec, hit: float) -> Evaluation:
    return Evaluation(spec, {"q1": QuestionResult("q1", (), (), {"hit_at_k": hit})}, Costs())


def test_confirmed_needs_a_measured_alternative_differing_only_in_that_stage() -> None:
    chosen = PipelineSpec("c1", "e1", "dense", "none")
    other_chunker = evaluation(PipelineSpec("c2", "e1", "dense", "none"), 1.0)
    level, fix = fix_for("chunker.split", "q1", chosen, [other_chunker])
    assert level == "confirmed" and "with chunker c2 it reaches the top k" in fix
    two_changes = evaluation(PipelineSpec("c2", "e2", "dense", "none"), 1.0)
    level, fix = fix_for("chunker.split", "q1", chosen, [two_changes])
    assert level == "indicated" and "with chunker c2 and embedder e2 it reaches the top k" in fix
    assert "another stage differs too" in fix  # evidence, not a confirmation
    bm25 = PipelineSpec("c1", None, "bm25", "none")  # BM25 has no embedder: dense against it is one change
    level, fix = fix_for("retriever.keyword_only", "q1", bm25, [evaluation(chosen, 1.0)])
    assert level == "confirmed" and "with retriever dense it reaches the top k" in fix
    level, fix = fix_for("chunker.split", "q1", chosen, [])
    assert level == "indicated" and "--chunkers" in fix and "not measured" in fix
    level, fix = fix_for(
        "chunker.over_limit", "q1", chosen, [evaluation(PipelineSpec("c1", "e2", "dense", "none"), 1.0)]
    )
    assert level == "confirmed" and "embedder e2" in fix
    level, fix = fix_for("embedder.meaning", "q1", chosen, [evaluation(chosen, 0.0)])
    assert fix == "no tested embedder connects this question to its answer"
    level, fix = fix_for(
        "chunker.split", "q1", chosen, [evaluation(PipelineSpec("c2", "e1", "dense", "none"), 0.0)]
    )
    assert level == "indicated" and "it misses the top k there too: chunker c2" in fix


def blame(question: str, stage: str) -> Blame:
    return Blame(question, "t", "keyword", "d", "q", "", stage, f"{stage}.x", "", (), "indicated", "")


def test_ceilings_are_non_increasing_and_gaps_are_the_counts() -> None:
    members = [Question(f"q{n}", "Q", "keyword", "d", 0, 1, "q", "held-out") for n in range(10)]
    found = ceilings(
        members,
        [blame("q0", "chunker"), blame("q1", "embedder"), blame("q2", "retriever"), blame("q3", "ranking")],
    )
    overall = found["overall"]
    assert (overall.chunker, overall.retrieval, overall.hit_at_k) == (0.9, 0.7, 0.6)
    assert found["keyword"].questions == 10 and ceilings([], [])["overall"].questions == 0


def test_twin_spans_are_kept_for_distractors() -> None:
    twin = Question(
        "q2", "Q", "distractor", "d.md", START, END, QUESTION.quote, "held-out", twin=Span("d.md", 0, 50)
    )
    assert twin.twin is not None and twin.twin.end == 50


def test_an_alternative_with_one_more_stage_changed_is_evidence_but_never_confirms() -> None:
    chosen = PipelineSpec("c1", "e1", "bm25", "llm")
    dense_plain = PipelineSpec("c1", "e1", "dense", "none")
    level, fix = fix_for("retriever.keyword_only", "q1", chosen, [evaluation(dense_plain, 0.0)])
    assert level == "indicated" and "misses the top k there too: retriever dense and reranker none" in fix
    far = evaluation(PipelineSpec("c2", "e2", "dense", "none"), 1.0)  # three stages changed: not evidence
    assert "not measured" in fix_for("retriever.keyword_only", "q1", chosen, [far])[1]
    plain = evaluation(PipelineSpec("c2", "e1", "bm25", "none"), 1.0)
    level, fix = fix_for("ranking.not_rescued", "q1", chosen, [plain])  # 'with reranker none' would mislead
    assert level == "indicated" and "reranker none" not in fix


def test_ceilings_count_a_retrieval_miss_of_your_own_pipeline() -> None:
    members = [Question(f"q{n}", "Q", "keyword", "d", 0, 1, "q", "held-out") for n in range(10)]
    found = ceilings(members, [blame("q0", "chunker"), blame("q1", "retrieval"), blame("q3", "ranking")])
    overall = found["overall"]
    assert (overall.chunker, overall.retrieval, overall.hit_at_k) == (0.9, 0.8, 0.7)


CUT = chunks((0, 120), (120, 237))  # the quote is cut across the two


def test_your_own_pipeline_is_never_blamed_for_an_embedder_or_a_retriever() -> None:
    lost = facts(external=True, bm25_rank=3, twin_chunks=frozenset({0}), duplicates=frozenset({0, 2}))
    holding = mechanisms_holding(lost)
    assert [name for name, _ in holding] == ["retrieval.not_found"]
    assert "not among the 2 returned; keyword search over your chunks ranks it 3" in holding[0][1]
    assert cause(facts(external=True))[1] == "a chunk holds the quote, and it is not among the 2 returned"


def test_a_cut_quote_is_the_chunker_s_only_when_your_chunks_are_listed() -> None:
    assert cause(facts(external=True, chunks=CUT))[0] == "chunker.split"
    names = [name for name, _ in mechanisms_holding(facts(external=True, chunks=CUT))]
    assert "retrieval.not_found" not in names  # no chunk holds the quote: not a retrieval miss
    mechanism, evidence, _ = cause(facts(external=True, chunks=CUT, chunks_known=False))
    assert mechanism == "retrieval.not_found"
    assert evidence.startswith("none of the 2 chunks returned holds the quote; register pipeline_chunks")


def test_your_pipeline_s_low_rank_and_last_resort_are_said_in_its_words() -> None:
    mechanism, evidence, _ = cause(facts(external=True, retrieved=(0, 1), final=(0, 1)))
    assert (mechanism, evidence) == ("ranking.not_rescued", "your pipeline returns it at rank 2, below k = 1")
    covered = [Chunk("d.md", 0, 0, 237, "")]  # one chunk covers it all, so no cut and nothing dropped
    assert cause(facts(external=True, chunks=covered, retrieved=(), final=()))[0] == "retrieval.not_found"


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
