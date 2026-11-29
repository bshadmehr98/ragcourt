"""multi_query and hyde with a scripted model: what they search, what they note, when they refuse (0007)."""

import pytest

from ragcourt import ConfigError, stages
from ragcourt.testing import FakeEmbedder, ScriptedModel

EMBEDDER = FakeEmbedder()
CHUNKS = ["the worker retries failed jobs", "cron schedules the sweeper", "retries wait ten seconds"]
VECTORS = EMBEDDER.embed(CHUNKS).vectors
QUESTION = "how long do retries wait"


def embed_query(text: str) -> list[float]:
    return EMBEDDER.embed([text], as_query=True).vectors[0]


def dense_order(query: str) -> list[int]:
    search = stages.find("retriever", "dense").function(CHUNKS, VECTORS, embed_query)
    return [index for index, _ in search(query, 3)]


def search_with(name: str, reply: str, **extra: object) -> tuple[list[int], list[tuple[str, list[str]]]]:
    noted: list[tuple[str, list[str]]] = []
    build = stages.find("retriever", name).function
    search = build(
        CHUNKS,
        VECTORS,
        extra.pop("embed_query", embed_query),
        client=ScriptedModel([reply]),
        prompt="{{question}} {{n}}",
        model="m",
        keep_rewrite=lambda query, texts: noted.append((query, texts)),
        **extra,
    )
    return [index for index, _ in search(QUESTION, 3)], noted


@pytest.mark.parametrize("name", ["multi_query", "hyde"])
def test_an_unreadable_reply_searches_the_question_and_notes_nothing(name: str) -> None:
    extra = {"embed": lambda texts: EMBEDDER.embed(texts).vectors} if name == "hyde" else {}
    order, noted = search_with(name, "sorry, no", **extra)
    assert order == dense_order(QUESTION) and noted == [(QUESTION, [])]


def test_an_identity_rewording_ranks_as_the_base() -> None:
    order, noted = search_with("multi_query", f'{{"queries": ["{QUESTION}"]}}')
    assert order == dense_order(QUESTION) and noted == [(QUESTION, [QUESTION])]


def test_hyde_embeds_its_passage_as_a_document_never_as_a_question() -> None:
    embedded: list[str] = []

    def embed(texts: list[str]) -> list[list[float]]:
        embedded.extend(texts)
        return EMBEDDER.embed(texts).vectors

    def no_question(text: str) -> list[float]:
        raise AssertionError(f"embedded as a question: {text}")

    passage = "Retries wait ten seconds, then longer."
    order, noted = search_with("hyde", f'{{"passage": "{passage}"}}', embed=embed, embed_query=no_question)
    assert embedded == [passage] and noted == [(QUESTION, [passage])] and order[0] == 2


@pytest.mark.parametrize("name", ["multi_query", "hyde"])
def test_without_a_chat_model_they_refuse(name: str) -> None:
    with pytest.raises(ConfigError, match="needs a chat model"):
        stages.find("retriever", name).function(CHUNKS, VECTORS, embed_query)
