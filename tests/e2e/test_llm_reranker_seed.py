"""The `llm` reranker samples with the run's seed, which a spec cannot set (design §7.3, D-064)."""

from pathlib import Path

from ragcourt.testing import FakeOllamaState
from tests.conftest import Run


def test_the_llm_reranker_is_given_the_runs_seed(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    _, state = rank_project
    stages = ("--embedders", "fake", "--retrievers", "bm25", "--rerankers", "llm")
    code, _, err = run(
        "rank", corpus, "--yes", "--seed", "5", *stages, "--chunkers", "recursive:size=200,overlap=20"
    )
    assert code == 0, err
    chats = [body for path, body in state.requests if path == "/api/chat"]
    reranking = [body for body in chats if body["messages"][-1]["content"].startswith("You rank passages")]
    assert reranking and {body["options"]["seed"] for body in reranking} == {5}
    asked = len(state.requests)
    code, _, err = run("rank", corpus, "--yes", "--rerankers", "llm:seed=3")
    assert code == 1 and "has no parameter 'seed'" in err and len(state.requests) == asked
