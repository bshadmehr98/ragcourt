"""Blame stage ``retriever``: the search method, not the vectors (design §9.1)."""

from __future__ import annotations

from collections.abc import Callable

from ragcourt.core.blame.facts import Facts


def _lost(facts: Facts) -> bool:
    return facts.hit is not None and facts.rank(facts.retrieved, facts.hit) is None


def rewrite(facts: Facts) -> str | None:
    """multi_query or hyde: the base retriever with the question itself finds the chunk; the rewritten
    search does not."""
    if facts.retriever not in ("multi_query", "hyde") or not _lost(facts) or facts.base_rank is None:
        return None
    searched = "; ".join(text[:120] for text in facts.rewrites) or "nothing readable"
    base = f"the base with the question ranks it {facts.base_rank}"
    return f"{base}; the rewritten search does not (it searched: {searched})"


def child_split(facts: Facts) -> str | None:
    """parent_child: the base on whole chunks finds the chunk and the search over its children does not;
    the evidence says whether a child holds the whole quote (D-073)."""
    if facts.retriever != "parent_child" or not _lost(facts) or facts.base_rank is None:
        return None
    if facts.child_holds is False:
        found = f"the base on whole chunks ranks it {facts.base_rank}"
        return f"no child of the chunk holds the whole quote; {found}"
    return (
        f"the base on whole chunks ranks it {facts.base_rank}; the search over its children does not "
        "retrieve it, though one child holds the whole quote"
    )


def _where_dense_finds(facts: Facts) -> str | None:
    """Where dense search finds the chunk: with the chosen embedder, else with one of step 1; or None."""
    if facts.dense_rank:
        return f"dense search ranks it {facts.dense_rank}"
    finders = [(name, rank) for name, rank in facts.other_embedders.items() if rank is not None]
    return f"dense search with {finders[0][0]} ranks it {finders[0][1]}" if finders else None


def keyword_only(facts: Facts) -> str | None:
    """The retriever (or a wrapper's base) is BM25, it misses the chunk, and dense search finds it."""
    lexical = facts.retriever == "bm25" or facts.base == "bm25"  # a wrapper over bm25 searches as it does
    where = _where_dense_finds(facts) if lexical and _lost(facts) and facts.base_rank is None else None
    return f"BM25 does not retrieve the chunk; {where}" if where else None


def sparse_only(facts: Facts) -> str | None:
    """The retriever is ``sparse``, it misses the chunk, and dense search finds it."""
    where = _where_dense_finds(facts) if facts.retriever == "sparse" and _lost(facts) else None
    return f"the sparse encoder does not retrieve the chunk; {where}" if where else None


def fusion(facts: Facts) -> str | None:
    """Hybrid: one of its two lists has the chunk, the fused list does not."""
    if facts.retriever != "hybrid" or not _lost(facts):
        return None
    if facts.dense_rank is None and facts.bm25_rank is None:
        return None
    return f"dense rank {facts.dense_rank or '-'}, BM25 rank {facts.bm25_rank or '-'}; lost in the fusion"


def crowded(facts: Facts) -> str | None:
    """More than half of what was retrieved are near-duplicates, and the chunk is not among it."""
    duplicates = [index for index in facts.retrieved if index in facts.duplicates]
    if not _lost(facts) or len(duplicates) * 2 <= len(facts.retrieved):
        return None
    return f"{len(duplicates)} of the {len(facts.retrieved)} retrieved chunks are near-duplicates"


MECHANISMS: list[tuple[str, Callable[[Facts], str | None]]] = [
    ("retriever.rewrite", rewrite),
    ("retriever.child_split", child_split),
    ("retriever.keyword_only", keyword_only),
    ("retriever.sparse_only", sparse_only),
    ("retriever.fusion", fusion),
    ("retriever.crowded", crowded),
]
