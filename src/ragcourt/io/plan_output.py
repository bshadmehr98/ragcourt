"""The plan of a run, written for people before any model is called (design §10.3, D-030)."""

from __future__ import annotations

from typing import Any

from ragcourt.io.narration import ROLE_JOBS
from ragcourt.io.terminal import plural, section, table
from ragcourt.types.plan import ChatStage, LocalModel


def plan_text(plan: dict[str, Any], guess: Any) -> str:
    """The plan: each role, its model and where it came from, the steps and candidates, the estimate."""
    roles = [
        [role["role"], ", ".join(role["models"]), _source(role["source"]), *ROLE_JOBS[role["role"]]]
        for role in plan["roles"]
    ]
    steps = [["1. questions", _question_step(plan["questions"], guess.question_calls)], *_search_steps(plan)]
    if plan.get("pipeline"):
        steps.append([f"{len(steps) + 1}. your pipeline", _pipeline_step(plan["pipeline"], plan["settings"])])
    header = f"{plural(plan['documents'], 'document')}; metric {plan['metric']}; k = {plan['settings']['k']}."
    lines = [
        section("Plan"),
        header,
        "",
        table(["role", "model", "chosen by", "does", "is shown"], roles),
        "",
    ]
    lines.append(table(["step", "what"], steps))
    lines += _size_lines(plan, guess)
    if plan.get("pipeline"):
        lines += ["", pipeline_note(plan["pipeline"])]
    if plan.get("quick"):
        lines += ["", quick_note(plan["quick"])]
    return "\n".join(lines)


UNCOUNTED = "they call a model or need a file fetched only after your yes"


def _size_lines(plan: dict[str, Any], guess: Any) -> list[str]:
    """How long and how much: said as an upper bound only when every chunk count is known (change 0007)."""
    minutes = plural(max(1, round(guess.minutes)), "minute")
    counts = list(plan["chunks"].values())
    unknown = [name for name, count in plan["chunks"].items() if count is None]
    work = f"{guess.embed_texts} texts to embed and {guess.rerank_calls} reranking calls"
    if not unknown:
        lines = [f"\nAbout {minutes}, estimated from measured speeds (less with a warm cache)."]
        return lines if plan.get("no_search") else [*lines, f"Up to {work}. Local models cost nothing."]
    names = ", ".join(unknown)
    if len(unknown) == len(counts):
        return [
            f"\nAbout {minutes} for the steps that can be counted; the chunker step's time is unknown: no "
            f"chunk count is known before the run ({names}: {UNCOUNTED}).",
            f"At least {work}, a lower bound. Local models cost nothing.",
        ]
    return [
        f"\nAbout {minutes}, estimated: the chunk counts of {names} are not known before the run "
        f"({UNCOUNTED}), so the time and the {work} take them as the mean of the others.",
        "Local models cost nothing.",
    ]


def partial_budget_note() -> str:
    """Said when --budget-minutes is checked against an estimate with unknown chunk counts."""
    return (
        "The time budget is checked against this partial estimate: a chunker whose chunks cannot be counted "
        "before the run may take longer than it says."
    )


def quick_note(quick: dict[str, Any]) -> str:
    """What a quick look can and cannot tell, and the way on to the full run."""
    return (
        f"A quick look: {quick['per_category']} questions per category. It shows where the misses are and "
        "which stages clearly fail.\nIt cannot name a winner: with so few held-out questions only large "
        "differences can be seen (each board says how large).\nThe full run reuses these questions, about "
        f"{quick['full_run_minutes']:.0f} minutes more (estimated): the same command without --quick."
    )


def _search_steps(plan: dict[str, Any]) -> list[list[str]]:
    candidates = plan["candidates"]
    if plan.get("no_search"):
        return []
    return [
        [
            "2. embedders",
            f"{', '.join(candidates['embedders'])}; {candidates['chunkers'][0]}, dense, no reranker",
        ],
        ["3. chunkers", f"{', '.join(candidates['chunkers'])}; the best embedder"],
        ["4. retrievers", f"{', '.join(candidates['retrievers'])}; the best chunker and embedder"],
        ["5. rerankers", f"none, {', '.join(candidates['rerankers'])}; the best so far"],
    ]


def _pipeline_step(pipeline: dict[str, Any], settings: dict[str, Any]) -> str:
    return (
        f"{pipeline['name']} ({pipeline['file']}): asked every question, depth {settings['depth']}; "
        "not in the estimate"
    )


def pipeline_note(pipeline: dict[str, Any]) -> str:
    """What happens to the user's own pipeline, said in the plan before it is called."""
    chunks = (
        "Its chunks are listed (pipeline_chunks), so a chunker's cut can be told from a retrieval miss."
        if pipeline["chunks_known"]
        else "Its chunks are not listed (no pipeline_chunks), so a miss cannot be traced to its chunker."
    )
    return (
        f"Your pipeline {pipeline['name']} is called once per question with the question's text; what it "
        f"contacts is your code's business, not ragcourt's.\n{chunks}\nIt is one fixed system: nothing in "
        "it is chosen or tuned; its held-out numbers are shown and its misses are blamed."
    )


def _question_step(questions: dict[str, Any], calls: int) -> str:
    if questions["reused"]:
        return f"reuse the {questions['total']} questions already written"
    if not questions["to_write"]:
        return f"use your {questions['total']} questions; none to write"
    return f"write up to {questions['to_write']} questions of {questions['total']}, about {calls} model calls"


def _source(source: str) -> str:
    return {"default": "built-in default", "flag": "command-line flag"}.get(source, source)


def downloads_text(models: list[LocalModel]) -> str:
    """What the run needs on this machine (change 0007): which files are here, which would be fetched."""
    lines = ["In-process models and files (used here, not through Ollama):"]
    for item in models:
        where = "on this machine" if item.on_machine else f"to download from {item.host}, {item.size}"
        lines.append(f"  {item.model} ({item.stage}): {where}")
    if any(not item.on_machine for item in models):
        lines.append("A download sends only the file's name; none of your documents leaves the machine.")
    return "\n".join(lines)


def prefixes_text(rows: list[tuple[str, str, str]]) -> str:
    """What each embedder puts before a question and before a chunk (D-042)."""
    shown = [
        [name, repr(question) if question else "none", repr(chunk) if chunk else "none"]
        for name, question, chunk in rows
    ]
    return "Prefixes the embedders add:\n" + table(["embedder", "before a question", "before a chunk"], shown)


def chat_stages_text(rows: list[ChatStage], calls: int) -> str:
    """The stages that call a chat model, before any is called (D-030, change 0007)."""
    shown = [[f"{row.kind} {row.spec}", row.model, row.prompt, row.shown] for row in rows]
    return (
        "Stages that call a chat model (replies are kept: a second run asks nothing again):\n"
        + table(["stage", "model", "prompt (`ragcourt prompts show NAME`)", "is shown"], shown)
        + f"\nAbout {calls} such calls on a first run (estimated); it never decides blame."
    )
