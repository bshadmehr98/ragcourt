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
from dataclasses import dataclass, replace

from ragcourt import stages
from ragcourt.core.search import Candidates
from ragcourt.io.project import Project
from ragcourt.io.prompts import load_prompt, prompt_names
from ragcourt.stages.specs import StageSpec, offered, parse_spec, takes
from ragcourt.text_units import estimate_tokens
from ragcourt.types import Corpus, ModelClient, Vector
from ragcourt.types.plan import ChatStage
from ragcourt.types.questions import Question
from ragcourt.types.results import QuestionResult

Embed = Callable[[list[str]], list[Vector]]
Note = Callable[[str, list[str]], None]


@dataclass(frozen=True)
class Given:
    """What a run can give its stages."""

    client: ModelClient
    embed: Embed | None = None
    keep_rewrite: Note | None = None
    note_unreadable: Callable[[], None] | None = None


def chat_model(project: Project, kind: str, function: object) -> str | None:
    """The chat model a stage gets when its spec names none, or None when it calls no chat model."""
    if not takes(function, "model", "client"):
        return None
    role = "reranker" if kind == "reranker" else "writer"
    return project.role(role).models[0]


WINDOW_TOKENS = 2000  # the window llm_boundaries shows its model by default
SHOWN = {
    "chunker": "the document's sentences, numbered, a window at a time; it returns where chunks start",
    "retriever": "the question only (never a quote or a document); it returns what to search",
    "reranker": "the question and the top candidates; it returns their order",
}


def chat_stages(project: Project, named: dict[str, tuple[str, ...]]) -> list[ChatStage]:
    """Each candidate that calls a chat model: its spec, model, prompt and what it is shown."""
    rows: list[ChatStage] = []
    for kind, specs in named.items():
        for text in specs:
            spec = parse_spec(text)
            model = chat_model(project, kind, stages.find(kind, spec.name).function)
            if model is not None:
                chosen = str(spec.kwargs().get("model", model))
                rows.append(ChatStage(kind, text, chosen, f"{kind}.{spec.name}", SHOWN[kind]))
    return rows


def stage_inputs(project: Project, kind: str, spec: StageSpec, given: Given) -> dict[str, object]:
    """The keyword arguments ragcourt adds to the spec's own for this stage."""
    function = stages.find(kind, spec.name).function
    bundled = prompt_names()
    prompt_name = f"{kind}.{spec.name}"
    if kind == "reranker" and prompt_name not in bundled:
        prompt_name = "reranker.llm"  # a reranker of your own that takes a prompt is given the llm one
    prompt = load_prompt(prompt_name, project.config.prompts_dir).text if prompt_name in bundled else ""
    offers: dict[str, object] = {
        "client": given.client,
        "embed": given.embed,
        "allow_download": project.allow_downloads,
        "keep_rewrite": given.keep_rewrite,
        "note_unreadable": given.note_unreadable,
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


def chat_work(project: Project, corpus: Corpus, candidates: Candidates) -> tuple[int, int]:
    """Retrievers that rewrite each question, and the document windows chunkers show a chat model
    (a window is about ``WINDOW_TOKENS`` reference tokens), for the estimate."""
    named = {"chunker": candidates.chunkers, "retriever": candidates.retrievers}
    rows = chat_stages(project, named)
    rewriting = sum(1 for row in rows if row.kind == "retriever")
    tokens = sum(estimate_tokens(document.text) for document in corpus.documents)
    per_chunker = tokens // WINDOW_TOKENS + len(corpus.documents)
    windows = sum(1 for row in rows if row.kind == "chunker") * per_chunker
    return rewriting, windows


def with_rewrites(
    results: dict[str, QuestionResult], questions: list[Question], rewrites: dict[str, list[str]]
) -> dict[str, QuestionResult]:
    """Each question's result with what a rewriting retriever searched in its place, if any."""
    texts = {question.id: question.question for question in questions}
    return {
        key: replace(result, rewrites=tuple(rewrites.get(texts.get(key, ""), ())))
        for key, result in results.items()
    }
