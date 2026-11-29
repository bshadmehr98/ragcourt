"""Guarantee 48: the causes of change 0007 fire on their planted case, not on its near miss (§9.1).

Through the command line, on a planted corpus: one answer passage among eighty filler
paragraphs, questions of your own (so no question is written), k = 1. A chat model that rewrites every
question toward the filler makes `hyde` and `multi_query` lose a chunk the plain question finds
(`retriever.rewrite`); one that rewrites it to the answer is the near miss. Every blamed question has
exactly one cause. `retriever.sparse_only` is planted here too; `retriever.child_split` through the
probes of a real evaluator (tests/unit/test_probes_0007.py), `ranking.diversified` in tests/unit/test_blame.py.
"""

import itertools
import json
from pathlib import Path

import pytest

from ragcourt.testing import FakeOllamaState
from tests.conftest import Run, results_of

ANSWER = "The sweeper deletes finished jobs after fourteen days."
QUESTIONS = [
    "When does the sweeper delete finished jobs?",
    "After how many days are finished jobs deleted by the sweeper?",
    "How long until the sweeper deletes a finished job?",
    "Which days count before the sweeper deletes finished jobs?",
    "Does the sweeper delete finished jobs after fourteen days?",
    "How many days before finished jobs are deleted?",
]


@pytest.fixture
def planted(tmp_path: Path) -> tuple[Path, Path]:
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "answer.md").write_text(f"# Sweeper\n\n{ANSWER}\n")
    filler = [
        f"Zebra fact {number}: zebras graze, zebras run, zebra herds number {number}." for number in range(60)
    ]
    (docs / "zebras.md").write_text("\n\n".join(filler) + "\n")
    mine = tmp_path / "mine.jsonl"
    mine.write_text("".join(json.dumps({"question": text, "quote": ANSWER}) + "\n" for text in QUESTIONS))
    return docs, mine


def flags(retriever: str, mine: Path) -> tuple[str, ...]:
    return (
        "--yes",
        "--questions",
        "0",
        "--questions-file",
        str(mine),
        "--k",
        "1",
        "--embedders",
        "fake-embed",
        "--chunkers",
        "paragraph:size=20",
        "--retrievers",
        retriever,
        "--rerankers",
        "none",
    )


def causes(project: Path) -> list[str]:
    blames = results_of(project)["blames"]
    assert all(isinstance(blame["mechanism"], str) and blame["mechanism"] for blame in blames)  # one each
    return [blame["mechanism"] for blame in blames]


@pytest.mark.parametrize("retriever", ["hyde", "multi_query:n=2"])
def test_ac48_a_rewrite_that_loses_the_chunk_is_retriever_rewrite(
    retriever: str, rank_project: tuple[Path, FakeOllamaState], planted: tuple[Path, Path], run: Run
) -> None:
    project, state = rank_project
    docs, mine = planted
    state.reply.extra["You help a search system"] = (  # type: ignore[union-attr]
        '{"passage": "zebras graze zebras run zebra herds", "queries": ["zebras graze", "zebra herds run"]}'
    )
    code, _, err = run("rank", docs, *flags(retriever, mine))
    assert code == 0, err
    found = causes(project)
    assert found and set(found) == {"retriever.rewrite"}


@pytest.mark.parametrize("retriever", ["hyde", "multi_query:n=2"])
def test_ac48_near_miss_a_rewrite_that_keeps_the_answer_is_not_blamed(
    retriever: str, rank_project: tuple[Path, FakeOllamaState], planted: tuple[Path, Path], run: Run
) -> None:
    project, state = rank_project
    docs, mine = planted
    reply = json.dumps({"passage": ANSWER, "queries": [ANSWER, "sweeper deletes finished jobs"]})
    state.reply.extra["You help a search system"] = reply  # type: ignore[union-attr]
    code, _, err = run("rank", docs, *flags(retriever, mine))
    assert code == 0, err
    assert "retriever.rewrite" not in causes(project)


PUNCTUATED = [f"{a}, {b}, {c}?" for a, b, c in itertools.permutations(["sweeper", "finished", "fourteen"])]


@pytest.mark.parametrize(("questions", "expected"), [(PUNCTUATED, True), (QUESTIONS, False)])
def test_ac48_sparse_only_when_the_sparse_encoder_misses_what_dense_finds(  # noqa: PLR0913 (fixtures)
    questions: list[str],
    expected: bool,
    rank_project: tuple[Path, FakeOllamaState],
    planted: tuple[Path, Path],
    run: Run,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """The fake sparse encoder weighs whitespace-split words, so "sweeper," shares nothing with "sweeper";
    the fake embedder splits off punctuation and finds the answer: the planted case. The near miss asks in
    plain words, which the sparse encoder shares."""
    from tests.fake_libraries import install

    project, _ = rank_project
    docs, mine = planted
    install(monkeypatch, tmp_path)
    rows = [json.dumps({"question": text, "quote": ANSWER}) for text in questions]
    mine.write_text("\n".join(rows) + "\n")
    code, _, err = run("rank", docs, *flags("sparse", mine))
    assert code == 0, err
    assert ("retriever.sparse_only" in causes(project)) is expected


@pytest.mark.parametrize(
    ("child", "holds"), [("sentence,child_size=6", False), ("recursive,child_size=200", True)]
)
def test_ac48_a_child_search_that_loses_a_chunk_whole_chunks_find_is_child_split(
    child: str, holds: bool, tmp_path: Path
) -> None:
    """Measured by the probes of a real evaluator: whether a child holds the quote or not, the child search
    lost what the base on whole chunks finds, so the cause is the wrapper's (D-073); the evidence says which."""
    from dataclasses import replace

    from ragcourt.core.blame import cause
    from ragcourt.flows.probes import Prober
    from ragcourt.types.results import PipelineSpec
    from tests.unit.test_probes_0007 import evaluator

    built = evaluator(tmp_path)
    spec = PipelineSpec("paragraph:size=200", "fake", f"parent_child:child={child}", "none")
    facts = Prober(built, spec, []).facts(built.questions[0], built.evaluate(spec).results["q1"], frozenset())
    mechanism, evidence, _ = cause(replace(facts, retrieved=(), final=()))
    assert mechanism == "retriever.child_split" and facts.child_holds is holds
    assert ("one child holds the whole quote" in evidence) is holds
