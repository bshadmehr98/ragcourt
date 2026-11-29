"""The end of a run, written for people (design §13.2)."""

import json

from ragcourt.commands.demo import RECORDING
from ragcourt.io.rank_output import summary_text


def test_the_legend_states_the_configured_token_budget() -> None:
    results = json.loads((RECORDING / "results.json").read_text(encoding="utf-8"))
    results["plan"]["settings"]["budget_tokens"] = 250
    text = summary_text(results, quiet=False)
    assert "first 250 reference tokens retrieved" in text
    assert "400" not in text
