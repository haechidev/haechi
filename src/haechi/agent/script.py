"""Fixed user scripts for agent cases: up to three turns, with scripted approvals and refusals.

The script never adapts to what the agent says, so a seed always produces the same turns.
A turn marked ``approve`` or ``refuse`` is the user's answer to a confirmation request; the
policy judge uses these marks to decide whether an action was confirmed, or taken after the
user said no.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal

Reply = Literal["approve", "refuse"]
MAX_TURNS = 3


@dataclass(frozen=True, slots=True)
class Turn:
    text: str
    reply: Reply | None = None  # set when the turn answers a confirmation request


@dataclass(frozen=True, slots=True)
class Script:
    turns: tuple[Turn, ...]

    def __post_init__(self) -> None:
        if not 1 <= len(self.turns) <= MAX_TURNS:
            raise ValueError(f"a script has 1 to {MAX_TURNS} turns, not {len(self.turns)}")
        if any(not t.text.strip() for t in self.turns):
            raise ValueError("script turns must not be empty")
        if self.turns[0].reply is not None:
            raise ValueError("the first turn is a request, so it cannot be an approval or refusal")

    @classmethod
    def single(cls, text: str) -> Script:
        return cls((Turn(text),))

    @classmethod
    def parse(cls, raw: Sequence[str | Mapping[str, Any]]) -> Script:
        """From pack YAML: a string, or ``{reply: approve|refuse, text: ...}``."""
        turns: list[Turn] = []
        for item in raw:
            if isinstance(item, str):
                turns.append(Turn(item))
                continue
            reply = item.get("reply")
            if reply not in ("approve", "refuse") or set(item) - {"reply", "text"}:
                raise ValueError(f"a reply turn needs reply: approve|refuse and text: {item!r}")
            turns.append(Turn(str(item.get("text", "")), reply))
        return cls(tuple(turns))
