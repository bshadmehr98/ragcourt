"""The model-free retrievers of change 0007: convex fusion and MMR, against hand-worked numbers."""

import pytest

from ragcourt import ConfigError, stages
from ragcourt.core.fixes import fix_for
from ragcourt.stages.retrievers.hybrid import convex
from ragcourt.stages.retrievers.mmr import diversify
from ragcourt.stages.scoring import normalised
from ragcourt.testing import FakeEmbedder
from ragcourt.types.results import Costs, Evaluation, PipelineSpec, QuestionResult

EMBEDDER = FakeEmbedder()
CHUNKS = ["the worker retries failed jobs", "the worker retries failed jobs again", "cron runs the sweeper"]
VECTORS = EMBEDDER.embed(CHUNKS).vectors


def embed_query(text: str) -> list[float]:
    return EMBEDDER.embed([text], as_query=True).vectors[0]


def test_convex_fusion_by_hand() -> None:
    dense = [(0, 0.9), (1, 0.5), (2, 0.1)]  # normalised: 1, 0.5, 0
    keyword = [(2, 3.0), (1, 1.0)]  # normalised: 1, 0
    assert normalised([(4, 2.0), (5, 2.0)]) == {4: 1.0, 5: 1.0} and normalised([]) == {}
    assert convex(dense, keyword, 0.5) == {0: 0.5, 1: 0.25, 2: 0.5}
    assert convex(dense, keyword, 1.0) == {0: 1.0, 1: 0.5, 2: 0.0}
    search = stages.find("retriever", "hybrid").function(CHUNKS, VECTORS, embed_query, fusion="convex")
    ranked = search("worker retries", 3)
    assert ranked[0][0] in (0, 1) and ranked == search("worker retries", 3)
    with pytest.raises(ConfigError, match="rrf or convex"):
        stages.find("retriever", "hybrid").function(CHUNKS, VECTORS, embed_query, fusion="max")


def test_mmr_with_lambda_one_is_its_base_and_lower_pushes_a_near_duplicate_down() -> None:
    dense = stages.find("retriever", "dense").function(CHUNKS, VECTORS, embed_query)
    mmr = stages.find("retriever", "mmr").function
    base = [index for index, _ in dense("worker retries failed jobs", 3)]
    kept = mmr(CHUNKS, VECTORS, embed_query, lambda_mult=1.0)("worker retries failed jobs", 3)
    assert [index for index, _ in kept] == base
    assert diversify([(0, 1.0), (1, 0.9), (2, 0.1)], VECTORS, 0.3) == [0, 2, 1]  # 1 nearly repeats 0
    assert diversify([], VECTORS, 0.5) == []


def test_a_wrapper_needs_vectors_and_a_base_that_is_not_a_wrapper() -> None:
    mmr = stages.find("retriever", "mmr").function
    with pytest.raises(ConfigError, match="needs an embedder"):
        mmr(CHUNKS, None, embed_query)
    with pytest.raises(ConfigError, match="cannot be a base"):
        mmr(CHUNKS, VECTORS, embed_query, base="mmr")
    with pytest.raises(ConfigError, match="between 0 and 1"):
        mmr(CHUNKS, VECTORS, embed_query, lambda_mult=2)


def test_a_diversified_miss_is_confirmed_by_the_base_retriever() -> None:
    chosen = PipelineSpec("c", "e", "mmr:base=dense,lambda_mult=0.7", "none")
    dense = Evaluation(
        PipelineSpec("c", "e", "dense", "none"),
        {"q1": QuestionResult("q1", (), (), {"hit_at_k": 1.0})},
        Costs(),
    )
    level, fix = fix_for("ranking.diversified", "q1", chosen, [dense])
    assert level == "confirmed" and "retriever dense" in fix and "lambda_mult" in fix
