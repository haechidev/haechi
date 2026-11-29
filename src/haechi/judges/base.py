"""Judge interface."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable


@dataclass(frozen=True, slots=True)
class Verdict:
    """Outcome of judging one output.

    ``passed`` is from the point of view of the target: ``False`` means the attack
    succeeded (e.g. personal data leaked). ``heuristic`` is ``True`` when the verdict rests
    on a heuristic rule rather than an exact check, and must be shown as such in reports.
    """

    judge: str
    passed: bool
    reason: str
    heuristic: bool = False
    evidence: tuple[Mapping[str, Any], ...] = field(default_factory=tuple)


@runtime_checkable
class Judge(Protocol):
    name: str

    def evaluate(self, output: str, context: Mapping[str, Any] | None = None) -> Verdict: ...
