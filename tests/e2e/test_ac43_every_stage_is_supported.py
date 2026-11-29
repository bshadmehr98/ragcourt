"""Guarantees 43 and 44: every listed stage is supported; "tested against" is what was run (change 0007)."""

import json
from pathlib import Path

from ragcourt import stages
from ragcourt.core.levels import level
from ragcourt.flows.levels import stage_levels
from ragcourt.io.catalog import catalog_entries, record_smoke_run, smoke_runs
from ragcourt.io.stages_output import claim, markdown_table
from ragcourt.types.catalog import Entry
from tests.conftest import Run
from tests.contract import test_every_stage

ROOT = Path(__file__).resolve().parents[2]
BUILT_IN = Path(stages.__file__).parent


def built_ins() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()
    for kind in ("chunker", "embedder", "retriever", "reranker"):
        for name in stages.names(kind):
            if Path(stages.find(kind, name).file).is_relative_to(BUILT_IN):
                found.add((kind, name))
    return found


def test_ac43_every_built_in_has_a_row_and_every_row_a_stage() -> None:
    listed = {(entry.kind, entry.name) for entry in catalog_entries() if entry.kind != "model"}
    assert listed == built_ins()
    tested = {(entry.kind, entry.name) for entry in test_every_stage.ENTRIES}
    assert tested == listed  # each passes its kind's contract test, parametrised from the same list


def test_ac43_docs_hold_every_row_with_its_tier_licence_and_level() -> None:
    page = (ROOT / "docs" / "stages.md").read_text()
    assert markdown_table(stage_levels()) in page, "regenerate it: ragcourt stages --markdown"


def test_ac44_the_readme_claims_what_ragcourt_stages_prints(run: Run, project: Path) -> None:
    code, out, _ = run("stages")
    expected = claim(stage_levels())
    assert code == 0 and expected in out
    readme = " ".join((ROOT / "README.md").read_text().split())
    assert expected in readme
    for entry in catalog_entries():  # no sentence names a stage as better
        for sentence in readme.split(". "):
            if f"`{entry.name}`" in sentence and entry.kind != "retriever":
                assert " better " not in sentence and "the best " not in sentence, sentence


def test_ac44_smoke_tested_means_a_passing_run_inside_the_extra_s_bounds(tmp_path: Path) -> None:
    record = tmp_path / "smoke.jsonl"
    entry = Entry("chunker", "chonkie.token", "1", "-", "MIT", "chonkie", "chonkie")
    base = {"kind": "chunker", "name": "chonkie.token", "commit": "abc", "machine": "m", "seconds": 1.0}
    record_smoke_run(
        {**base, "date": "2026-12-01", "version": "0.9", "device": "gpu", "passed": True}, record
    )
    record_smoke_run(
        {**base, "date": "2026-12-02", "version": "1.7", "device": "cpu", "passed": False}, record
    )
    runs = smoke_runs(record)
    assert level(entry, runs, set(), "1.0") == "supported"  # older than the bound, or failed
    record_smoke_run(
        {**base, "date": "2026-12-03", "version": "1.10.0", "device": "cpu", "passed": True}, record
    )
    record_smoke_run(
        {**base, "date": "2026-12-01", "version": "1.7", "device": "gpu", "passed": True}, record
    )
    record.write_text(record.read_text() + "{torn\n")
    runs = smoke_runs(record)
    assert level(entry, runs, set(), "1.0") == "smoke-tested 2026-12-03 (cpu, gpu)"
    assert level(entry, runs, {("chunker", "chonkie.token")}, "1.0").startswith("measured")
    assert all("score" not in json.loads(line) for line in record.read_text().splitlines()[:4])
