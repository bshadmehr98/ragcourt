"""In-process models: named in the plan, and downloaded only after the user's yes (§10.3, §11.3, 0007).

A stage that takes ``allow_download`` runs a model in-process (sentence-transformers and the libraries
like it). Before anything runs, every such model of the run is listed with where it comes from and its
size (or "size unknown"); a model not yet on the machine is downloaded from huggingface.co only after the
user agrees, and a model that needs ``trust_remote_code`` is refused there and then.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ragcourt import stages
from ragcourt.core.search import Candidates
from ragcourt.errors import ConfigError
from ragcourt.io.ask import confirm
from ragcourt.io.client import ENDPOINT_PREFIX
from ragcourt.io.project import Project
from ragcourt.stages.local_models import HUB_HOST, on_machine, refuse_remote_code, size_text
from ragcourt.stages.specs import default_of, offered, parse_spec


@dataclass(frozen=True)
class LocalModel:
    """One in-process model of the run: the stage that runs it, its hub id, and whether it is here."""

    stage: str
    model: str
    on_machine: bool
    size: str


def local_models(candidates: Candidates) -> list[LocalModel]:
    """Every in-process model the candidates name, once each, in the order of the search's steps."""
    named = [("embedder", name) for name in candidates.embedders if _is_stage("embedder", name)]
    named += [("chunker", name) for name in candidates.chunkers]
    named += [("retriever", name) for name in candidates.retrievers]
    named += [("reranker", name) for name in candidates.rerankers]
    found: dict[str, LocalModel] = {}
    for kind, text in named:
        spec = parse_spec(text)
        function = stages.find(kind, spec.name).function
        if not offered(function, {"allow_download": True}):
            continue
        model = str(spec.kwargs().get("model", default_of(function, "model") or ""))
        if model and model not in found:
            refuse_remote_code(model)
            found[model] = LocalModel(f"{kind} {spec.name}", model, on_machine(model), size_text(model))
    return list(found.values())


def _is_stage(kind: str, name: str) -> bool:
    """True for a stage spec; an Ollama model or an endpoint model is not one."""
    if name.startswith(ENDPOINT_PREFIX):
        return False
    return name.split(":", maxsplit=1)[0] in stages.names(kind)


def agree_to_downloads(project: Project, models: list[LocalModel], *, yes: bool) -> Project:
    """The project allowed to download the missing models after a yes; refused, nothing is run."""
    missing = [item.model for item in models if not item.on_machine]
    if not missing:
        return project
    if not confirm(f"Download {', '.join(missing)} from {HUB_HOST}?", yes=yes):
        raise ConfigError(
            f"Not downloaded: {', '.join(missing)}; nothing was run. Answer yes (or pass --yes) to download "
            "them, or leave their stages out of the candidates."
        )
    return replace(project, allow_downloads=True)
