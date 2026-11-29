"""Each new adapter names the install line of its extra when the library is missing (change 0007)."""

import sys
from collections.abc import Callable

import pytest

from ragcourt import ConfigError, ExtraMissing, stages

CASES = [
    ("chunker", "langchain.character", ("langchain_text_splitters",), "ragcourt[langchain]"),
    ("chunker", "langchain.token", ("langchain_text_splitters",), "ragcourt[langchain,tokens]"),
    ("chunker", "chonkie.fast", ("chonkie",), "ragcourt[chonkie]"),
    ("chunker", "chonkie.semantic", ("chonkie",), "ragcourt[chonkie,local]"),
    ("chunker", "chonkie.neural", ("chonkie",), "ragcourt[chonkie,local]"),
    ("chunker", "llamaindex.sentence", ("llama_index.core.node_parser",), "ragcourt[llamaindex]"),
    (
        "chunker",
        "llamaindex.markdown",
        ("llama_index.core", "llama_index.core.node_parser"),
        "ragcourt[llamaindex]",
    ),
    ("reranker", "colbert", ("pylate",), "ragcourt[colbert]"),
    ("retriever", "sparse", ("sentence_transformers",), "ragcourt[local]"),
]


def call(kind: str, function: Callable[..., object]) -> object:
    if kind == "chunker":
        return function("Some text.")
    if kind == "reranker":
        return function("q", ["a"])
    return function(["a"], None, lambda text: [])


@pytest.mark.parametrize(("kind", "name", "modules", "extra"), CASES)
def test_a_missing_library_names_its_extra(
    kind: str, name: str, modules: tuple[str, ...], extra: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    for module in modules:
        monkeypatch.setitem(sys.modules, module, None)  # importing it now fails, as when it is not installed
    with pytest.raises(ExtraMissing) as raised:
        call(kind, stages.find(kind, name).function)
    assert f"pip install '{extra}'" in str(raised.value)


def test_hybrid_refuses_an_alpha_out_of_range_and_orders_convex_scores_exactly() -> None:
    from ragcourt.stages.retrievers.hybrid import convex

    with pytest.raises(ConfigError, match="alpha between 0 and 1"):
        stages.find("retriever", "hybrid").function(["a"], [[1.0]], lambda text: [1.0], alpha=1.5)
    fused = convex([(0, 0.9), (1, 0.5), (2, 0.1)], [(2, 3.0), (1, 1.0)], 0.25)
    # dense 1, 0.5, 0 and BM25 0, 0, 1: 0.25 x dense + 0.75 x BM25 = 0.25, 0.125, 0.75
    assert fused == {0: 0.25, 1: 0.125, 2: 0.75}
    assert sorted(fused, key=lambda index: -fused[index]) == [2, 0, 1]
