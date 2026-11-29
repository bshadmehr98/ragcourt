"""Building embedders from names: Ollama models, endpoint models, registered stages (design §7.3)."""

from pathlib import Path

import pytest

from ragcourt import ConfigError
from ragcourt.io.client import Client
from ragcourt.io.embedders import endpoint_model, make_embedder
from ragcourt.stages.embedders.endpoint import tiktoken_counter
from ragcourt.stages.embedders.ollama import known_prefixes
from ragcourt.testing import FakeEmbedder, FakeOllamaState, fake_endpoint
from ragcourt.types.config import Config, Endpoint


def test_an_ollama_model_measures_its_limit_in_force(ollama: tuple[str, FakeOllamaState]) -> None:
    url, state = ollama
    embedder = make_embedder("fake-embed", Client(Config(project=Path(), ollama_url=url)))
    assert embedder.max_tokens == 64
    assert embedder.embed(["one two"]).token_counts == [2]
    probe = next(body for path, body in state.requests if path == "/api/embed")
    assert len(probe["input"][0].split()) > 64


def test_documented_prefixes_are_used_and_can_be_changed(ollama: tuple[str, FakeOllamaState]) -> None:
    url, state = ollama
    state.models["nomic-embed-text"] = 2048
    client = Client(Config(project=Path(), ollama_url=url))
    embedder = make_embedder("nomic-embed-text", client)
    embedder.embed(["the chunk"])
    embedder.embed(["the question"], as_query=True)
    sent = [body["input"][0] for path, body in state.requests if path == "/api/embed"][-2:]
    assert sent == ["search_document: the chunk", "search_query: the question"]
    plain = make_embedder("ollama:model=nomic-embed-text,query_prefix=,document_prefix=", client)
    assert (plain.query_prefix, plain.document_prefix) == ("", "")  # type: ignore[attr-defined]
    assert known_prefixes("mxbai-embed-large:latest")[1] == ""
    assert known_prefixes("unknown") == ("", "")


def test_endpoint_and_registered_embedders() -> None:
    with fake_endpoint() as (url, _):
        client = Client(Config(project=Path(), endpoints={"e": Endpoint("e", url)}))
        remote = make_embedder("endpoint:e/text-embed", client)
        assert remote.max_tokens is None and remote.embed(["a"]).token_counts is None
        fake = make_embedder("fake:max_tokens=7", client)
        assert isinstance(fake, FakeEmbedder) and fake.max_tokens == 7
        with pytest.raises(ConfigError, match="has no parameter 'nope'"):
            make_embedder("fake:nope=1", client)


def test_an_endpoint_embedder_takes_its_parameters_as_a_spec() -> None:
    with fake_endpoint() as (url, state):
        client = Client(Config(project=Path(), endpoints={"e": Endpoint("e", url)}))
        spec = "endpoint:model=endpoint:e/text-embed,max_tokens=512,query_prefix=Q|"
        remote = make_embedder(spec, client)
        assert remote.model == "endpoint:e/text-embed" and remote.max_tokens == 512
        remote.embed(["the question"], as_query=True)
        assert state.requests[-1][1]["input"] == ["Q|the question"]
        with pytest.raises(ConfigError, match="has no parameter 'size'"):
            make_embedder("endpoint:model=endpoint:e/text-embed,size=1", client)
        with pytest.raises(ConfigError, match="write tiktoken:<encoding>"):
            make_embedder("endpoint:model=endpoint:e/text-embed,tokenizer=bpe", client)
        with pytest.raises(ConfigError, match="write endpoint:NAME/MODEL"):
            make_embedder("endpoint:model=e/text-embed", client)


def test_the_endpoint_model_of_an_embedder_name_is_what_is_priced() -> None:
    assert endpoint_model("endpoint:e/text-embed") == "endpoint:e/text-embed"
    assert endpoint_model("endpoint:model=endpoint:e/text-embed,max_tokens=512") == "endpoint:e/text-embed"
    assert endpoint_model("nomic-embed-text") is None
    assert endpoint_model("fake:max_tokens=7") is None
    assert endpoint_model("endpoint:max_tokens=512") is None  # a spec without a model names none


def test_a_named_tokenizer_counts_with_tiktoken(
    no_network: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("tiktoken")
    try:
        tiktoken_counter("cl100k_base", allow_download=True)  # with the network blocked: stays offline
    except Exception:  # noqa: BLE001 (tiktoken raises its HTTP library's errors when the file is not cached)
        pytest.skip("tiktoken's cl100k_base is not cached on this machine")
    monkeypatch.undo()  # the fake endpoint below is on 127.0.0.1
    with fake_endpoint() as (url, _):
        client = Client(Config(project=Path(), endpoints={"e": Endpoint("e", url)}))
        spec = "endpoint:model=endpoint:e/text-embed,tokenizer=tiktoken:cl100k_base"
        remote = make_embedder(spec, client, allow_download=True)
        assert remote.tokenizer == "tiktoken:cl100k_base (measured)"
        assert remote.embed(["hello world"]).token_counts == [2]


def test_the_documented_prefixes_of_change_0007_are_applied() -> None:
    assert known_prefixes("snowflake-arctic-embed2:latest") == ("query: ", "")
    assert known_prefixes("nomic-embed-text-v2-moe") == ("search_query: ", "search_document: ")
    assert known_prefixes("bge-m3") == ("", "") and known_prefixes("embeddinggemma-2:270m") == ("", "")


def test_an_endpoint_tokenizer_s_file_is_fetched_only_after_a_yes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    pytest.importorskip("tiktoken")
    from ragcourt.core.search import Candidates
    from ragcourt.flows.downloads import local_models

    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    with pytest.raises(ConfigError, match="cl100k_base file is not on this machine"):
        tiktoken_counter("cl100k_base")
    spec = "endpoint:model=endpoint:e/text-embed,tokenizer=tiktoken:cl100k_base"
    listed = local_models(Candidates((spec, "endpoint:e/other"), ("recursive",), ("dense",), ("none",)))
    assert [(item.model, item.stage, item.on_machine) for item in listed] == [
        ("tiktoken cl100k_base", "embedder endpoint", False)
    ]
