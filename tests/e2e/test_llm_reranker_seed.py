"""The `llm` reranker samples with the run's seed, which a spec cannot set (design §7.3, D-064)."""

from pathlib import Path

import pytest

from ragcourt.testing import FakeOllamaState
from tests.conftest import Run

STAGES = ("--embedders", "fake", "--retrievers", "bm25", "--chunkers", "recursive:size=200,overlap=20")


def test_the_llm_reranker_is_given_the_runs_seed(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    _, state = rank_project
    code, _, err = run("rank", corpus, "--yes", "--seed", "5", *STAGES, "--rerankers", "llm")
    assert code == 0, err
    chats = [body for path, body in state.requests if path == "/api/chat"]
    reranking = [body for body in chats if body["messages"][-1]["content"].startswith("You rank passages")]
    assert reranking
    assert {body["options"]["seed"] for body in reranking} == {5}


@pytest.mark.parametrize("parameter", ["seed", "prompt"])
def test_a_reranker_spec_setting_what_ragcourt_gives_is_refused_before_any_model_call(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run, parameter: str
) -> None:
    _, state = rank_project
    code, _, err = run("rank", corpus, "--yes", *STAGES, "--rerankers", f"llm:{parameter}=3")
    assert code == 1
    assert f"has no parameter '{parameter}'" in err
    assert state.requests == []
