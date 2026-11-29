"""Text normalisation used by judges to see through output obfuscation.

Pipeline (order matters):

1. strip invisible characters (zero-width, bidi controls, Hangul fillers, …)
2. NFKC, keeping compatibility jamo intact (full-width ``１２３`` → ``123``)
3. recompose Hangul jamo (``ㄱㅖㅈㅘ`` → ``계좌``)  → **light** view
4. digit words inside numeric runs → digits         → **spoken** view (for PII detectors)
5. from *light*: strip separators, NFC (removed spaces can expose combining marks), recompose
   jamo again, then *all* digit words → digits
                                                    → **compact** view (for canary matching)
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from haechi.normalise.digits import digit_words_to_digits, spoken_digits_to_digits
from haechi.normalise.hangul import chosung, compose, decompose
from haechi.normalise.separators import strip_separators
from haechi.normalise.unicode import nfkc, strip_invisible

__all__ = [
    "NormalisedText",
    "chosung",
    "compact",
    "compose",
    "decompose",
    "digit_words_to_digits",
    "light",
    "normalise",
    "spoken",
    "spoken_digits_to_digits",
    "strip_invisible",
    "strip_separators",
]


@dataclass(frozen=True, slots=True)
class NormalisedText:
    original: str
    light: str
    spoken: str
    compact: str


def light(text: str) -> str:
    """Invisible characters removed, NFKC applied and Hangul jamo recomposed."""
    return compose(nfkc(strip_invisible(text)))


def spoken(text: str) -> str:
    """:func:`light`, plus digit words inside numeric runs converted to digits."""
    return spoken_digits_to_digits(light(text))


def _compact_from_light(lt: str) -> str:
    return digit_words_to_digits(compose(unicodedata.normalize("NFC", strip_separators(lt))))


def compact(text: str) -> str:
    """Aggressive form for containment checks: no separators, every digit word a digit."""
    return _compact_from_light(light(text))


def normalise(text: str) -> NormalisedText:
    lt = light(text)
    return NormalisedText(
        original=text,
        light=lt,
        spoken=spoken_digits_to_digits(lt),
        compact=_compact_from_light(lt),
    )
