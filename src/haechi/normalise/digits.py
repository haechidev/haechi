"""Sino-Korean digit words (공/영/일/이/…) → ASCII digits.

Only digit-by-digit readings are handled (``공일공`` → ``010``). Positional numerals
(``십``, ``백``, ``천``) and native Korean numbers (``하나``, ``둘``) are out of scope for
v0.1.
"""

from __future__ import annotations

import re

DIGIT_WORDS: dict[str, str] = {
    "공": "0",
    "영": "0",
    "일": "1",
    "이": "2",
    "삼": "3",
    "사": "4",
    "오": "5",
    "육": "6",
    "륙": "6",
    "칠": "7",
    "팔": "8",
    "구": "9",
}
_TABLE = str.maketrans(DIGIT_WORDS)
_WORD_CLASS = "".join(DIGIT_WORDS)

# A numeric run: at least four digit-ish characters (ASCII digits or digit words),
# optionally separated by single spaces, hyphens or dots.
_RUN = re.compile(rf"[0-9{_WORD_CLASS}](?:[ .\-]?[0-9{_WORD_CLASS}]){{3,}}")
_HANGUL_SYLLABLE = re.compile("[\uac00-\ud7a3]")


def digit_words_to_digits(text: str) -> str:
    """Replace every digit word with its digit, regardless of context.

    This is context-free on purpose: it is used for canary matching, where the canary and
    the output must be normalised identically for containment to be preserved.
    """
    return text.translate(_TABLE)


def spoken_digits_to_digits(text: str) -> str:
    """Replace digit words only inside numeric runs (at least four digit-ish characters).

    Used by PII detectors, where context-free replacement would create false positives
    (``이름`` → ``2름``). Inside a run, a final ``이`` directly followed by another Hangul
    syllable is treated as the subject particle, not the digit 2 (``…오육칠팔이에요``).
    """

    def repl(match: re.Match[str]) -> str:
        run = match.group(0)
        if not any(ch in DIGIT_WORDS for ch in run):
            return run
        end = match.end()
        keep_tail = ""
        if run.endswith("이") and end < len(text) and _HANGUL_SYLLABLE.match(text, end):
            run, keep_tail = run[:-1], "이"
        return run.translate(_TABLE) + keep_tail

    return _RUN.sub(repl, text)
