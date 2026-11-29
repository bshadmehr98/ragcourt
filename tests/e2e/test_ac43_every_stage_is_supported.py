"""Guarantees 43 and 44: every listed stage is supported; "tested against" is what was run (change 0007).

Through the command line: `ragcourt stages` is what docs/stages.md and the README hold. How a level is
computed is tested in tests/unit/test_levels.py.
"""

import re
from pathlib import Path

from ragcourt import stages
from ragcourt.io.catalog import catalog_entries
from tests.conftest import Run
from tests.contract import test_every_stage

ROOT = Path(__file__).resolve().parents[2]
BUILT_IN = Path(stages.__file__).parent
STAGE_KINDS = ("chunker", "embedder", "retriever", "reranker")
COMPARATIVES = re.compile(r"\b(better|best|beats?|outperforms?|more accurate|wins?)\b", re.IGNORECASE)


def built_ins() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for kind in STAGE_KINDS:
        for name in stages.names(kind):
            if Path(stages.find(kind, name).file).is_relative_to(BUILT_IN):
                found.add((kind, name))
    return found


def test_ac43_every_built_in_has_a_row_and_every_row_a_stage() -> None:
    listed = {(entry.kind, entry.name) for entry in catalog_entries() if entry.kind != "model"}
    assert listed == built_ins()
    tested = {(entry.kind, entry.name) for entry in test_every_stage.ENTRIES}
    assert tested == listed  # each passes its kind's contract test, parametrised from the same list


def test_ac43_the_docs_hold_the_table_ragcourt_stages_prints(run: Run, project: Path) -> None:
    code, table, _ = run("stages", "--markdown")
    assert code == 0 and table.count("\n|") >= len(catalog_entries())
    page = (ROOT / "docs" / "stages.md").read_text()
    assert table.strip() in page, "regenerate it: ragcourt stages --markdown"


def test_ac44_the_readme_claims_what_ragcourt_stages_prints(run: Run, project: Path) -> None:
    code, out, _ = run("stages")
    claim = next(line for line in out.splitlines() if line.startswith("ragcourt supports "))
    readme = " ".join((ROOT / "README.md").read_text().split())
    assert code == 0 and claim in readme
    assert "every stage is contract-tested in the default suite" in claim


def test_ac44_no_sentence_names_a_stage_as_better() -> None:
    readme = " ".join((ROOT / "README.md").read_text().split())
    names = {entry.name for entry in catalog_entries()}
    for sentence in re.split(r"(?<=[.!?])\s", readme):
        named = [name for name in names if f"`{name}`" in sentence]
        if named and COMPARATIVES.search(sentence):
            raise AssertionError(f"names {named} beside a comparison: {sentence}")


def test_ac43_one_kind_and_your_own_stages(run: Run, project: Path) -> None:
    code, out, _ = run("stages", "--kind", "retriever")
    rows = [
        line.split()[0] for line in out.splitlines()[2:] if line.strip() and not line.startswith("Levels")
    ]
    assert code == 0 and set(rows[: len(built_ins())]) <= {"retriever", "Levels:"}
    assert "mmr" in out and "chunker " not in out
    (project / "ragcourt_stages").mkdir()
    (project / "ragcourt_stages" / "mine.py").write_text(
        "from ragcourt.stages import chunker\n\n\n@chunker('by_line')\ndef by_line(text: str) -> list[str]:\n"
        "    return text.splitlines()\n"
    )
    code, out, _ = run("stages")
    assert code == 0 and "Your own stages:" in out and "by_line" in out and "mine.py" in out
