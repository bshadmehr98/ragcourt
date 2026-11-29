"""The scripted models of ``ragcourt.testing`` (design §15.2)."""

import json

from ragcourt.testing import ScriptedReplies


def test_extra_replies_are_chosen_by_prompt_prefix_before_the_scripted_ones() -> None:
    replies = ScriptedReplies(
        extra={"You advise on how to chunk": "ADVICE", "Write a Python chunker": "CODE"}
    )
    assert replies("You advise on how to chunk these documents.") == "ADVICE"
    assert replies("Write a Python chunker for them.") == "CODE"
    assert json.loads(replies("QUESTION: anything else"))["verdict"] == "yes"  # the scripted judge
    assert replies.calls == [
        "You advise on how to chunk these documents.",
        "Write a Python chunker for them.",
        "QUESTION: anything else",
    ]
