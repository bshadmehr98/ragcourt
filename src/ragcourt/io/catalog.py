"""Reading what is known about the built-in stages: the catalog, the smoke record, the demo (change 0007).

``stages/catalog.toml`` gives each stage's tier, needs and licence, and the models named for them;
``stages/smoke_runs.jsonl`` holds one line per smoke run (written by ``tests/real/test_smoke_stages.py``);
the demo's recording says which stages a recorded run ranked. The extras' lower bounds come from the
installed package's own metadata, so a smoke run older than an extra's bound no longer counts.
"""

from __future__ import annotations

import json
import re
import tomllib
from importlib.metadata import PackageNotFoundError, requires
from pathlib import Path
from typing import Any, cast

from ragcourt import stages
from ragcourt.types.catalog import Entry, SmokeRun

STAGES_FOLDER = Path(stages.__file__).parent
CATALOG = STAGES_FOLDER / "catalog.toml"
SMOKE_RUNS = STAGES_FOLDER / "smoke_runs.jsonl"
DEMO_RESULTS = STAGES_FOLDER.parent / "demo" / "results.json"
BOUND = re.compile(r"^([A-Za-z0-9_.\-]+)\s*>=\s*([0-9][^,;\s]*).*extra\s*==\s*['\"]([a-z0-9_\-]+)['\"]")
KIND_ORDER = ("chunker", "embedder", "retriever", "reranker", "model")


def catalog_entries(path: Path = CATALOG) -> list[Entry]:
    """Every stage and model of the catalog, stages first."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    entries = [_stage(row) for row in cast(list[dict[str, Any]], data.get("stage", []))]
    for row in cast(list[dict[str, Any]], data.get("model", [])):
        needs = f"{row['stage']}; download {row['download']}"
        name, tier, licence = str(row["name"]), str(row["tier"]), str(row["licence"])
        entries.append(Entry("model", name, tier, needs, licence, stage=str(row["stage"])))
    return entries


def _stage(row: dict[str, Any]) -> Entry:
    return Entry(
        str(row["kind"]),
        str(row["name"]),
        str(row["tier"]),
        str(row["needs"]),
        str(row["licence"]),
        str(row.get("extra", "")),
        str(row.get("library", "")),
    )


def smoke_runs(path: Path = SMOKE_RUNS) -> list[SmokeRun]:
    """The smoke record, one run per line (an unreadable line is skipped: the record only adds)."""
    if not path.is_file():
        return []
    runs: list[SmokeRun] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            row = json.loads(line)
            runs.append(
                SmokeRun(row["kind"], row["name"], row["date"], row["version"], row["device"], row["passed"])
            )
        except (json.JSONDecodeError, KeyError, TypeError):
            continue
    return runs


def record_smoke_run(row: dict[str, object], path: Path = SMOKE_RUNS) -> None:
    """Append one smoke run to the record: kind, name, date, commit, version, machine, device, seconds,
    passed. It holds no score (change 0007)."""
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, sort_keys=True) + "\n")


def demo_measured(path: Path = DEMO_RESULTS) -> set[tuple[str, str]]:
    """The stages and models the demo's recorded run ranked, from its boards' labels."""
    data = json.loads(path.read_text(encoding="utf-8"))
    measured: set[tuple[str, str]] = set()
    for step in data.get("steps", []):
        for label in step["evaluated"]:
            measured |= _label_stages(label)
    if ("reranker", "llm") in measured:  # only the reranker role's chat model was ranked, as the llm stage
        for role in data.get("plan", {}).get("roles", []):
            if role["role"] == "reranker":
                measured |= {("model", model) for model in role["models"]}
    return measured


def _label_stages(label: str) -> set[tuple[str, str]]:
    chunker, embedder, retriever, reranker = label.split(" | ")
    found = {
        ("chunker", chunker.split(":", maxsplit=1)[0]),
        ("retriever", retriever.split(":", maxsplit=1)[0]),
        ("reranker", reranker.split(":", maxsplit=1)[0]),
    }
    if embedder != "-":
        found |= {("embedder", "ollama"), ("model", embedder)}
    return found


def extra_bounds() -> dict[str, str]:
    """Each library's lower bound in ragcourt's extras, from the installed metadata (``chonkie>=1.0``)."""
    try:
        lines = requires("ragcourt") or []
    except PackageNotFoundError:
        return {}
    bounds: dict[str, str] = {}
    for line in lines:
        match = BOUND.match(line)
        if match:
            bounds[match.group(1)] = match.group(2)
    return bounds
