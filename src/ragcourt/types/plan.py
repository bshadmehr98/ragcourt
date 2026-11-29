"""What the plan names about a run's stages, before anything runs (design §10.3, change 0007). Data only."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ChatStage:
    """A candidate stage that calls a chat model: its kind, its spec, the model, its prompt, what it sees."""

    kind: str
    spec: str
    model: str
    prompt: str
    shown: str


@dataclass(frozen=True)
class LocalModel:
    """A file a stage needs here (a model, an encoding): where it comes from, and whether it is here."""

    stage: str
    model: str
    on_machine: bool
    size: str
    host: str
