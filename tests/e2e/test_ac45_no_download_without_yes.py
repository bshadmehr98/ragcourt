"""Guarantees 45 and 46: no in-process download without a yes; prefixes apply in-process (change 0007)."""

import itertools
import socket
from importlib.util import find_spec
from pathlib import Path

import pytest

from ragcourt.io import ask
from ragcourt.testing import FakeOllamaState
from tests.conftest import Run, results_of
from tests.fake_libraries import install

STAGES = ("--embedders", "st:model=org/new-model", "--chunkers", "recursive:size=200,overlap=20")
REST = ("--retrievers", "dense", "--rerankers", "cross-encoder:model=org/new-reranker")


IN_PROCESS = [
    ("--embedders", "st:model=org/new-model", "embedder st"),
    ("--rerankers", "cross-encoder:model=org/new-model", "reranker cross-encoder"),
    ("--rerankers", "colbert:model=org/new-model", "reranker colbert"),
    ("--retrievers", "sparse:model=org/new-model", "retriever sparse"),
    ("--chunkers", "chonkie.neural:model=org/new-model", "chunker chonkie.neural"),
    ("--chunkers", "chonkie.semantic:model=org/new-model", "chunker chonkie.semantic"),
]
DEFAULTS = {
    "--embedders": "fake-embed",
    "--chunkers": "recursive:size=200,overlap=20",
    "--retrievers": "dense",
}


@pytest.fixture
def no_internet(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Connections to this machine work (the fake Ollama); any other is refused and recorded."""
    tried: list[str] = []
    connect = socket.socket.connect

    def only_here(self: socket.socket, address: object) -> None:
        host = address[0] if isinstance(address, tuple) else str(address)
        if host not in ("127.0.0.1", "localhost", "::1"):
            tried.append(str(address))
            raise ConnectionRefusedError("only this machine is reachable in this test")
        connect(self, address)  # type: ignore[arg-type]

    monkeypatch.setattr(socket.socket, "connect", only_here)
    return tried


@pytest.mark.parametrize(("flag", "spec", "stage"), IN_PROCESS, ids=[row[2] for row in IN_PROCESS])
def test_ac45_every_in_process_stage_is_named_and_a_no_loads_nothing(  # noqa: PLR0913 (fixtures)
    flag: str,
    spec: str,
    stage: str,
    rank_project: tuple[Path, FakeOllamaState],
    corpus: Path,
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    no_internet: list[str],
) -> None:
    if stage.startswith("chunker chonkie") and find_spec("chonkie") is None:
        pytest.skip("the chonkie extra is not installed")
    loads = install(monkeypatch, tmp_path)
    answers(monkeypatch, "y", "n")
    flags = {**DEFAULTS, "--rerankers": "none", flag: spec}
    code, out, err = run("rank", corpus, *itertools.chain.from_iterable(flags.items()))
    assert code == 1 and "Not downloaded: org/new-model; nothing was run" in err
    assert f"org/new-model ({stage}): to download from huggingface.co, size unknown" in out
    assert loads.models == [] and no_internet == []
    if stage == "embedder st":  # a model the table does not know: its own prompts, said so in the plan
        assert "its own query and document prompts, if it has them" in out


def answers(monkeypatch: pytest.MonkeyPatch, *replies: str) -> None:
    given = iter(replies)
    monkeypatch.setattr(ask, "read_answer", lambda question: next(given))


def test_ac45_the_plan_names_each_model_and_a_no_loads_nothing(
    rank_project: tuple[Path, FakeOllamaState],
    corpus: Path,
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    _, state = rank_project
    loads = install(monkeypatch, tmp_path)
    answers(monkeypatch, "y", "n")  # start the run, but do not download
    code, out, err = run("rank", corpus, *STAGES, *REST)
    assert code == 1 and "Not downloaded: org/new-model, org/new-reranker; nothing was run" in err
    assert "org/new-model (embedder st): to download from huggingface.co, size unknown" in out
    assert "org/new-reranker (reranker cross-encoder): to download from huggingface.co" in out
    assert out.index("Plan") < out.index("In-process models")
    assert loads.models == [] and state.requests == []


def test_ac45_a_model_needing_its_own_code_is_refused_before_anything_runs(
    rank_project: tuple[Path, FakeOllamaState],
    corpus: Path,
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    loads = install(monkeypatch, tmp_path)
    code, _, err = run("rank", corpus, "--yes", "--embedders", "st:model=jinaai/jina-embeddings-v3")
    assert code == 1 and "trust_remote_code" in err and loads.models == []
    assert "is refused" in err and "without being shown" in err


def test_ac45_ac46_after_a_yes_each_model_loads_once_with_its_prefixes(
    rank_project: tuple[Path, FakeOllamaState],
    corpus: Path,
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    project, _ = rank_project
    loads = install(monkeypatch, tmp_path)
    loads.put_on_machine("org/new-reranker")
    code, out, err = run("rank", corpus, "--yes", "--embedders", "st:model=intfloat/e5-base-v2", *REST[:2])
    assert code == 0, err
    assert "intfloat/e5-base-v2 (embedder st): to download from huggingface.co" in out
    assert "Prefixes the embedders add" in out and "'query: '" in out and "'passage: '" in out
    assert loads.models == [("SentenceTransformer", "intfloat/e5-base-v2", False)]  # once, with the yes
    assert any(text.startswith("passage: ") for text in loads.encoded)
    assert any(text.startswith("query: ") for text in loads.encoded)
    assert results_of(project)["chosen"]
    code, out, err = run("rank", corpus, "--yes", "--embedders", "fake", *REST)
    assert code == 0, err
    assert "org/new-reranker (reranker cross-encoder): on this machine" in out
    assert ("CrossEncoder", "org/new-reranker", True) in loads.models  # read from its files, no request
    assert [kind for kind, _, _ in loads.models].count("CrossEncoder") == 1
