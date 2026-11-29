"""What ragcourt gives a stage that asks for it (design §7.1, change 0007).

A stage declares what it needs as parameters (``stages/specs.py``, ``INJECTED``): the one client (with
chat replies kept, ``io/chat_cache.py``), its prompt (``<kind>.<name>.txt``, which ``prompts show``
lists; given only when that file exists), the run's seed (to a reranker, D-064), an ``embed`` function
through the embedding cache, consent to download its in-process model, and ``keep_rewrite`` to note a
rewritten question. A stage that calls a chat model and names none gets the role's model: the
reranker's for a reranker, the writer's for the others; the plan names it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from ragcourt import stages
from ragcourt.io.project import Project
from ragcourt.io.prompts import load_prompt, prompt_names
from ragcourt.stages.specs import StageSpec, offered
from ragcourt.types import ModelClient, Vector

Embed = Callable[[list[str]], list[Vector]]
Note = Callable[[str, list[str]], None]


@dataclass(frozen=True)
class Given:
    """What a run can give its stages."""

    client: ModelClient
    embed: Embed | None = None
    keep_rewrite: Note | None = None


def chat_model(project: Project, kind: str, function: object) -> str | None:
    """The chat model a stage gets when its spec names none, or None when it calls no chat model."""
    if len(offered(function, {"model": None, "client": None})) < 2:
        return None
    role = "reranker" if kind == "reranker" else "writer"
    return project.role(role).models[0]


def stage_inputs(project: Project, kind: str, spec: StageSpec, given: Given) -> dict[str, object]:
    """The keyword arguments ragcourt adds to the spec's own for this stage."""
    function = stages.find(kind, spec.name).function
    prompt_name = f"{kind}.{spec.name}"
    prompt = (
        load_prompt(prompt_name, project.config.prompts_dir).text if prompt_name in prompt_names() else ""
    )
    offers: dict[str, object] = {
        "client": given.client,
        "embed": given.embed,
        "allow_download": project.allow_downloads,
        "keep_rewrite": given.keep_rewrite,
    }
    if prompt:  # a stage of your own may take a prompt of its own (D-064)
        offers["prompt"] = prompt
    if kind == "reranker":  # the run's seed, for a reranker that samples (D-064)
        offers["seed"] = project.config.seed
    inputs = offered(function, offers)
    model = chat_model(project, kind, function)
    if model is not None and "model" not in spec.kwargs():
        inputs["model"] = model
    return inputs
