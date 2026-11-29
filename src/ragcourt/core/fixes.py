"""Fixes and evidence levels: what would have found a missed question, measured or not (design §9.3).

``confirmed``: a configuration measured in this run that differs from the chosen one only in the blamed
stage hits the question, and the fix names it. ``indicated``: the probes point to the mechanism but no such
configuration was measured; the fix says "not measured" and gives the command that would measure it.
"""

from __future__ import annotations

from ragcourt.types.results import Evaluation, PipelineSpec

FIELDS = {
    "chunker": ("chunker",),
    "embedder": ("embedder",),
    "retriever": ("retriever",),
    "ranking": ("reranker",),
}
# Mechanisms whose fix lies in another stage than the one blamed.
FIXED_IN = {"chunker.over_limit": ("chunker", "embedder"), "ranking.diversified": ("retriever",)}
FLAGS = {
    "chunker": "--chunkers",
    "embedder": "--embedders",
    "retriever": "--retrievers",
    "reranker": "--rerankers",
}
FIXES = {
    "chunker.too_small": "a chunker with larger chunks",
    "chunker.split": "a chunker that keeps this passage whole",
    "chunker.dropped": "a chunker that keeps all of the text",
    "chunker.over_limit": "a smaller chunk size, or an embedder with a longer input limit",
    "chunker.diluted": "a smaller or section-aware chunker",
    "embedder.exact_words": "hybrid retrieval, or an embedder that finds exact terms",
    "embedder.distracted": "a reranker, or an embedder that ranks the answer above its look-alike",
    "embedder.meaning": "another embedder",
    "retriever.rewrite": "the base retriever, without the rewriting",
    "retriever.child_split": "a larger child_size, or the base retriever on whole chunks",
    "retriever.keyword_only": "dense or hybrid retrieval",
    "retriever.sparse_only": "dense or hybrid retrieval",
    "retriever.fusion": "other fusion weights, or the half of the hybrid that finds it",
    "retriever.crowded": "removing the near-duplicates (the audit lists them)",
    "retrieval.not_found": "look at how your pipeline embeds and searches",
    "ranking.reranker_demoted": "no reranker, or another one",
    "ranking.distracted": "a reranker",
    "ranking.duplicates": "removing the near-duplicates (the audit lists them)",
    "ranking.diversified": "a higher lambda_mult, or the base retriever without MMR",
    "ranking.not_rescued": "a reranker that lifts it, or a larger k",
}


def fix_for(
    mechanism: str, question: str, chosen: PipelineSpec, measured: list[Evaluation]
) -> tuple[str, str]:
    """The evidence level and the fix of one blame."""
    stage = mechanism.split(".", maxsplit=1)[0]
    fields = FIXED_IN.get(mechanism, FIELDS[stage])
    tried: list[str] = []
    near: list[str] = []
    for evaluation in measured:
        changed = _changed(chosen, evaluation.spec, fields)
        if not changed or changed[0] not in fields:
            continue
        value = " and ".join(f"{name} {getattr(evaluation.spec, name)}" for name in changed)
        hit = _hits(evaluation, question)
        if hit and len(changed) == 1:
            return (
                "confirmed",
                f"{FIXES[mechanism]}: with {value} it reaches the top k (measured in this run)",
            )
        # One other stage changed too: still evidence, for any stage but the reranker (whose "with
        # reranker none" would read as the opposite of the fix).
        allowed = 1 if stage == "ranking" else 2
        if len(changed) > allowed:
            continue
        if hit and value not in near:
            near.append(value)
        elif not hit and value not in tried:
            tried.append(value)
    return "indicated", _indicated(mechanism, question, measured, (tried, near, FLAGS[fields[0]]))


def _indicated(
    mechanism: str, question: str, measured: list[Evaluation], found: tuple[list[str], list[str], str]
) -> str:
    tried, near, flag = found
    if mechanism == "embedder.meaning" and _no_embedder_finds(question, measured):
        return "no tested embedder connects this question to its answer"
    if near:  # measured, but with another stage changed too: evidence, not a confirmation
        return f"{FIXES[mechanism]}: with {near[0]} it reaches the top k (another stage differs too)"
    if tried:
        return f"{FIXES[mechanism]}; measured here, and it misses the top k there too: {', '.join(tried)}"
    return f"{FIXES[mechanism]} (not measured: `ragcourt rank DOCS {flag} …` would measure it)"


def _changed(chosen: PipelineSpec, other: PipelineSpec, fields: tuple[str, ...]) -> list[str]:
    """The stages that differ, the blamed ones first; the embedder is left out when one side has none
    (BM25 uses no embedder, so BM25 against dense is a change of retriever alone)."""
    changed = chosen.differs_only_in(other)
    if chosen.embedder is None or other.embedder is None:
        changed = [name for name in changed if name != "embedder"]
    return sorted(changed, key=lambda name: name not in fields)


def _hits(evaluation: Evaluation, question: str) -> bool:
    result = evaluation.results.get(question)
    return result is not None and result.metrics["hit_at_k"] == 1.0


def _no_embedder_finds(question: str, measured: list[Evaluation]) -> bool:
    results = [
        evaluation.results.get(question) for evaluation in measured if evaluation.spec.retriever == "dense"
    ]
    return all(result is None or result.metrics["hit_at_k"] == 0.0 for result in results)


def external_fix(
    mechanism: str, question: str, measured: list[Evaluation], chosen: PipelineSpec | None
) -> tuple[str, str]:
    """The level and fix of a miss of the user's own pipeline (change 0006). ``confirmed`` here means that
    a pipeline ragcourt measured in the same run finds the question (the search's choice is named first):
    it shows the question can be found on these documents, not which stage of the user's system lost it,
    and the fix says so."""
    distinct = {evaluation.spec: evaluation for evaluation in measured}  # a pipeline is in several steps
    own = [evaluation for evaluation in distinct.values() if evaluation.spec.pipeline is None]
    finders = [evaluation.spec for evaluation in own if _hits(evaluation, question)]
    if finders:
        named = chosen if chosen in finders else finders[0]
        return (
            "confirmed",
            f"{FIXES[mechanism]}: {named.label} reaches the top k (measured in this run; it differs from "
            "your pipeline in more than this stage)",
        )
    if own:
        return "indicated", f"{FIXES[mechanism]}; none of the {len(own)} pipelines measured here finds it"
    return (
        "indicated",
        f"{FIXES[mechanism]} (not measured: the same command without --no-search compares "
        "with ragcourt's pipelines)",
    )
