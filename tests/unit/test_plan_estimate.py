"""The estimate counts the chat calls of stages, and a chunk count unknown before the run (change 0007)."""

from pathlib import Path

from ragcourt.core.plan import Workload, estimate, known_counts
from ragcourt.core.search import Candidates
from ragcourt.flows.budgets import estimated_cost
from ragcourt.flows.stage_inputs import WINDOW_TOKENS, chat_work
from ragcourt.io.project import ProjectOptions, open_project
from ragcourt.types import Corpus, Document


def test_an_unknown_count_is_the_mean_of_the_known_ones() -> None:
    assert known_counts([None, 30, 10]) == [20, 30, 10]
    assert known_counts([None]) == [0] and known_counts([]) == []


def test_the_estimate_by_hand() -> None:
    work = Workload(
        0, 10, ("e",), {"semantic": None, "b": 30, "c": 10}, 0, rewrite_retrievers=2, boundary_windows=3
    )
    guess = estimate(work)
    # step 1: (20 chunks, the mean, + 10 questions) / 40 per second; step 2: (30 + 10) / 40 s and 3 windows
    # of 2.7 s; step 3: 0.1 minute and 10 questions x 2 rewriting retrievers x 0.5 s.
    assert guess.step_minutes["embedder"] == round(30 / 40 / 60, 2)
    assert guess.step_minutes["chunker"] == round((40 / 40 + 3 * 2.7) / 60, 2)
    assert guess.step_minutes["retriever"] == round(0.1 + 10 * 2 * 0.5 / 60, 2)
    assert guess.stage_calls == 3 + 10 * 2 and guess.embed_texts == 20 + 40 + 10 * 3


def test_chat_work_on_two_documents(tmp_path: Path) -> None:
    project = open_project(ProjectOptions(tmp_path))
    words = " ".join(["word"] * (WINDOW_TOKENS + 10))  # one document a little over one window
    corpus = Corpus((Document("a.md", words), Document("b.md", "Short.")), ())
    candidates = Candidates(
        ("fake",), ("llm_boundaries", "recursive"), ("dense", "hyde", "multi_query"), ("none",)
    )
    assert chat_work(project, corpus, candidates) == (2, (WINDOW_TOKENS + 11) // WINDOW_TOKENS + 2)


def test_a_priced_endpoint_with_uncounted_texts_has_an_unknown_cost(tmp_path: Path) -> None:
    (tmp_path / "ragcourt.toml").write_text(
        '[endpoints.e]\nbase_url = "http://localhost:1"\n[prices]\n"endpoint:e/m" = 0.02\n'
    )
    project = open_project(ProjectOptions(tmp_path))
    texts = ["x" * 4_000_000]  # a million estimated tokens
    assert estimated_cost(project, ("endpoint:e/m",), texts) == 0.02
    assert estimated_cost(project, ("endpoint:e/m",), texts, bounded=False) is None
    assert estimated_cost(project, ("nomic-embed-text",), texts, bounded=False) == 0.0  # local costs nothing
