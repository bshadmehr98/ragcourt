"""The chat cache: a reply is asked once, kept in plain files, and a torn write is trimmed (change 0007)."""

from pathlib import Path

from ragcourt.io.chat_cache import REPLIES, CachedChat, load_replies
from ragcourt.stages.retrievers.hyde import read_passage
from ragcourt.stages.retrievers.multi_query import read_queries
from ragcourt.stages.scoring import fuse, top
from ragcourt.testing import ScriptedModel
from ragcourt.types import ChatRequest, ModelInfo


def test_a_reply_is_asked_once_and_kept_across_clients(tmp_path: Path) -> None:
    model = ScriptedModel(lambda request: f"reply to {request.prompt}")
    first = CachedChat(model, tmp_path)
    assert first.chat(ChatRequest("m", "p1")) == "reply to p1"
    assert first.chat(ChatRequest("m", "p1")) == "reply to p1" and first.calls == 1
    assert first.chat(ChatRequest("m", "p1", seed=1)) == "reply to p1" and first.calls == 2  # other sampling
    again = CachedChat(model, tmp_path)
    assert again.chat(ChatRequest("m", "p1")) == "reply to p1" and again.calls == 0
    assert len(model.requests) == 2
    assert again.embed("e", ["a"]).vectors and again.show("e").name == "e" and again.rerank("e", "q", ["q"])


def test_a_torn_last_line_is_trimmed(tmp_path: Path) -> None:
    model = ScriptedModel(lambda request: "ok")
    CachedChat(model, tmp_path).chat(ChatRequest("m", "p"))
    (path,) = tmp_path.glob(f"*/{REPLIES}")
    path.write_text(path.read_text() + '{"key": "torn')
    assert len(load_replies(path)) == 1 and path.read_text().endswith("}\n")
    assert load_replies(tmp_path / "missing.jsonl") == {}


def test_replies_are_read_and_lists_fused() -> None:
    assert read_queries('x {"queries": ["a", "a", " ", "b", 3]} y', 5) == ["a", "b"]
    assert read_queries("no json", 2) == [] and read_queries('{"queries": "a"}', 2) == []
    assert read_passage('{"passage": " text "}') == "text" and read_passage("{bad") == ""
    assert top(fuse([[(0, 1.0), (1, 0.5)], [(1, 9.0)]], [1.0, 1.0]), 2) == [(1, 1 / 62 + 1 / 61), (0, 1 / 61)]


class Server(ScriptedModel):
    """A scripted model that says which server it is, as an endpoint's show() does."""

    def __init__(self, address: str) -> None:
        super().__init__(lambda request: f"reply from {address}")
        self.address = address

    def show(self, model: str) -> ModelInfo:
        return ModelInfo(f"{self.address}/{model}")


def test_the_same_model_on_two_servers_keeps_two_folders(tmp_path: Path) -> None:
    first = CachedChat(Server("http://a"), tmp_path)
    second = CachedChat(Server("http://b"), tmp_path)
    assert first.chat(ChatRequest("m", "p")) == "reply from http://a"
    assert second.chat(ChatRequest("m", "p")) == "reply from http://b"  # not the other server's reply
    assert len(list(tmp_path.iterdir())) == 2
