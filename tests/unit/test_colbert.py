"""The colbert reranker: MaxSim against hand-worked numbers, the model loaded once and asked first (0007)."""

from pathlib import Path

import pytest

from ragcourt import ConfigError, stages
from ragcourt.stages.rerankers.colbert import maxsim
from tests.fake_libraries import install


def test_maxsim_by_hand() -> None:
    query = [[1.0, 0.0], [0.0, 1.0]]
    document = [[0.5, 0.5], [2.0, 0.0]]
    assert maxsim(query, document) == 2.0 + 0.5  # best for the first token is 2.0, for the second 0.5
    assert maxsim(query, []) == 0.0


def test_colbert_scores_each_candidate_and_asks_before_a_download(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    loads = install(monkeypatch, tmp_path)
    colbert = stages.find("reranker", "colbert").function
    with pytest.raises(ConfigError, match="not on this machine"):
        colbert("q", ["a"])
    scores = [
        colbert("retries wait", ["cron runs", "retries wait ten"], allow_download=True) for _ in range(2)
    ]
    assert scores[0] == scores[1] and scores[0][1] > scores[0][0]
    assert [kind for kind, _, _ in loads.models] == ["ColBERT"]
