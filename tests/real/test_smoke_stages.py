"""Smoke runs: every catalogued stage and model, run once for real (marker ``real_model``; change 0007).

For each entry of ``stages/catalog.toml``: a ``rank --quick`` on the bundled corpus that includes it must
finish and evaluate it (chunking finds every chunk in the source, embeddings and scores have their shape,
or the run stops). Each run, passed or failed, is appended to ``src/ragcourt/stages/smoke_runs.jsonl``
with the date, the commit, the library version or model digest, the machine, the device and the wall
time; it holds no score. ``ragcourt stages`` reads it for the levels.

Run on the owner's machine twice (owner, 2026-11-29): once as it is, ``RAGCOURT_TEST_DEVICE=gpu``, and
once with the GPU hidden from Ollama and torch (``CUDA_VISIBLE_DEVICES=`` for both), with
``RAGCOURT_TEST_DEVICE=cpu``. In-process models are downloaded only with ``RAGCOURT_TEST_ALLOW_DOWNLOAD=1``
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
        chosen["--rerankers"] = f"llm:model={entry.name}"
    else:
        chosen[FLAGS[entry.stage.split(" ", maxsplit=1)[0]]] = entry.name
    return list(itertools.chain.from_iterable(chosen.items()))


def version_of(entry: Entry, models: set[str]) -> str:
    """The library's version, the Ollama model's digest, or ragcourt's commit for a native stage."""
    if entry.library:
        try:
            return version(entry.library)
        except PackageNotFoundError:
            return "not installed"
    if entry.kind == "model" and entry.name in models:
        with urllib.request.urlopen(f"{OLLAMA}/api/tags", timeout=5) as reply:  # noqa: S310
            listed = json.loads(reply.read())["models"]
        digests = [item["digest"] for item in listed if item["name"].removesuffix(":latest") == entry.name]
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
    in_ollama = entry.kind != "model" or not entry.stage.endswith("ollama") or entry.name in models
    checks = [
        (not models, f"Ollama does not answer at {OLLAMA}"),
        (CHAT not in models or EMBED not in models, f"needs {CHAT} and {EMBED} in Ollama"),
        (bool(module) and find_spec(module or "") is None, f"the {entry.extra} extra is not installed"),
        ((entry.kind, entry.name) in NEEDS_AN_ENDPOINT, "needs an endpoint of your own to smoke-test"),
        (bool(model) and not ALLOW_DOWNLOAD and not on_machine(model), f"{model} is not on this machine"),
        (not in_ollama, f"{entry.name} is not in Ollama (ollama pull it)"),
    ]
    return next((reason for failed, reason in checks if failed), None)


@pytest.mark.parametrize("entry", catalog_entries(), ids=lambda entry: f"{entry.kind}:{entry.name}")
def test_the_stage_runs_for_real(
    entry: Entry, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    if not DEVICE:
        pytest.skip("set RAGCOURT_TEST_DEVICE to gpu or cpu, so the record says where it ran")
    models = installed()
    reason = skip_reason(entry, models)
    if reason:
        pytest.skip(reason)
    monkeypatch.chdir(tmp_path)
    (tmp_path / "ragcourt.toml").write_text(
        f'ollama_url = "{OLLAMA}"\n[models]\nwriter = "{CHAT}"\njudge = "{CHAT}"\nreranker = "{CHAT}"\n'
    )
    started = time.monotonic()
    code = main(["rank", str(corpus_path()), "--quick", "--yes", *flags(entry)])
    seconds = round(time.monotonic() - started, 1)
    out = capsys.readouterr().out
    passed = code == 0 and entry.name.split(":", maxsplit=1)[0] in out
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
