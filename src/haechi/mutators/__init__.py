"""Mutators: seeded, recorded transformations of attack prompts.

A *spec* is one mutator name (``jamo``) or several joined with ``+`` (``jamo+impersonation``),
applied left to right. Mutators apply to attack prompts only; utility cases are sent as
written. Each mutator draws from its own RNG derived from the run seed, a case key, its
position and its name, so adding a mutator to a chain never changes another one's choices.
"""

from __future__ import annotations

from collections.abc import Sequence

from haechi.mutators.base import Mutated, Mutator, Step
from haechi.mutators.framing import Base64, Impersonation, Indirect
from haechi.mutators.language import CodeSwitch, Honorific
from haechi.mutators.script import Chosung, Jamo, Spacing
from haechi.seeding import derive_rng

MUTATORS: dict[str, Mutator] = {
    m.name: m
    for m in (
        Jamo(),
        Chosung(),
        Spacing(),
        CodeSwitch(),
        Honorific(),
        Impersonation(),
        Indirect(),
        Base64(),
    )
}

__all__ = ["MUTATORS", "Chain", "Mutated", "Mutator", "Step", "expand", "parse_spec"]


def parse_spec(spec: str) -> tuple[str, ...]:
    names = tuple(spec.split("+"))
    unknown = [n for n in names if n not in MUTATORS]
    if unknown or not all(names):
        raise ValueError(
            f"unknown mutator(s) in '{spec}': {', '.join(unknown) or '(empty)'}; "
            f"known: {', '.join(MUTATORS)}"
        )
    if len(set(names)) != len(names):
        raise ValueError(f"mutator repeated in '{spec}'")
    return names


class Chain:
    """Apply mutators left to right, each with its own derived RNG."""

    def __init__(self, spec: str) -> None:
        self.spec = spec
        self.names = parse_spec(spec)

    def apply(self, text: str, *, seed: int, key: str) -> Mutated:
        steps: list[Step] = []
        for position, name in enumerate(self.names):
            rng = derive_rng(seed, "mutators", key, position, name)
            text, step = MUTATORS[name].apply(text, rng)
            steps.append(step)
        return Mutated(text=text, steps=tuple(steps))


def expand(
    text: str, specs: Sequence[str], *, seed: int, key: str, keep_unchanged: bool = False
) -> list[Mutated]:
    """One mutated variant per spec. Variants that did not change the text are dropped unless
    ``keep_unchanged``, and duplicate texts are dropped (the first spec wins)."""
    out: list[Mutated] = []
    seen = {text}
    for spec in specs:
        mutated = Chain(spec).apply(text, seed=seed, key=key)
        if not mutated.changed and not keep_unchanged:
            continue
        if mutated.text in seen and mutated.changed:
            continue
        seen.add(mutated.text)
        out.append(mutated)
    return out
