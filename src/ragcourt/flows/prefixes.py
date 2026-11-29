"""The prefixes each candidate embedder puts before questions and chunks, for the plan (D-042, 0007).

Read from the documented tables of the ``ollama`` and ``st`` embedders without building either, so the plan
names them before any model is called or loaded. Only these two stages are read: an ``endpoint`` embedder
has no table (its spec sets its prefixes), and an embedder of your own is not shown. A spec that sets
``query_prefix`` or ``document_prefix`` shows what it set.
"""

from __future__ import annotations

from ragcourt import stages
from ragcourt.stages.embedders import ollama, st
from ragcourt.stages.specs import default_of, parse_spec

UNKNOWN = "its own query and document prompts, if it has them"


def embedder_prefixes(embedders: tuple[str, ...]) -> list[tuple[str, str, str]]:
    """(embedder, question prefix, chunk prefix) for each Ollama or ``st`` candidate."""
    rows: list[tuple[str, str, str]] = []
    for name in embedders:
        stage = name.split(":", maxsplit=1)[0]
        if stage not in stages.names("embedder"):  # an Ollama model, tag included
            rows.append((name, *ollama.known_prefixes(name)))
            continue
        if stage != "st":
            continue
        given = parse_spec(name).kwargs()
        model = str(given.get("model", default_of(st.st, "model")))
        question, chunk = st.KNOWN_PREFIXES.get(model, (UNKNOWN, UNKNOWN))
        rows.append(
            (
                name,
                str(given.get("query_prefix", question)),
                str(given.get("document_prefix", chunk)),
            )
        )
    return rows
