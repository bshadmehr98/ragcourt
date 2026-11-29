"""The sparse retriever: term weights' dot products, nothing loaded without a yes (change 0007)."""

from pathlib import Path

import pytest

from ragcourt import ConfigError, stages
from ragcourt.types.results import PipelineSpec, is_lexical
from tests.fake_libraries import install

CHUNKS = ["the worker retries failed jobs", "cron schedules the sweeper", "retries wait ten seconds"]


def test_sparse_ranks_by_shared_weighted_terms(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    loads = install(monkeypatch, tmp_path)
    sparse = stages.find("retriever", "sparse").function
    with pytest.raises(ConfigError, match="not on this machine"):
        sparse(CHUNKS, None, lambda text: [])
    search = sparse(CHUNKS, None, lambda text: [], allow_download=True)
    assert search("retries wait", 3) == [(2, 2.0), (0, 1.0)]  # a chunk sharing no term is not retrieved
    assert sparse([], None, lambda text: [], allow_download=True)("x", 3) == []
    assert [kind for kind, _, _ in loads.models] == ["SparseEncoder"]


def test_sparse_pipelines_show_and_blame_no_embedder() -> None:
    assert is_lexical("sparse:model=x") and is_lexical("bm25") and not is_lexical("dense")
    assert PipelineSpec("c", "e", "sparse", "none").label == "c | - | sparse | none"
