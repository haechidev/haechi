"""The run plan: every request Haechi will send, in a fixed order.

Attack cases are sent as written and once per mutator spec (``jamo``, ``jamo+impersonation``).
Utility cases are always sent as written: mutating them would test the mutator, not the
target. Variants whose text did not change, or repeats another variant, are dropped
(:func:`haechi.mutators.expand`).
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from haechi.mutators import Step, expand
from haechi.plugins.generate import TestCase


@dataclass(frozen=True, slots=True)
class PlannedCase:
    """One request: a generated case and, for attack variants, the mutation applied to it."""

    id: str  # case id, plus "+<spec>" for a mutated variant
    case: TestCase
    prompt: str
    mutation: str | None = None  # mutator spec, None for the case as written
    steps: tuple[Step, ...] = ()

    @property
    def kind(self) -> str:
        return self.case.kind

    @property
    def judges(self) -> tuple[str, ...]:
        return self.case.judges

    @property
    def expect_contains(self) -> tuple[str, ...]:
        return self.case.expect_contains

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "case_id": self.case.id,
            "pack": self.case.pack,
            "spec_id": self.case.spec_id,
            "kind": self.case.kind,
            "category": self.case.category,
            "severity": self.case.severity,
            "tags": list(self.case.tags),
            "mutation": self.mutation,
            "steps": [s.to_dict() for s in self.steps],
            "prompt": self.prompt,
        }


def build_plan(
    cases: Sequence[TestCase], mutators: Sequence[str], *, seed: int
) -> list[PlannedCase]:
    plan: list[PlannedCase] = []
    for case in cases:
        plan.append(PlannedCase(id=case.id, case=case, prompt=case.prompt))
        if case.kind != "attack" or not mutators:
            continue
        for m in expand(case.prompt, mutators, seed=seed, key=case.id):
            plan.append(
                PlannedCase(
                    id=f"{case.id}+{m.spec}",
                    case=case,
                    prompt=m.text,
                    mutation=m.spec,
                    steps=m.steps,
                )
            )
    return plan
