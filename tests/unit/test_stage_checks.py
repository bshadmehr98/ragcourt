"""Retriever and reranker specs checked before the plan, each kind with what ragcourt gives it (D-057, D-064)."""

import pytest

from ragcourt import ConfigError
from ragcourt.core.search import Candidates
from ragcourt.flows.checks import check_stages
from ragcourt.stages import retriever


def candidates(retrievers: tuple[str, ...] = ("bm25",), rerankers: tuple[str, ...] = ("none",)) -> Candidates:
    return Candidates(("fake",), ("recursive",), retrievers, rerankers)


@pytest.mark.usefixtures("registry")
def test_a_retriever_may_take_a_seed_and_a_prompt_of_its_own() -> None:
    @retriever("seeded")
    def seeded(
        chunks: list[str], vectors: object, embed_query: object, seed: int = 0, prompt: str = ""
    ) -> object:
        return lambda query, depth: []

    check_stages(candidates(retrievers=("seeded:seed=3,prompt=x",)))


@pytest.mark.parametrize("spec", ["llm:seed=3", "llm:prompt=x", "llm:client=x"])
def test_a_reranker_spec_cannot_set_what_ragcourt_gives_it(spec: str) -> None:
    with pytest.raises(ConfigError, match="has no parameter"):
        check_stages(candidates(rerankers=(spec,)))


@pytest.mark.parametrize("spec", ["mmr:base=sparse", "hyde:base=multi_query", "parent_child:base=mmr"])
def test_a_wrapper_s_base_is_dense_bm25_or_hybrid_before_the_plan(spec: str) -> None:
    with pytest.raises(ConfigError, match="cannot be a base; a wrapper's base is dense, bm25 or hybrid"):
        check_stages(candidates(retrievers=(spec,)))
    check_stages(candidates(retrievers=("mmr:base=hybrid", "parent_child:base=bm25")))
