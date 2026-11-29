"""The llm_boundaries chunker: the model picks cut points between sentences, never the text (change 0007)."""

import pytest

from ragcourt import ConfigError, stages
from ragcourt.stages.chunkers.llm_boundaries import read_cuts
from ragcourt.testing import ScriptedModel

TEXT = "One is here. Two is here. Three is here.\n\nFour is here. Five is here."
PROMPT = "{{sentences}}"


def test_cuts_are_read_in_range_and_one_based() -> None:
    assert read_cuts('{"cuts": [1, 3, 3, 9, "x"]}', 5) == {2}  # 1 always starts; 9 is out of range
    assert read_cuts("no json", 3) is None and read_cuts('{"cuts": 4}', 5) is None  # unreadable


def test_the_model_chooses_where_chunks_start() -> None:
    model = ScriptedModel(['{"cuts": [3, 4]}'])
    chunk = stages.find("chunker", "llm_boundaries").function
    pieces = chunk(TEXT, client=model, prompt=PROMPT, model="m")
    assert pieces == ["One is here. Two is here.", "Three is here.", "Four is here. Five is here."]
    assert "[5] Five is here." in model.requests[0].prompt


def test_an_unreadable_reply_keeps_the_window_and_windows_split_long_text() -> None:
    chunk = stages.find("chunker", "llm_boundaries").function
    assert chunk(TEXT, client=ScriptedModel(["sorry"]), prompt=PROMPT, model="m") == [TEXT]
    model = ScriptedModel(lambda request: "{}")
    pieces = chunk(TEXT, client=model, prompt=PROMPT, model="m", window=8)
    assert len(model.requests) == len(pieces) > 1 and all(piece in TEXT for piece in pieces)
    with pytest.raises(ConfigError, match="needs a chat model"):
        chunk(TEXT)
