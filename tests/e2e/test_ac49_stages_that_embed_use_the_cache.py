"""Guarantee 49: stages that embed use the cache, and their chunks are text of the source (change 0007)."""

from pathlib import Path

from ragcourt.testing import FakeOllamaState
from tests.conftest import Run, results_of

FLAGS = (
    "--embedders",
    "fake-embed",
    "--chunkers",
    "semantic:size=200;paragraph:size=200",
    "--retrievers",
    "dense,parent_child:child=sentence,child_size=40",
    "--rerankers",
    "none",
)


def embed_calls(state: FakeOllamaState) -> int:
    return sum(len(body["input"]) for path, body in state.requests if path == "/api/embed")


def test_ac49_a_second_run_embeds_nothing(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    project, state = rank_project
    code, _, err = run("rank", corpus, "--yes", *FLAGS)
    assert code == 0, err
    first = embed_calls(state)
    results = results_of(project)
    evaluated: set[str] = set()
    for step in results["steps"]:
        evaluated |= set(step["evaluated"])
    assert "semantic:size=200,model=fake-embed | fake-embed | dense | none" in evaluated  # the model is named
    assert any("parent_child:child=sentence,child_size=40" in label for label in evaluated)
    code, _, err = run("rank", corpus, "--yes", *FLAGS)
    assert code == 0, err
    assert embed_calls(state) == first  # sentences, children, chunks and questions all from the cache
