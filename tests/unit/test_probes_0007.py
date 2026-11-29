"""The probes of change 0007: a wrapper's base rank and whether a child holds the quote (design §9.4).

Measured by the Prober on a real evaluator over a planted corpus with the ``fake`` embedder, and fed to
blame, so the planted case of each new cause gets it as THE cause and its near miss does not.
"""

from pathlib import Path

import pytest

from ragcourt.core.blame import cause
from ragcourt.core.pipeline import Settings
from ragcourt.core.relevance import token_map
from ragcourt.flows.evaluate import Evaluator
from ragcourt.flows.probes import Prober
from ragcourt.io.project import ProjectOptions, open_project
from ragcourt.types import Corpus, Document
from ragcourt.types.questions import Question
from ragcourt.types.results import PipelineSpec

QUOTE = "Jobs are swept daily. The sweeper keeps logs."
TEXT = f"# Sweeper\n\n{QUOTE}\n\nZebras graze in herds.\n\nZebras run at dawn."


def evaluator(tmp_path: Path) -> Evaluator:
    corpus = Corpus((Document("a.md", TEXT),), ())
    start = TEXT.index(QUOTE)
    question = Question(
        "q1", "swept daily sweeper keeps logs", "user", "a.md", start, start + len(QUOTE), QUOTE, "held-out"
    )
    project = open_project(ProjectOptions(tmp_path))
    texts = {"a.md": TEXT}
    (tmp_path / "configs").mkdir()
    return Evaluator(project, corpus, [question], Settings(k=1, depth=50), token_map(texts), tmp_path)


@pytest.mark.parametrize(
    ("retriever", "holds"),
    [
        ("parent_child:child=sentence,child_size=6", False),
        ("parent_child:child=recursive,child_size=200", True),
    ],
)
def test_child_holds_and_base_rank_for_parent_child(retriever: str, holds: bool, tmp_path: Path) -> None:
    built = evaluator(tmp_path)
    spec = PipelineSpec("paragraph:size=200", "fake", retriever, "none")
    result = built.evaluate(spec).results["q1"]
    prober = Prober(built, spec, [])
    question = built.questions[0]
    facts = prober.facts(question, result, frozenset())
    assert facts.base == "dense" and facts.base_rank == 1 and facts.child_holds is holds


def test_a_wrapper_s_base_rank_is_none_for_a_plain_retriever(tmp_path: Path) -> None:
    built = evaluator(tmp_path)
    spec = PipelineSpec("paragraph:size=200", "fake", "dense", "none")
    facts = Prober(built, spec, []).facts(built.questions[0], built.evaluate(spec).results["q1"], frozenset())
    assert facts.base == "" and facts.base_rank is None and facts.child_holds is None


def test_child_split_is_the_cause_when_the_wrapper_lost_it(tmp_path: Path) -> None:
    from dataclasses import replace

    built = evaluator(tmp_path)
    spec = PipelineSpec("paragraph:size=200", "fake", "parent_child:child=sentence,child_size=6", "none")
    facts = Prober(built, spec, []).facts(built.questions[0], built.evaluate(spec).results["q1"], frozenset())
    lost = replace(facts, retrieved=(), final=())  # the wrapper did not return the chunk
    assert cause(lost)[0] == "retriever.child_split"
    held = replace(lost, child_holds=True)  # a child holds the quote: still the child search's loss
    assert cause(held)[0] == "retriever.child_split" and "one child holds the whole quote" in cause(held)[1]
    unfound = replace(lost, base_rank=None)  # near miss: whole chunks do not find it either
    assert cause(unfound)[0] != "retriever.child_split"
