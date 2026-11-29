"""In-process models from the Hugging Face hub, shared by the stages of the ``local`` extra (§7.4, §11.3).

A model runs in-process only from files already on the machine, unless the user agreed in the plan to
download it from huggingface.co (only the model id is sent); ragcourt then passes ``allow_download=True``.
A model that needs ``trust_remote_code`` is refused: its own Python from the hub would run unshown
(AGENTS.md rule 7). A model is loaded once per process and kept, so a reranker called once per question
does not load it again (D-065).
"""

from __future__ import annotations

import functools
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ragcourt.errors import ConfigError

HUB_HOST = "huggingface.co"
# Download sizes in GB from the model cards (change 0007, 2026-11-29); any other model's is unknown.
KNOWN_SIZES_GB = {
    "sentence-transformers/all-MiniLM-L6-v2": 0.09,
    "cross-encoder/ms-marco-MiniLM-L6-v2": 0.09,
    "BAAI/bge-reranker-v2-m3": 2.3,
    "mixedbread-ai/mxbai-rerank-base-v1": 0.7,
    "mixedbread-ai/mxbai-rerank-large-v1": 1.7,
    "Alibaba-NLP/gte-reranker-modernbert-base": 0.6,
    "Alibaba-NLP/gte-modernbert-base": 0.6,
    "BAAI/bge-small-en-v1.5": 0.13,
    "BAAI/bge-base-en-v1.5": 0.44,
    "answerdotai/answerai-colbert-small-v1": 0.13,
}
# Hub models known to need their own code from the hub (trust_remote_code), refused before any download.
NEEDS_REMOTE_CODE = (
    "jinaai/jina-embeddings",
    "jinaai/jina-colbert",
    "nomic-ai/nomic-embed",
    "Snowflake/snowflake-arctic-embed-m-v2.0",  # its card loads it with trust_remote_code
)
REMOTE_CODE_REASON = (
    "it needs trust_remote_code: the model's own Python from the hub would run without being shown, which "
    "ragcourt refuses. Serve it yourself and name it through an endpoint, at your own risk"
)


# What makes "a download sends only the model id" true: no usage report, and no token from the user's
# Hugging Face login sent along. Read by huggingface_hub when it is imported, so set before that.
HUB_ENVIRONMENT = {"HF_HUB_DISABLE_TELEMETRY": "1", "HF_HUB_DISABLE_IMPLICIT_TOKEN": "1"}


def quiet_hub() -> None:
    """Turn off the hub's telemetry and implicit token, unless the user set them; called before a stage
    imports its library."""
    for name, value in HUB_ENVIRONMENT.items():
        os.environ.setdefault(name, value)


def hub_cache() -> Path:
    """Where the Hugging Face libraries keep downloaded models (their environment variables first)."""
    if os.environ.get("HF_HUB_CACHE"):
        return Path(os.environ["HF_HUB_CACHE"])
    if os.environ.get("HF_HOME"):
        return Path(os.environ["HF_HOME"]) / "hub"
    cache = Path(os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache")
    return cache / "huggingface" / "hub"


def on_machine(model: str) -> bool:
    """True when ``model`` is a local folder or was downloaded before (a snapshot in the hub cache)."""
    if Path(model).is_dir():
        return True
    snapshots = hub_cache() / f"models--{model.replace('/', '--')}" / "snapshots"
    return snapshots.is_dir() and any(snapshots.iterdir())


def size_text(model: str) -> str:
    """The download size from the model card, or "size unknown"."""
    size = KNOWN_SIZES_GB.get(model)
    return f"about {size:g} GB (model card)" if size is not None else "size unknown"


def refuse_remote_code(model: str) -> None:
    """Refuse a model known to need ``trust_remote_code``, with the reason."""
    if model.startswith(NEEDS_REMOTE_CODE):
        raise ConfigError(f"{model} is refused: {REMOTE_CODE_REASON}.")


def load(loader: Callable[..., Any], model: str, *, allow_download: bool) -> Any:
    """``loader(model, trust_remote_code=False, local_files_only=…)``: from the files on the machine, or
    downloaded when the user agreed; loaded once per process."""
    refuse_remote_code(model)
    quiet_hub()
    here = on_machine(model)
    if not allow_download and not here:
        raise ConfigError(
            f"{model} is not on this machine, and ragcourt downloads a model only after you agree: run "
            f"`ragcourt rank` and answer yes when the plan asks (it names {HUB_HOST} and the size)."
        )
    return _load_once(loader, model, local_only=here)


@functools.lru_cache(maxsize=4)
def _load_once(loader: Callable[..., Any], model: str, *, local_only: bool) -> Any:
    # A model on the machine is read from its files with no request at all, not even a check for updates.
    try:
        return loader(model, trust_remote_code=False, local_files_only=local_only)
    except ValueError as error:
        if "trust_remote_code" in str(error):
            raise ConfigError(f"{model} is refused: {REMOTE_CODE_REASON}.") from error
        raise
