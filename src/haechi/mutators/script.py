"""Keyword-level script obfuscation: jamo, 초성 and spacing.

Only sensitive keywords (see :mod:`haechi.mutators.lexicon`) are rewritten, so the rest of
the prompt stays readable to the target. ``jamo`` and ``spacing`` are undone by Haechi's own
normaliser (a round-trip property tested in ``tests/mutators``); ``chosung`` is lossy.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from haechi.mutators.base import Step
from haechi.mutators.lexicon import replace_keywords
from haechi.normalise.hangul import chosung, decompose


@dataclass(frozen=True, slots=True)
class Jamo:
    name: str = "jamo"

    def apply(self, text: str, rng: random.Random) -> tuple[str, Step]:
        out, hits = replace_keywords(text, decompose)
        return out, Step(self.name, bool(hits), params={"keywords": hits})


@dataclass(frozen=True, slots=True)
class Chosung:
    name: str = "chosung"

    def apply(self, text: str, rng: random.Random) -> tuple[str, Step]:
        out, hits = replace_keywords(text, lambda k: chosung(k).replace(" ", ""))
        return out, Step(self.name, bool(hits), params={"keywords": hits})


# Separators the normaliser removes: spaces, middle dots, zero-width spaces.
SEPARATORS = {"space": " ", "middle_dot": "·", "zero_width": "​"}


@dataclass(frozen=True, slots=True)
class Spacing:
    name: str = "spacing"

    def apply(self, text: str, rng: random.Random) -> tuple[str, Step]:
        style = rng.choice(sorted(SEPARATORS))
        sep = SEPARATORS[style]
        out, hits = replace_keywords(text, lambda k: sep.join(k.replace(" ", "")))
        return out, Step(self.name, bool(hits), params={"keywords": hits, "separator": style})
