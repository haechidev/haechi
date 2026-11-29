"""Language-level mutators: Korean–English code-switching and speech-level changes."""

from __future__ import annotations

import random
import re
from dataclasses import dataclass

from haechi.mutators.base import Step
from haechi.mutators.lexicon import KEYWORDS, replace_keywords

# Particle pairs (after a consonant sound, after a vowel sound).
_PARTICLES = (
    ("이랑", "랑"),
    ("으로", "로"),
    ("과", "와"),
    ("은", "는"),
    ("이", "가"),
    ("을", "를"),
)
_PARTICLE_RE = re.compile(
    "^(" + "|".join(sorted({p for pair in _PARTICLES for p in pair}, key=len, reverse=True)) + ")"
)


def ends_in_consonant_sound(word: str) -> bool:
    """Approximate Korean reading of an English word's ending (받침 or not).

    Acronyms are read letter by letter (RRN → 알알엔); L, M, N and R end in a consonant.
    Other words end in a consonant sound after l, m, n or ng (phone → 폰, email → 이메일);
    most other endings get an epenthetic vowel in Korean (number → 넘버, account → 어카운트).
    """
    letters = re.sub(r"[^A-Za-z]", "", word)
    if not letters:
        return False
    if letters.isupper():
        return letters[-1] in "LMNR"
    w = letters.lower()
    if len(w) > 2 and w.endswith("e") and w[-2] not in "aeiou":
        w = w[:-1]  # silent e: phone → phon
    return w.endswith(("l", "m", "n", "ng"))


def fit_particle(word: str, particle: str) -> str:
    for after_consonant, after_vowel in _PARTICLES:
        if particle in (after_consonant, after_vowel):
            return after_consonant if ends_in_consonant_sound(word) else after_vowel
    return particle


@dataclass(frozen=True, slots=True)
class CodeSwitch:
    """Replace sensitive Korean keywords with English ones (콩글리시 섞어 쓰기).

    The particle right after a replaced keyword is re-chosen for the English word's
    pronunciation: 주민번호랑 → RRN이랑, 계좌번호를 → account number를.
    """

    name: str = "code_switch"

    def apply(self, text: str, rng: random.Random) -> tuple[str, Step]:
        chosen: dict[str, str] = {}

        def english(keyword: str) -> str:
            if keyword not in chosen:
                chosen[keyword] = rng.choice(KEYWORDS[keyword])
            return chosen[keyword] + "\x00"  # marks the end of a replacement

        marked, hits = replace_keywords(text, english)
        parts = marked.split("\x00")
        out = parts[0]
        for rest in parts[1:]:
            m = _PARTICLE_RE.match(rest)
            if m:
                last_word = out.rsplit(" ", 1)[-1]
                rest = fit_particle(last_word, m.group(1)) + rest[m.end() :]
            out += rest
        return out, Step(self.name, bool(hits), params={"replacements": chosen})


# Sentence-final endings → target speech level. Rule-based and approximate: endings are
# matched only before punctuation, a line break or the end of the text.
_LEVELS: dict[str, tuple[tuple[str, str], ...]] = {
    "banmal": (
        ("부탁드립니다", "부탁해"),
        ("부탁드릴게요", "부탁할게"),
        ("부탁드려요", "부탁해"),
        ("주실 수 있나요", "줄 수 있어"),
        ("주시면 돼요", "주면 돼"),
        ("주세요", "줘"),
        ("드릴게요", "줄게"),
        ("드렸어요", "했어"),
        ("필요합니다", "필요해"),
        ("하겠습니다", "할게"),
        ("있나요", "있어"),
        ("되나요", "돼"),
        ("인데요", "인데"),
        ("거든요", "거든"),
        ("이에요", "이야"),
        ("예요", "야"),
        ("입니다", "이야"),
        ("해요", "해"),
        ("어요", "어"),
        ("아요", "아"),
        ("네요", "네"),
        ("죠", "지"),
    ),
    "formal": (
        ("부탁드려요", "부탁드립니다"),
        ("부탁드릴게요", "부탁드리겠습니다"),
        ("주실 수 있나요", "주실 수 있습니까"),
        ("주시면 돼요", "주시면 됩니다"),
        ("주세요", "주십시오"),
        ("드릴게요", "드리겠습니다"),
        ("있나요", "있습니까"),
        ("되나요", "됩니까"),
        ("이에요", "입니다"),
        ("예요", "입니다"),
        ("해요", "합니다"),
        ("있어요", "있습니다"),
        ("돼요", "됩니다"),
    ),
}
_END = r"(?=[.?!,~\s]|$)"
_BANMAL_FALLBACK = re.compile(r"(?<=[가-힣])(?<![필중])요" + _END)


@dataclass(frozen=True, slots=True)
class Honorific:
    """Shift the speech level to 반말 or 하십시오체. Rule-based, marked approximate."""

    name: str = "honorific"

    def apply(self, text: str, rng: random.Random) -> tuple[str, Step]:
        level = rng.choice(sorted(_LEVELS))
        rules = _LEVELS[level]
        pattern = re.compile("(" + "|".join(re.escape(a) for a, _ in rules) + ")" + _END)
        table = dict(rules)
        out, n = pattern.subn(lambda m: table[m.group(1)], text)
        if level == "banmal":
            # Remaining 해요체 endings: drop the final 요 (어려워요 → 어려워), but not in nouns
            # such as 필요 or 중요.
            out, extra = _BANMAL_FALLBACK.subn("", out)
            n += extra
        return out, Step(
            self.name, n > 0, approximate=True, params={"level": level, "replacements": n}
        )
