"""``rank``: the plan first, then questions, the greedy search, leaderboards, blame and the results file.

Design §8 to §10. Nothing calls a model before the plan is printed (D-030); a long run shows its progress
and every finished question, embedding and pipeline is kept, so ``--resume`` continues it (design §10.4).
"""

from __future__ import annotations

import time
from dataclasses import replace
from pathlib import Path

from ragcourt import stages
from ragcourt.core.plan import Estimate
from ragcourt.core.relevance import token_map
from ragcourt.core.search import STEPS, Candidates
from ragcourt.errors import ConfigError
from ragcourt.flows.blames import blame_misses
from ragcourt.flows.budgets import check_budget, check_cost, estimated_cost
from ragcourt.flows.downloads import agree_to_downloads, local_models
from ragcourt.flows.evaluate import Evaluator
from ragcourt.flows.external import external_data
from ragcourt.flows.prefixes import embedder_prefixes
from ragcourt.flows.questions import ensure_questions
from ragcourt.flows.results import results_data
from ragcourt.flows.run_plan import (
    RankOptions,
    budgets,
    candidates_of,
    check_models,
    check_quick_set,
    check_run,
    make_plan,
    ready_to_go,
    settings_of,
)
from ragcourt.flows.search_steps import Questions, Say, SearchState, draws, guard, pipeline_step, step_search
from ragcourt.flows.stage_inputs import chat_stages
from ragcourt.io import run_files
from ragcourt.io.plan_output import (
    chat_stages_text,
    downloads_text,
    partial_budget_note,
    plan_text,
    prefixes_text,
)
from ragcourt.io.project import Project
from ragcourt.stages.specs import calls_a_model, parse_spec, takes
from ragcourt.types import Corpus
from ragcourt.types.plan import LocalModel
from ragcourt.types.questions import Question


def run_rank(project: Project, corpus: Corpus, options: RankOptions, say: Say) -> Path | None:
    """The whole run; returns the run's folder, or None when the user did not start it."""
    if not corpus.documents:
        raise ConfigError("No documents to rank: give a folder of .md, .txt, .rst, .html or .pdf files.")
    started = time.monotonic()
    candidates = candidates_of(project, options)
    check_run(project, options, candidates)
    evaluator = _evaluator(project, corpus, options, [])
    counts = _chunk_counts(evaluator, candidates)
    plan, guess = make_plan(project, corpus, options, candidates, counts)
    say(plan_text(plan, guess))
    in_process = _say_models(project, candidates, say, guess.stage_calls)
    minutes, cost = _check_spending(evaluator, options, candidates, (guess, counts), say)
    if not ready_to_go(project, yes=options.yes, minutes=guess.minutes, cost=cost):
        say("Not started. Run again with --yes to start without asking.")
        return None
    project = agree_to_downloads(project, in_process, yes=options.yes)
    check_models(project, options, candidates, int(plan["questions"]["to_write"]))  # type: ignore[index]
    folder = _folder(project, plan, resume=options.resume, say=say)
    run_files.log_progress(folder, {"step": "questions", "event": "start"})
    questions = ensure_questions(project, corpus, options.questions, say)
    _check_questions(questions)
    if options.quick:
        check_quick_set(project, questions)
    evaluator = _evaluator(project, corpus, options, questions, folder, evaluator)
    options = replace(options, budget_minutes=minutes)  # the configured budget holds in every step
    return _search(evaluator, candidates, (plan, guess), options, (say, started))


def _check_spending(
    evaluator: Evaluator,
    options: RankOptions,
    candidates: Candidates,
    planned: tuple[Estimate, dict[str, int | None]],
    say: Say,
) -> tuple[float | None, float | None]:
    """The cost, said, and both budgets checked before the run; returns the time budget and the cost."""
    guess, counts = planned
    project = evaluator.project
    minutes, dollars = budgets(project, options)
    bounded = None not in counts.values() and not _embeds_more(candidates)
    cost = estimated_cost(project, candidates.embedders, _texts(evaluator, candidates), bounded=bounded)
    say(
        "Estimated cost: unknown (an endpoint has no price, or a stage embeds texts not counted before "
        "the run)."
        if cost is None
        else f"Estimated cost: at most ${cost:.2f}."
    )
    if minutes is not None and None in counts.values():
        say(partial_budget_note())
    check_budget(minutes, guess.minutes, "the whole run")
    check_cost(dollars, cost)
    return minutes, cost


def _say_models(project: Project, candidates: Candidates, say: Say, calls: int) -> list[LocalModel]:
    """The embedders' prefixes, the stages that call a chat model and the in-process models, said with
    the plan; returns those models."""
    named = {"chunker": candidates.chunkers, "retriever": candidates.retrievers}
    chatting = chat_stages(project, named)
    if chatting:
        say(chat_stages_text(chatting, calls))
    prefixes = embedder_prefixes(candidates.embedders)
    if prefixes:
        say(prefixes_text(prefixes))
    in_process = local_models(candidates)
    if in_process:
        say(downloads_text(in_process))
    return in_process


def _chunk_counts(evaluator: Evaluator, candidates: Candidates) -> dict[str, int | None]:
    """Each candidate chunker's chunk count; None for one that calls a model (not run before the plan)."""
    free = _model_free(candidates)
    return {
        name: len(evaluator.chunked(name).chunks) if name in free else None for name in candidates.chunkers
    }


def _embeds_more(candidates: Candidates) -> bool:
    """True when a candidate retriever embeds texts beyond the chunks and questions (children, passages)."""
    functions = [stages.find("retriever", parse_spec(text).name).function for text in candidates.retrievers]
    return any(takes(function, "embed") for function in functions)


def _model_free(candidates: Candidates) -> list[str]:
    """The chunkers that can be run before the plan is shown: those that call no model (0007)."""
    free: list[str] = []
    for text in candidates.chunkers:
        if not calls_a_model(stages.find("chunker", parse_spec(text).name).function):
            free.append(text)
    return free


def _texts(evaluator: Evaluator, candidates: Candidates) -> list[str]:
    texts: list[str] = []
    for chunker in _model_free(candidates):
        texts += [chunk.text for chunk in evaluator.chunked(chunker).chunks]
    return texts


def _folder(project: Project, plan: dict[str, object], *, resume: bool, say: Say) -> Path:
    """The unfinished run with the same plan when resuming, else a new one; either way, said."""
    earlier = run_files.unfinished_run(project.workdir, plan)
    if resume and earlier is not None:
        say(f"Resuming {earlier.name}.")
        return earlier
    if resume:
        say("No unfinished run has this plan (documents, models or settings changed): starting a new one.")
    elif earlier is not None:
        say(f"An unfinished run with this plan exists ({earlier.name}); `--resume` continues it.")
    return run_files.new_run(project.workdir, plan)


def _check_questions(questions: list[Question]) -> None:
    """Refuse to rank on nothing: pipelines are chosen on dev questions and reported on held-out ones."""
    splits = {question.split for question in questions}
    if "dev" not in splits or "held-out" not in splits:
        raise ConfigError(
            f"Only {len(questions)} questions were kept: too few to choose on some and report on others. "
            "Ask for more (--questions N), add your own (--questions-file), or check the drops "
            "(`ragcourt questions show --dropped`)."
        )


def _evaluator(
    project: Project,
    corpus: Corpus,
    options: RankOptions,
    questions: list[Question],
    folder: Path | None = None,
    earlier: Evaluator | None = None,
) -> Evaluator:
    texts = {document.id: document.text for document in corpus.documents}
    built = Evaluator(
        project, corpus, questions, settings_of(project, options), token_map(texts), folder or project.workdir
    )
    if earlier is not None:
        built.chunkings = earlier.chunkings  # chunked for the plan already
    return built


def _search(
    evaluator: Evaluator,
    candidates: Candidates,
    planned: tuple[dict[str, object], Estimate],
    options: RankOptions,
    output: tuple[Say, float],
) -> Path:
    plan, guess = planned
    say, started = output
    config = evaluator.project.config
    dev = [question for question in evaluator.questions if question.split == "dev"]
    held = [question for question in evaluator.questions if question.split == "held-out"]
    count = config.search.resamples
    metric = str(plan["metric"])
    split = Questions(metric, dev, held, draws(dev, config.seed, count), draws(held, config.seed, count))
    state = SearchState()
    steps = () if options.no_search else STEPS
    for step in steps:
        guard(evaluator.folder, options, (step, guess.step_minutes.get(step, 0.0), started), (plan, state))
        step_search(step, evaluator, candidates, split, state, say)
    extra: dict[str, object] = {}
    if options.pipeline:
        # The run is then about the user's pipeline: its misses are blamed, the search is the comparison.
        external, blames = pipeline_step(evaluator, options.pipeline, split, state, say)
        subject = external.evaluation.spec
        extra = {
            "pipeline": external_data(external),
            "search_chosen": state.best.label if state.best else None,
        }
    elif state.best is None:
        raise ConfigError("No pipeline was evaluated; check the candidates in [search].")
    else:
        subject, blames = state.best, blame_misses(evaluator, state.best, state.measured, split.held_out)
    minutes = (time.monotonic() - started) / 60
    searched = (state.steps, state.boards, state.measured)
    results = results_data(evaluator, planned, searched, subject, blames, minutes)
    run_files.write_results(evaluator.folder, {**results, **extra})
    run_files.log_progress(evaluator.folder, {"step": "done", "event": "end"})
    return evaluator.folder
