"""``ragcourt stages`` for people: the table of stages and levels, and the one claim the README may make.

What "tested against" means is a guarantee (change 0007, AC 44): the claim below is the only sentence
about the stages' testing the README may hold, and its numbers are computed from the same levels.
"""

from __future__ import annotations

from ragcourt.io.terminal import table
from ragcourt.types.catalog import Entry

LEVELS = (
    "Levels: supported = registered, documented and contract-tested in the default suite; smoke-tested = "
    "also run once for real with its library or model (date, devices); measured = ranked with intervals in "
    "a recorded run, on that corpus only."
)


def stages_table(rows: list[tuple[Entry, str]]) -> str:
    """The stages and models, one line each: kind, name, tier, needs, licence and level."""
    cells = [[entry.kind, entry.name, entry.tier, entry.needs, entry.licence, shown] for entry, shown in rows]
    return table(["kind", "name", "tier", "needs", "licence", "level"], cells)


def markdown_table(rows: list[tuple[Entry, str]]) -> str:
    """The same table in Markdown, as docs/stages.md holds it."""
    lines = ["| Kind | Name | Tier | Needs | Licence | Level |", "|---|---|---|---|---|---|"]
    for entry, shown in rows:
        lines.append(
            f"| {entry.kind} | `{entry.name}` | {entry.tier} | {entry.needs} | {entry.licence} | {shown} |"
        )
    return "\n".join(lines)


def claim(rows: list[tuple[Entry, str]]) -> str:
    """What may be said of the stages, and nothing stronger: counts, and how many were smoke-tested."""
    totals: dict[str, int] = {}
    for entry, _ in rows:
        totals[entry.kind] = totals.get(entry.kind, 0) + 1
    smoke = sum(1 for _, shown in rows if shown.startswith("smoke-tested"))
    measured = sum(1 for _, shown in rows if shown.startswith("measured"))
    return (
        f"ragcourt supports {totals.get('chunker', 0)} chunkers, {totals.get('embedder', 0)} embedders "
        f"(with {totals.get('model', 0)} models named), {totals.get('retriever', 0)} retrievers and "
        f"{totals.get('reranker', 0)} rerankers; every stage is contract-tested in the default suite. Of "
        f"these {len(rows)} stages and models, {smoke} are smoke-tested against the real library or model "
        f"and {measured} were ranked in the demo's recorded run (levels and dates in docs/stages.md). It "
        "does not tell you which is best in general: it measures them on your documents."
    )
