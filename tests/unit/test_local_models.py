"""In-process models: read from the machine, downloaded only when allowed, loaded once (§7.4, 0007)."""

from pathlib import Path

import pytest

from ragcourt import ConfigError, stages
from ragcourt.stages.local_models import hub_cache, on_machine, size_text
from ragcourt.stages.specs import check_params, parse_spec
from tests.fake_libraries import install


def test_the_hub_cache_follows_the_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("HF_HUB_CACHE", raising=False)
    monkeypatch.setenv("HF_HOME", str(tmp_path / "home"))
    assert hub_cache() == tmp_path / "home" / "hub"
    monkeypatch.delenv("HF_HOME")
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "xdg"))
    assert hub_cache() == tmp_path / "xdg" / "huggingface" / "hub"
    monkeypatch.setenv("HF_HUB_CACHE", str(tmp_path / "set"))
    assert hub_cache() == tmp_path / "set"


def test_a_model_is_on_the_machine_when_downloaded_before_or_a_folder(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    loads = install(monkeypatch, tmp_path)
    assert not on_machine("org/model")
    loads.put_on_machine("org/model")
    assert on_machine("org/model") and on_machine(str(tmp_path))
    assert size_text("BAAI/bge-small-en-v1.5") == "about 0.13 GB (model card)"
    assert size_text("org/model") == "size unknown"


def test_a_model_not_on_the_machine_is_not_loaded_without_a_yes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    loads = install(monkeypatch, tmp_path)
    with pytest.raises(ConfigError, match=r"not on this machine.*huggingface\.co"):
        stages.find("embedder", "st").function(model="org/new")
    with pytest.raises(ConfigError, match="not on this machine"):
        stages.find("reranker", "cross-encoder").function("q", ["a"], model="org/new")
    assert loads.models == []


def test_a_model_on_the_machine_is_read_from_its_files_and_a_yes_allows_a_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    loads = install(monkeypatch, tmp_path)
    loads.put_on_machine("org/here")
    stages.find("embedder", "st").function(model="org/here")
    stages.find("embedder", "st").function(model="org/new", allow_download=True)
    assert loads.models == [
        ("SentenceTransformer", "org/here", True),
        ("SentenceTransformer", "org/new", False),
    ]


def test_a_model_that_needs_its_own_code_is_refused_with_the_reason(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    loads = install(monkeypatch, tmp_path)
    with pytest.raises(ConfigError, match="trust_remote_code"):
        stages.find("embedder", "st").function(model="jinaai/jina-embeddings-v3", allow_download=True)
    with pytest.raises(ConfigError, match="trust_remote_code"):
        stages.find("embedder", "st").function(model="org/needs-code", allow_download=True)
    assert loads.models == []


def test_consent_is_given_by_ragcourt_never_by_a_spec() -> None:
    with pytest.raises(ConfigError, match="no parameter 'allow_download'"):
        check_params(stages.find("embedder", "st").function, parse_spec("st:allow_download=true"))


def test_st_sends_the_documented_prefixes(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    loads = install(monkeypatch, tmp_path)
    st = stages.find("embedder", "st").function
    e5 = st(model="intfloat/e5-base-v2", allow_download=True)
    e5.embed(["a chunk"])
    e5.embed(["a question"], as_query=True)
    own = st(model="org/prompted", allow_download=True)
    own.embed(["chunk"])
    plain = st(model="org/plain", query_prefix="Q: ", allow_download=True)
    embedded = plain.embed(["one two three"], as_query=True)
    assert loads.encoded == ["passage: a chunk", "query: a question", "own-doc: chunk", "Q: one two three"]
    assert embedded.token_counts == [4] and len(embedded.vectors[0]) == len(e5.embed(["x"]).vectors[0])
    assert (e5.query_prefix, own.query_prefix, plain.document_prefix) == ("query: ", "own-query: ", "")


def test_the_cross_encoder_loads_its_model_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    loads = install(monkeypatch, tmp_path)
    rerank = stages.find("reranker", "cross-encoder").function
    scores = [
        rerank("retries wait", ["cron runs", "retries wait ten"], allow_download=True) for _ in range(3)
    ]
    assert scores == [[0.0, 2.0]] * 3
    assert loads.models == [("CrossEncoder", "cross-encoder/ms-marco-MiniLM-L6-v2", False)]


def test_no_catalogued_model_needs_code_from_the_hub(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from ragcourt.io.catalog import catalog_entries
    from ragcourt.stages.local_models import NEEDS_REMOTE_CODE

    hub_ids = [entry.name.partition("model=")[2] for entry in catalog_entries() if "model=" in entry.name]
    assert hub_ids and not [model for model in hub_ids if model.startswith(NEEDS_REMOTE_CODE)]
    install(monkeypatch, tmp_path)
    with pytest.raises(ConfigError, match="is refused: it needs trust_remote_code"):
        stages.find("embedder", "st").function(
            model="Snowflake/snowflake-arctic-embed-m-v2.0", allow_download=True
        )


def test_a_load_sends_no_telemetry_and_no_token(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    import os

    install(monkeypatch, tmp_path)
    monkeypatch.delenv("HF_HUB_DISABLE_TELEMETRY", raising=False)
    monkeypatch.setenv("HF_HUB_DISABLE_IMPLICIT_TOKEN", "0")  # a value the user set is kept
    stages.find("embedder", "st").function(model="org/new", allow_download=True)
    assert (
        os.environ["HF_HUB_DISABLE_TELEMETRY"] == "1" and os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] == "0"
    )


def test_the_plan_lists_a_semantic_chunker_s_st_model_and_langchain_token_s_encoding(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from ragcourt.core.search import Candidates
    from ragcourt.flows.downloads import local_models

    install(monkeypatch, tmp_path)
    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path / "tiktoken"))
    chunkers = ("semantic:model=st:model=BAAI/bge-small-en-v1.5", "langchain.token", "recursive")
    listed = local_models(Candidates(("fake",), chunkers, ("dense",), ("none",)))
    assert [(item.model, item.host, item.on_machine) for item in listed] == [
        ("BAAI/bge-small-en-v1.5", "huggingface.co", False),
        ("tiktoken cl100k_base", "openaipublic.blob.core.windows.net", False),
    ]
