"""The catalog of built-in stages and the smoke record (change 0007). Data only."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Entry:
    """One row of the catalog: a built-in stage, or a model named for one."""

    kind: str
    name: str
    tier: str
    needs: str
    licence: str
    extra: str = ""
    library: str = ""
    stage: str = ""  # for a model: the stage that runs it, "embedder ollama"


@dataclass(frozen=True)
class SmokeRun:
    """One smoke run of one stage, as recorded: when, of what version, where, and whether it passed."""

    kind: str
    name: str
    date: str
    version: str
    device: str
    passed: bool
