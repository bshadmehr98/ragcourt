"""In-process models and files: named in the plan, fetched only after the user's yes (§10.3, §11.3, 0007).

A stage that takes ``allow_download`` runs a model in-process (sentence-transformers and the libraries
like it) or needs a file fetched (``langchain.token``'s tiktoken encoding). Before anything runs, every
such model or file of the run is listed with where it comes from and its size (or "size unknown"); one not
yet on the machine is fetched only after the user agrees, and a model that needs ``trust_remote_code`` is
refused there and then.
"""

from __future__ import annotations

from dataclasses import replace

from ragcourt import stages
from ragcourt.core.search import Candidates
from ragcourt.errors import ConfigError
from ragcourt.io.ask import confirm
from ragcourt.io.client import ENDPOINT_PREFIX
from ragcourt.io.project import Project
from ragcourt.stages.local_models import HUB_HOST, on_machine, refuse_remote_code, size_text
from ragcourt.stages.specs import StageSpec, default_of, parse_spec, takes
from ragcourt.stages.tiktoken_files import ENCODING_HOST, encoding_on_machine
from ragcourt.types.plan import LocalModel


def local_models(candidates: Candidates) -> list[LocalModel]:
    """Every file the candidates need on this machine, once each, in the order of the search's steps: the
    in-process model of a stage that takes ``allow_download``, the ``st`` model a ``semantic`` chunker
    names, and the tiktoken encoding of ``langchain.token``."""
    named = [("embedder", name) for name in candidates.embedders if _is_stage("embedder", name)]
    named += [("chunker", name) for name in candidates.chunkers]
    named += [("retriever", name) for name in candidates.retrievers]
    named += [("reranker", name) for name in candidates.rerankers]
    found: dict[str, LocalModel] = {}
    for kind, text in named:
        for item in _needed(kind, parse_spec(text)):
            found.setdefault(item.model, item)
    return list(found.values())


def _needed(kind: str, spec: StageSpec) -> list[LocalModel]:
    """What one stage needs on this machine."""
    function = stages.find(kind, spec.name).function
    given = spec.kwargs()
    if takes(function, "embed") and _is_stage("embedder", str(given.get("model", ""))):
        return _needed("embedder", parse_spec(str(given["model"])))  # semantic:model=st:model=NAME
    if not takes(function, "allow_download"):
        return []
    tokenizer = str(given.get("tokenizer", ""))
    if takes(function, "encoding") or tokenizer.startswith("tiktoken:"):
        encoding = str(
            given.get("encoding", default_of(function, "encoding") or tokenizer.removeprefix("tiktoken:"))
        )
        here = encoding_on_machine(encoding)
        stage = f"{kind} {spec.name}"
        return [LocalModel(stage, f"tiktoken {encoding}", here, "size unknown", ENCODING_HOST)]
    model = str(given.get("model", default_of(function, "model") or ""))
    if not model or model.startswith(ENDPOINT_PREFIX):  # an endpoint's model runs on its server
        return []
    refuse_remote_code(model)
    return [LocalModel(f"{kind} {spec.name}", model, on_machine(model), size_text(model), HUB_HOST)]


def _is_stage(kind: str, name: str) -> bool:
    """True for a stage spec; an Ollama model or an endpoint model is not one (the ``endpoint`` stage's
    own spec, ``endpoint:model=...,tokenizer=...``, is)."""
    if name.startswith(ENDPOINT_PREFIX):
        return kind == "embedder" and "=" in name
    return name.split(":", maxsplit=1)[0] in stages.names(kind)


def agree_to_downloads(project: Project, models: list[LocalModel], *, yes: bool) -> Project:
    """The project allowed to download the missing models after a yes; refused, nothing is run."""
    missing = [item.model for item in models if not item.on_machine]
    if not missing:
        return project
    hosts = ", ".join(sorted({item.host for item in models if not item.on_machine}))
    if not confirm(f"Download {', '.join(missing)} from {hosts}?", yes=yes):
        raise ConfigError(
            f"Not downloaded: {', '.join(missing)}; nothing was run. Answer yes (or pass --yes) to download "
            "them, or leave their stages out of the candidates."
        )
    return replace(project, allow_downloads=True)
