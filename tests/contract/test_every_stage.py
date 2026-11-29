"""Every catalogued stage keeps its kind's contract offline (change 0007, AC 43; design §7.1).

Parametrised from ``stages/catalog.toml``, so a new stage is tested as soon as it is listed. A stage that
calls a model gets the scripted model, the fake embedder or the fake ``sentence_transformers`` of
``tests/fake_libraries.py``; a library adapter runs on the real library, which the gate installs (D-053).
"""

from collections.abc import Callable
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
from pathlib import Path
from typing import Any

import pytest

from ragcourt import Document, load_documents, stages
from ragcourt.core.offsets import chunk_spans
from ragcourt.io.catalog import catalog_entries
from ragcourt.stages.specs import offered
from ragcourt.testing import FakeEmbedder, ScriptedModel, corpus_path
from ragcourt.types import ChatRequest
from tests.fake_libraries import install

ENTRIES = [entry for entry in catalog_entries() if entry.kind != "model"]
DOCUMENTS = load_documents(corpus_path()).documents
EDGE_CASES = ["", "one line with no end", "x" * 3000, "Ünïcödé — ☃ text. Second sentence!\n\n" * 20]
EMBEDDER = FakeEmbedder()
CHUNKS = ["the worker retries failed jobs", "cron schedules the sweeper", "retries wait ten seconds"]
LIBRARIES = {"chonkie": "chonkie", "langchain": "langchain_text_splitters", "llamaindex": "llama_index"}
# Adapters whose library drives a real model (a tokenizer, a network): too deep to fake, so they run here
# only with the real `local` extra, and are smoke-tested (tests/real).
REAL_MODEL_ONLY = {"chonkie.semantic", "chonkie.neural"}


def installed(distribution: str) -> bool:
    try:
        version(distribution)
    except PackageNotFoundError:
        return False
    return True


def names(kind: str) -> list[str]:
    return [entry.name for entry in ENTRIES if entry.kind == kind]


def reply(request: ChatRequest) -> str:
    """One JSON reply every chat-calling stage can read: each takes its own key."""
    del request
    return '{"order": [1], "queries": ["when are jobs retried"], "passage": "jobs are retried", "cuts": [2]}'


def inputs(function: object) -> dict[str, Any]:
    """What ragcourt would inject, from the fakes (and a chat model's name, for a stage that calls one)."""
    given = offered(function, {"model": "fake-chat"}) if offered(function, {"client": None}) else {}
    return given | offered(
        function,
        {
            "client": ScriptedModel(reply),
            "prompt": "{{question}} {{passages}} {{text}} {{sentences}} {{n}}",
            "embed": lambda texts: EMBEDDER.embed(texts).vectors,
            "allow_download": True,
            "keep_rewrite": lambda query, texts: None,
        },
    )


class CharacterEncoding:
    """A tiktoken stand-in, one token per character, so langchain.token needs no encoding file."""

    def encode(self, text: str, **_: object) -> list[int]:
        return [ord(char) for char in text]

    def decode(self, tokens: list[int]) -> str:
        return "".join(chr(token) for token in tokens)


@pytest.fixture(autouse=True)
def fake_local(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    install(monkeypatch, tmp_path)
    if find_spec("tiktoken") is not None:
        import tiktoken

        monkeypatch.setattr(tiktoken, "get_encoding", lambda name: CharacterEncoding())


def chunk_with(name: str) -> Callable[[str], list[str]]:
    entry = next(entry for entry in ENTRIES if entry.name == name and entry.kind == "chunker")
    module = LIBRARIES.get(entry.extra)
    if module and find_spec(module) is None:
        pytest.skip(f"the {entry.extra} extra is not installed")
    if name in REAL_MODEL_ONLY and not installed("sentence-transformers"):
        pytest.skip("runs a real model: needs the local extra (and is smoke-tested)")
    function = stages.find("chunker", name).function
    extra = inputs(function)
    return lambda text: function(text, **extra)


@pytest.mark.parametrize("name", names("chunker"))
def test_every_chunk_is_text_of_its_document(name: str) -> None:
    chunk = chunk_with(name)
    for document in DOCUMENTS[:6]:
        pieces = chunk(document.text)
        assert pieces, document.id
        chunk_spans(document, pieces, name)  # raises ChunkNotInSource otherwise
        assert pieces == chunk(document.text)  # deterministic


@pytest.mark.parametrize("name", names("chunker"))
@pytest.mark.parametrize("text", EDGE_CASES, ids=["empty", "one-line", "long-word", "unicode"])
def test_edge_cases_are_text_of_the_source(name: str, text: str) -> None:
    chunk = chunk_with(name)
    chunk_spans(Document("d", text), chunk(text), name)


@pytest.mark.parametrize("name", names("embedder"))
def test_one_vector_per_text_with_counts_or_none(name: str) -> None:
    function = stages.find("embedder", name).function
    models = {"ollama": "fake-model", "endpoint": "endpoint:fake/model"}  # st names its own default
    built = function(**(inputs(function) | ({"model": models[name]} if name in models else {})))
    embedded = built.embed(CHUNKS)
    question = built.embed(["when are jobs retried"], as_query=True)
    assert len(embedded.vectors) == len(CHUNKS) and len({len(vector) for vector in embedded.vectors}) == 1
    assert len(question.vectors[0]) == len(embedded.vectors[0])
    assert embedded.token_counts is None or len(embedded.token_counts) == len(CHUNKS)
    assert built.model and built.tokenizer


@pytest.mark.parametrize("name", names("retriever"))
def test_a_search_gives_ranked_indices_deterministically(name: str) -> None:
    function = stages.find("retriever", name).function
    vectors = EMBEDDER.embed(CHUNKS).vectors

    def embed_query(text: str) -> list[float]:
        return EMBEDDER.embed([text], as_query=True).vectors[0]

    search = function(CHUNKS, vectors, embed_query, **inputs(function))
    ranked = search("how long do retries wait", 2)
    assert 1 <= len(ranked) <= 2 and all(0 <= index < len(CHUNKS) for index, _ in ranked)
    assert [score for _, score in ranked] == sorted((score for _, score in ranked), reverse=True)
    assert ranked == search("how long do retries wait", 2)


@pytest.mark.parametrize("name", names("reranker"))
def test_one_score_per_candidate(name: str) -> None:
    function = stages.find("reranker", name).function
    scores = function("how long do retries wait", CHUNKS, **inputs(function))
    assert len(scores) == len(CHUNKS) and all(isinstance(score, float) for score in scores)
