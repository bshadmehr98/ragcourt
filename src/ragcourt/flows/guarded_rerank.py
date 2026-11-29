"""A reranker whose refused call costs one question, not the run (D-057)."""

from __future__ import annotations

from ragcourt.core.generate import MAX_REFUSED
from ragcourt.core.pipeline import Rerank
from ragcourt.errors import EndpointError


def guarded(rerank: Rerank | None, failures: list[str]) -> Rerank | None:
    """A reranker whose call the server refused even after its retries (a 5xx, a timeout) keeps the
    retrieval order for that question and is counted, so one refused call does not end an hour-long run
    (D-057). A server that cannot be reached still stops the run."""
    if rerank is None:
        return None

    streak: list[str] = []  # refusals in a row

    def guarded(query: str, candidates: list[str]) -> list[float]:
        try:
            scores = rerank(query, candidates)
        except EndpointError as error:
            if not error.retryable or len(streak) + 1 >= MAX_REFUSED:  # the server is gone or broken
                raise
            streak.append(str(error))
            failures.append(str(error))
            return [float(len(candidates) - position) for position in range(len(candidates))]
        streak.clear()
        return scores

    return guarded
