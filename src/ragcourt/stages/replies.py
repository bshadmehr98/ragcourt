"""Reading the JSON reply of a chat model, for the stages that ask one (change 0007).

A reply holds one JSON object somewhere in its text (models add words around it); a stage reads one key of
it. Anything unreadable is None, and each stage says what it then does.
"""

from __future__ import annotations

import json
from typing import cast


def reply_field(reply: str, key: str) -> object:
    """The value of ``key`` in the first-to-last-brace JSON object of a reply, or None."""
    start, end = reply.find("{"), reply.rfind("}")
    if start < 0 or end < start:
        return None
    try:
        data: object = json.loads(reply[start : end + 1])
    except json.JSONDecodeError:
        return None
    return cast(dict[str, object], data).get(key) if isinstance(data, dict) else None
