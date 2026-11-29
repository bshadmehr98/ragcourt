"""Levels from what was run: the smoke record, the demo, the extras' bounds (change 0007, AC 44)."""

import json
from pathlib import Path

from ragcourt.core.levels import level, version_key
from ragcourt.io.catalog import demo_measured, extra_bounds, record_smoke_run, smoke_runs
from ragcourt.types.catalog import Entry

ENTRY = Entry("chunker", "chonkie.token", "1", "-", "MIT", "chonkie", "chonkie")
BASE = {"kind": "chunker", "name": "chonkie.token", "commit": "abc", "machine": "m", "seconds": 1.0}


def test_smoke_tested_means_a_passing_run_inside_the_extra_s_bounds(tmp_path: Path) -> None:
    record = tmp_path / "smoke.jsonl"
    record_smoke_run(
        {**BASE, "date": "2026-12-01", "version": "0.9", "device": "gpu", "passed": True}, record
    )
    record_smoke_run(
        {**BASE, "date": "2026-12-02", "version": "1.7", "device": "cpu", "passed": False}, record
    )
    assert level(ENTRY, smoke_runs(record), set(), "1.0") == "supported"  # older than the bound, or failed
    record_smoke_run(
        {**BASE, "date": "2026-12-03", "version": "1.10.0", "device": "cpu", "passed": True}, record
    )
    record_smoke_run(
        {**BASE, "date": "2026-12-01", "version": "1.7", "device": "gpu", "passed": True}, record
    )
    record.write_text(record.read_text() + "{torn\n")
    runs = smoke_runs(record)
    assert len(runs) == 4  # the torn line is skipped
    assert level(ENTRY, runs, set(), "1.0") == "smoke-tested 2026-12-03 (cpu, gpu)"
    assert level(ENTRY, runs, {("chunker", "chonkie.token")}, "1.0").startswith("measured")
    assert version_key("1.10.0") > version_key("1.9") and version_key("2.0+cu130") == (2, 0)
    assert smoke_runs(tmp_path / "missing.jsonl") == []


def test_the_record_holds_no_score(tmp_path: Path) -> None:
    record = tmp_path / "smoke.jsonl"
    record_smoke_run(
        {**BASE, "date": "2026-12-01", "version": "1.7", "device": "gpu", "passed": True}, record
    )
    keys = set(json.loads(record.read_text()))
    assert keys == {"kind", "name", "commit", "machine", "seconds", "date", "version", "device", "passed"}


def test_the_extras_bounds_come_from_the_installed_metadata() -> None:
    bounds = extra_bounds()
    assert bounds["chonkie"] == "1.0" and bounds["sentence-transformers"] == "5.0"
    assert bounds["llama-index-core"] == "0.12" and "ragcourt" not in bounds  # only libraries of extras


def test_the_demo_measured_its_stages_and_only_the_reranker_s_chat_model(tmp_path: Path) -> None:
    measured = demo_measured()
    assert ("chunker", "recursive") in measured and ("model", "nomic-embed-text") in measured
    assert ("model", "gemma4") in measured  # it ran the llm reranker
    results = {
        "steps": [{"evaluated": ["fixed:size=60 | e1 | dense | none"]}],
        "plan": {"roles": [{"role": "writer", "models": ["w"]}, {"role": "reranker", "models": ["r"]}]},
    }
    path = tmp_path / "results.json"
    path.write_text(json.dumps(results))
    assert demo_measured(path) == {
        ("chunker", "fixed"),
        ("retriever", "dense"),
        ("reranker", "none"),
        ("embedder", "ollama"),
        ("model", "e1"),
    }  # no llm reranker was evaluated: neither the writer's nor the reranker's model was ranked


def test_a_requirement_outside_an_extra_is_no_bound() -> None:
    from ragcourt.io.catalog import BOUND

    assert BOUND.match("chonkie>=1.0; extra == 'chonkie'") is not None
    assert BOUND.match("tiktoken>=0.7") is None and BOUND.match("pytest; extra == 'dev'") is None
