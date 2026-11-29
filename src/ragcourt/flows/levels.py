"""Each catalogued stage with its level, as ``ragcourt stages`` and the README claim give it (change 0007)."""

from __future__ import annotations

from ragcourt.core.levels import level
from ragcourt.io.catalog import catalog_entries, demo_measured, extra_bounds, smoke_runs
from ragcourt.types.catalog import Entry


def stage_levels() -> list[tuple[Entry, str]]:
    """Every entry of the catalog with its level, from the smoke record, the demo and the extras' bounds."""
    runs = smoke_runs()
    measured = demo_measured()
    bounds = extra_bounds()
    return [(entry, level(entry, runs, measured, bounds.get(entry.library))) for entry in catalog_entries()]
