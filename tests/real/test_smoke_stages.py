"""Smoke runs: every catalogued stage and model, run once for real (marker ``real_model``; change 0007).

For each entry of ``stages/catalog.toml``: a ``rank --quick`` on the bundled corpus that includes it must
finish and evaluate it (chunking finds every chunk in the source, embeddings and scores have their shape,
or the run stops). Each run, passed or failed, is appended to ``src/ragcourt/stages/smoke_runs.jsonl``
with the date, the commit, the library version or model digest, the machine, the device and the wall
time; it holds no score. ``ragcourt stages`` reads it for the levels.

Run on the owner's machine twice (owner, 2026-11-29): once as it is, ``RAGCOURT_TEST_DEVICE=gpu``, and
once with the GPU hidden from Ollama and torch (``CUDA_VISIBLE_DEVICES=`` for both), with
``RAGCOURT_TEST_DEVICE=cpu``. Ollama has no switch per request that ragcourt sends, so for the CPU run
each Ollama model is named through ``RAGCOURT_TEST_OLLAMA_ALIAS`` (``rc-{name}-cpu``: aliases created with
``PARAMETER num_gpu 0``, the same weights kept off the GPU; ``nvidia-smi`` shows it idle). All entries share
one project folder, so the quick look's questions are written once. In-process models are downloaded only with ``RAGCOURT_TEST_ALLOW_DOWNLOAD=1``
(that is the yes); otherwise a model not on the machine is skipped. Set ``RAGCOURT_TEST_MACHINE`` to a
short description of the machine (no host name).
"""

import datetime
import itertools
import json
import os
import subprocess
import time
import urllib.request
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
from pathlib import Path

import pytest

from ragcourt.cli import main
from ragcourt.io.catalog import catalog_entries, record_smoke_run
from ragcourt.stages.local_models import on_machine
from ragcourt.testing import corpus_path
from ragcourt.types.catalog import Entry

pytestmark = [pytest.mark.real_model, pytest.mark.slow]
OLLAMA = os.environ.get("RAGCOURT_TEST_BASE_URL", "http://localhost:11434")
CHAT = os.environ.get("RAGCOURT_TEST_CHAT_MODEL", "gemma4")
EMBED = os.environ.get("RAGCOURT_TEST_EMBED_MODEL", "nomic-embed-text")
DEVICE = os.environ.get("RAGCOURT_TEST_DEVICE", "")
MACHINE = os.environ.get("RAGCOURT_TEST_MACHINE", "not described")
ALLOW_DOWNLOAD = os.environ.get("RAGCOURT_TEST_ALLOW_DOWNLOAD") == "1"
ALIAS = os.environ.get("RAGCOURT_TEST_OLLAMA_ALIAS", "{name}")
ROOT = Path(__file__).resolve().parents[2]
EXTRA_MODULES = {
    "chonkie": "chonkie",
    "langchain": "langchain_text_splitters",
    "local": "sentence_transformers",
    "llamaindex": "llama_index",
    "colbert": "pylate",
}
FLAGS = {
    "chunker": "--chunkers",
    "embedder": "--embedders",
    "retriever": "--retrievers",
    "reranker": "--rerankers",
}
NEEDS_AN_ENDPOINT = {("embedder", "endpoint"), ("reranker", "endpoint")}


def installed() -> set[str]:
    try:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as reply:  # noqa: S310 (a local test server)
            names = [model["name"] for model in json.loads(reply.read())["models"]]
    except OSError:
        return set()
    return {name.removesuffix(":latest") for name in names}


def ollama_name(name: str) -> str:
    """The Ollama model to call for ``name``: itself, or its CPU-only alias in the CPU run."""
    return ALIAS.format(name=name.replace(":", "-")) if ALIAS != "{name}" else name


def runs_in_ollama(entry: Entry) -> bool:
    """True for a model that Ollama runs: an embedding model, or a chat model for the llm reranker."""
    return entry.kind == "model" and (
        entry.stage.endswith("ollama") or entry.stage.startswith("reranker llm")
    )


def subject(entry: Entry) -> str:
    """What the quick look names for this entry: its spec, or the Ollama model (aliased) it stands for."""
    return ollama_name(entry.name) if runs_in_ollama(entry) else entry.name


def flags(entry: Entry) -> list[str]:
    """The flags of a quick look that includes this entry, the rest kept small and model-free."""
    chosen = {
        "--embedders": EMBED,
        "--chunkers": "recursive:size=256,overlap=32",
        "--retrievers": "dense",
        "--rerankers": "none",
    }
    if entry.kind != "model":
        chosen[FLAGS[entry.kind]] = (
            EMBED if (entry.kind, entry.name) == ("embedder", "ollama") else entry.name
        )
    elif entry.stage.startswith("reranker llm"):  # a chat model: the llm reranker runs it
        chosen["--rerankers"] = f"llm:model={subject(entry)}"
    else:
        chosen[FLAGS[entry.stage.split(" ", maxsplit=1)[0]]] = subject(entry)
    return list(itertools.chain.from_iterable(chosen.items()))


def version_of(entry: Entry, models: set[str]) -> str:
    """The library's version, the Ollama model's digest, or ragcourt's commit for a native stage."""
    if entry.library:
        try:
            return version(entry.library)
        except PackageNotFoundError:
            return "not installed"
    if entry.kind == "model" and subject(entry) in models:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as reply:  # noqa: S310
            listed = json.loads(reply.read())["models"]
        named = [item for item in listed if item["name"].removesuffix(":latest") == subject(entry)]
        digests = [item["digest"] for item in named]
        return digests[0][:12] if digests else "unknown"
    return f"ragcourt {commit()}"


def commit() -> str:
    found = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=False
    )
    return found.stdout.strip() or "unknown"


def skip_reason(entry: Entry, models: set[str]) -> str | None:
    """Why this entry cannot be smoke-tested here, or None; a skip is never a pass."""
    module = EXTRA_MODULES.get(entry.extra)
    model = entry.name.partition("model=")[2]
    in_ollama = not runs_in_ollama(entry) or subject(entry) in models
    checks = [
        (not models, f"Ollama does not answer at {OLLAMA}"),
        (CHAT not in models or EMBED not in models, f"needs {CHAT} and {EMBED} in Ollama"),
        (bool(module) and find_spec(module or "") is None, f"the {entry.extra} extra is not installed"),
        ((entry.kind, entry.name) in NEEDS_AN_ENDPOINT, "needs an endpoint of your own to smoke-test"),
        (bool(model) and not ALLOW_DOWNLOAD and not on_machine(model), f"{model} is not on this machine"),
        (not in_ollama, f"{entry.name} is not in Ollama (ollama pull it)"),
    ]
    return next((reason for failed, reason in checks if failed), None)


@pytest.fixture(scope="module")
def shared(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One project for every entry, so the questions are written once and the cache is shared."""
    folder = tmp_path_factory.mktemp("smoke")
    (folder / "ragcourt.toml").write_text(
        f'ollama_url = "{OLLAMA}"\n[models]\nwriter = "{CHAT}"\njudge = "{CHAT}"\nreranker = "{CHAT}"\n'
    )
    return folder


def evaluated(project: Path) -> set[str]:
    """Every pipeline the latest run evaluated."""
    runs = sorted((project / ".ragcourt" / "runs").glob("*/results.json"))
    if not runs:
        return set()
    labels: set[str] = set()
    for step in json.loads(runs[-1].read_text())["steps"]:
        labels |= set(step["evaluated"])
    return labels


@pytest.mark.parametrize("entry", catalog_entries(), ids=lambda entry: f"{entry.kind}:{entry.name}")
def test_the_stage_runs_for_real(
    entry: Entry, shared: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    if not DEVICE:
        pytest.skip("set RAGCOURT_TEST_DEVICE to gpu or cpu, so the record says where it ran")
    models = installed()
    reason = skip_reason(entry, models)
    if reason:
        pytest.skip(reason)
    monkeypatch.chdir(shared)
    started = time.monotonic()
    code = main(["rank", str(corpus_path()), "--quick", "--yes", *flags(entry)])
    seconds = round(time.monotonic() - started, 1)
    out = capsys.readouterr().out
    named = subject(entry) if entry.kind == "model" else entry.name
    passed = code == 0 and any(named in label for label in evaluated(shared))
    record_smoke_run(
        {
            "kind": entry.kind,
            "name": entry.name,
            "date": datetime.datetime.now(tz=datetime.UTC).date().isoformat(),
            "commit": commit(),
            "version": version_of(entry, models),
            "machine": MACHINE,
            "device": DEVICE,
            "seconds": seconds,
            "passed": passed,
        }
    )
    assert passed, out[-2000:]
