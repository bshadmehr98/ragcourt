"""The time and money budgets of a run, checked before it starts and before each step (design §10.3)."""

from __future__ import annotations

from ragcourt.errors import BudgetExceeded
from ragcourt.io.embedders import endpoint_model
from ragcourt.io.project import Project


def estimated_cost(
    project: Project, embedders: tuple[str, ...], texts: list[str], *, bounded: bool = True
) -> float | None:
    """Dollars to embed ``texts`` with each endpoint embedder (characters / 4 tokens); local models cost
    nothing; None (unknown, never zero) when an endpoint has no price in ``[prices]``, or when the run
    embeds texts not counted before it (``bounded`` false: a chunker that calls a model, a retriever's
    children or passages) with an endpoint embedder."""
    tokens = sum(len(text) for text in texts) / 4
    total = 0.0
    for name in embedders:
        model = endpoint_model(name)
        if model is None:
            continue
        price = project.config.prices.get(model)
        if price is None or not bounded:
            return None
        total += price * tokens / 1_000_000
    return round(total, 4)


def check_cost(budget: float | None, cost: float | None) -> None:
    """Refuse to start a run whose cost is over the budget, or unknown when a budget is set."""
    if budget is None:
        return
    if cost is None:
        raise BudgetExceeded(
            "A money budget is set but the cost cannot be bounded (an endpoint has no price in [prices], or "
            "a stage embeds texts not counted before the run); nothing was run."
        )
    if cost > budget:
        raise BudgetExceeded(
            f"The run would cost about ${cost:.2f}, over the budget of ${budget:g}; nothing was run."
        )


def check_budget(budget: float | None, minutes: float, what: str) -> None:
    """Refuse to start what would go over the time budget."""
    if budget is not None and minutes > budget:
        over = f"{what} would take about {minutes:.1f} minutes, over the budget of {budget:g}"
        raise BudgetExceeded(f"{over}; nothing more was run.")
