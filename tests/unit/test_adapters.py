"""The library adapters of change 0007: they translate, and a model-backed one asks before loading."""

from importlib.util import find_spec
from pathlib import Path

import pytest

from ragcourt import ConfigError, ExtraMissing, stages
from ragcourt.stages.chunkers.llamaindex_sentence import reference_sentences, reference_tokens
from tests.fake_libraries import install


def test_llamaindex_is_given_the_reference_units() -> None:
    text = "First one. Second one!  Third?"
    assert "".join(reference_sentences(text)) == text and len(reference_sentences(text)) == 3
    assert reference_tokens("Hi, you.") == ["Hi", ",", "you", "."]
    assert reference_sentences("") == []


@pytest.mark.skipif(find_spec("chonkie") is None, reason="the chonkie extra is not installed")
def test_chonkie_s_model_backed_chunkers_load_nothing_without_a_yes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    loads = install(monkeypatch, tmp_path)
    with pytest.raises(ConfigError, match="not on this machine"):
        stages.find("chunker", "chonkie.semantic").function("Some text. More text.")
    with pytest.raises((ConfigError, ExtraMissing)):  # transformers is in the local extra
        stages.find("chunker", "chonkie.neural").function("Some text. More text.")
    assert loads.models == []


@pytest.mark.skipif(find_spec("langchain_text_splitters") is None, reason="the langchain extra is missing")
def test_langchain_character_splits_on_its_separator() -> None:
    pieces = stages.find("chunker", "langchain.character").function("a b\n\nc d\n\ne f", size=4, overlap=0)
    assert pieces == ["a b", "c d", "e f"]


class ByteEncoding:
    """tiktoken's behaviour on characters it splits: one token per UTF-8 byte, decoded with replacement."""

    def encode(self, text: str, **_: object) -> list[int]:
        return list(text.encode("utf-8"))

    def decode(self, tokens: list[int]) -> str:
        return bytes(tokens).decode("utf-8", errors="replace")


@pytest.mark.skipif(find_spec("tiktoken") is None, reason="the tokens extra is missing")
def test_langchain_token_never_returns_a_cut_character(monkeypatch: pytest.MonkeyPatch) -> None:
    import tiktoken

    monkeypatch.setattr(tiktoken, "get_encoding", lambda name: ByteEncoding())
    text = "Ünïcödé — ☃ snow. " * 6
    pieces = stages.find("chunker", "langchain.token").function(text, size=7, overlap=2, allow_download=True)
    assert pieces and all(piece in text for piece in pieces)


@pytest.mark.skipif(find_spec("langchain_text_splitters") is None, reason="the langchain extra is missing")
def test_langchain_token_lets_tiktoken_fetch_nothing_without_a_yes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import hashlib

    from ragcourt.stages.tiktoken_files import ENCODING_FILES, encoding_on_machine

    monkeypatch.setenv("TIKTOKEN_CACHE_DIR", str(tmp_path))
    with pytest.raises(ConfigError, match=r"cl100k_base file is not on this machine.*openaipublic"):
        stages.find("chunker", "langchain.token").function("some text")
    name = hashlib.sha1(ENCODING_FILES["cl100k_base"].encode()).hexdigest()  # noqa: S324 (tiktoken's file name)
    (tmp_path / name).write_text("x")
    assert encoding_on_machine("cl100k_base") and not encoding_on_machine("unknown_base")
