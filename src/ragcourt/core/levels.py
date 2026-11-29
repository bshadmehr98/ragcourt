"""What "tested against" means: each stage's level, from what was run (change 0007, AC 43 and 44).

A stage is **measured** when a recorded run ranked it on a named corpus (the demo, change 0003);
**smoke-tested** when the smoke record holds a passing run of it with a library version inside its
extra's lower bound; else **supported**: registered, documented, and contract-tested in the default suite.
The smoke record holds no score, so nothing here can rank one stage above another.
"""

from __future__ import annotations

import re

from ragcourt.types.catalog import Entry, SmokeRun

DIGITS = re.compile(r"\d+")


def version_key(version: str) -> tuple[int, ...]:
    """A version's numbers, for comparing (``1.10.0`` after ``1.9``); text after them is ignored."""
    return tuple(int(part) for part in DIGITS.findall(version.split("+", maxsplit=1)[0])[:4])


def level(entry: Entry, runs: list[SmokeRun], measured: set[tuple[str, str]], lower: str | None) -> str:
    """``measured …``, ``smoke-tested <date> (<devices>)`` or ``supported``."""
    if (entry.kind, entry.name) in measured:
        return "measured (the demo's recorded run)"
    passing = [run for run in runs if (run.kind, run.name) == (entry.kind, entry.name) and run.passed]
    if lower is not None:
        passing = [run for run in passing if version_key(run.version) >= version_key(lower)]
    if not passing:
        return "supported"
    latest = max(run.date for run in passing)
    devices = sorted({run.device for run in passing})
    return f"smoke-tested {latest} ({', '.join(devices)})"


def counts(entries: list[Entry], levels: list[str]) -> dict[str, int]:
    """How many stages of each kind, and how many are smoke-tested or measured."""
    totals: dict[str, int] = {}
    for entry in entries:
        totals[entry.kind] = totals.get(entry.kind, 0) + 1
    totals["smoke-tested"] = sum(1 for text in levels if text.startswith("smoke-tested"))
    totals["measured"] = sum(1 for text in levels if text.startswith("measured"))
    return totals
