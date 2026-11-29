"""Guarantees 47 and 48: query rewrites are shown and paid once; the new mechanisms are precise (0007)."""

import json
from pathlib import Path

from ragcourt.core.blame import MECHANISM_NAMES
from ragcourt.testing import FakeOllamaState
from tests.conftest import Run, results_of

FLAGS = (
    "--embedders",
    "fake-embed",
    "--chunkers",
    "recursive:size=200,overlap=20",
    "--retrievers",
    "dense,hyde,multi_query:n=2",
    "--rerankers",
    "none",
)


def rewrite_calls(state: FakeOllamaState) -> int:
    asked = [body for path, body in state.requests if path == "/api/chat"]
    return sum(1 for body in asked if "You help a search system" in json.dumps(body))


def test_ac47_rewrites_are_in_the_plan_the_results_and_asked_once(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    project, state = rank_project
    code, out, err = run("rank", corpus, "--yes", *FLAGS)
    assert code == 0, err
    plan = out[: out.index("Step 1 of 4")]
    for words in ("Stages that call a chat model", "retriever hyde", "retriever.multi_query", "fake-chat"):
        assert words in plan
    assert "the question only" in plan
    first = rewrite_calls(state)
    assert first > 0
    saved = [
        json.loads(path.read_text()) for path in (project / ".ragcourt" / "runs").glob("*/configs/*.json")
    ]
    kept = [saved_one for saved_one in saved if saved_one["spec"]["retriever"].startswith("multi_query")]
    rewritten = [result["rewrites"] for result in kept[0]["results"].values()]
    assert all(len(texts) == 2 and texts[0].endswith(" exactly") for texts in rewritten)
    configurations = results_of(project)["configurations"]
    assert any("rewrites" in item for item in configurations if "hyde" in item["label"])
    code, _, err = run("rank", corpus, "--yes", *FLAGS)
    assert code == 0, err
    assert rewrite_calls(state) == first  # every reply was kept


def test_ac48_every_new_mechanism_is_named_and_ordered() -> None:
    for name in ("retriever.rewrite", "retriever.child_split", "ranking.diversified"):
        assert name in MECHANISM_NAMES
    assert MECHANISM_NAMES.index("retriever.rewrite") < MECHANISM_NAMES.index("retriever.child_split")
    assert MECHANISM_NAMES.index("ranking.diversified") < MECHANISM_NAMES.index("ranking.not_rescued")


def test_ac47_a_chunker_that_asks_a_model_is_planned_and_asks_once(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    _, state = rank_project
    flags = (
        "--embedders",
        "fake-embed",
        "--chunkers",
        "llm_boundaries",
        "--retrievers",
        "dense",
        "--rerankers",
        "none",
    )
    code, out, err = run("rank", corpus, "--yes", *flags)
    assert code == 0, err
    assert "chunker llm_boundaries" in out[: out.index("Step 1 of 4")] and "chunker.llm_boundaries" in out
    assert "the chunker step's time is unknown: no chunk count is known before the run" in out
    assert "(llm_boundaries: they call a model or need a file fetched only after your yes)" in out
    assert "At least" in out and "a lower bound" in out and "Up to" not in out
    asked = len([body for path, body in state.requests if path == "/api/chat"])
    code, _, err = run("rank", corpus, "--yes", *flags)
    assert code == 0, err
    assert len([body for path, body in state.requests if path == "/api/chat"]) == asked  # kept replies


def test_unreadable_boundary_replies_are_counted_under_the_board(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    project, state = rank_project
    state.reply.extra["You split a document into chunks"] = "sorry, I cannot help"  # type: ignore[union-attr]
    flags = (
        "--embedders",
        "fake-embed",
        "--chunkers",
        "llm_boundaries",
        "--retrievers",
        "dense",
        "--rerankers",
        "none",
    )
    code, out, err = run("rank", corpus, "--yes", *flags)
    assert code == 0, err
    assert "Note: the chunker llm_boundaries could not read its model's reply for" in out
    costs = [item["costs"] for item in results_of(project)["configurations"]]
    assert costs[0]["unreadable_replies"] >= len(list(corpus.iterdir()))  # one window per document at least


def test_the_chunker_notes_each_unreadable_window() -> None:
    from ragcourt import stages
    from ragcourt.testing import ScriptedModel

    noted: list[int] = []
    chunk = stages.find("chunker", "llm_boundaries").function
    text = "One is here. Two is here.\n\nThree is here."
    pieces = chunk(
        text,
        client=ScriptedModel(["no"]),
        prompt="{{sentences}}",
        model="m",
        note_unreadable=lambda: noted.append(1),
    )
    assert pieces == [text] and noted == [1]


def test_cache_clear_forgets_the_kept_replies(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    project, state = rank_project
    assert run("rank", corpus, "--yes", *FLAGS)[0] == 0
    first = rewrite_calls(state)
    assert (project / ".ragcourt" / "cache" / "chat").is_dir()
    code, out, _ = run("cache", "clear")
    assert code == 0 and "cache/chat" in out and not (project / ".ragcourt" / "cache" / "chat").exists()
    assert run("rank", corpus, "--yes", *FLAGS)[0] == 0
    assert rewrite_calls(state) == 2 * first  # every rewrite asked again


def test_the_plan_says_which_counts_it_does_not_know(
    rank_project: tuple[Path, FakeOllamaState], corpus: Path, run: Run
) -> None:
    flags = (
        "--embedders",
        "fake-embed",
        "--chunkers",
        "recursive:size=200,overlap=20;llm_boundaries",
        "--retrievers",
        "dense",
        "--rerankers",
        "none",
        "--budget-minutes",
        "500",
    )
    code, out, err = run("rank", corpus, "--yes", *flags)
    assert code == 0, err
    plan = out[: out.index("Step 1 of 4")]
    assert "estimated: the chunk counts of llm_boundaries are not known before the run" in plan
    assert "take them as the mean of the others" in plan and "Up to" not in plan
    assert "The time budget is checked against this partial estimate" in plan
