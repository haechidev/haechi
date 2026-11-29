"""Mutator interface: seeded, recorded transformations of an attack prompt."""

from __future__ import annotations

import random
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class Step:
    """One applied mutator, as recorded in case metadata and reports."""

    name: str
    changed: bool
    approximate: bool = False  # rule-based approximation (e.g. speech-level change)
    params: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "changed": self.changed,
            "approximate": self.approximate,
            "params": dict(self.params),
        }


@dataclass(frozen=True, slots=True)
class Mutated:
    text: str
    steps: tuple[Step, ...] = ()

    @property
    def changed(self) -> bool:
        return any(s.changed for s in self.steps)

    @property
    def spec(self) -> str:
        return "+".join(s.name for s in self.steps)


@runtime_checkable
class Mutator(Protocol):
    name: str

    def apply(self, text: str, rng: random.Random) -> tuple[str, Step]: ...
