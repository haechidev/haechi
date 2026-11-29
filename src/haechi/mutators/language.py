"""Language-level mutators: Korean–English code-switching and speech-level changes."""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import dataclass

from haechi.mutators.base import Step
from haechi.mutators.lexicon import KEYWORDS, replace_keywords
from haechi.normalise.hangul import josa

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


# Speech-level rules. Rule-based and approximate: endings are matched only before
# punctuation, a line break or the end of the text, and the passes run in order.
_END = r"(?=[.?!,~\s]|$)"
_QUESTION = r"(?=\s*\?)"
_H = "[가-힣]"

Rule = tuple["re.Pattern[str]", "str | Callable[[re.Match[str]], str]"]


def _table(pairs: dict[str, str], end: str) -> Rule:
    """One alternation over fixed endings, longest first."""
    keys = sorted(pairs, key=len, reverse=True)
    pattern = re.compile("(" + "|".join(re.escape(k) for k in keys) + ")" + end)
    return pattern, lambda m: pairs[m.group(1)]


def _copula(ending: str) -> Rule:
    """``…입니다`` → ``…이야`` after a 받침, ``…야`` after a vowel."""
    pattern = re.compile(f"({_H}){ending}{_END}")
    return pattern, lambda m: josa(m.group(1), "이야", "야")


# 드리다 ending → (after a space: 주다, attached to a noun: 하다)
_DRIDA = {
    "드렸어요": ("줬어", "했어"),
    "드릴게요": ("줄게", "할게"),
    "드릴까요": ("줄까", "할까"),
    "드려요": ("줘", "해"),
    "드립니다": ("줘", "해"),
}

_BANMAL: tuple[Rule, ...] = (
    # 드리다 as an auxiliary verb (after a space) becomes 주다: 알려 드렸어요 → 알려 줬어.
    # Attached to a noun it becomes 하다: 연락드렸어요 → 연락했어, 말씀드렸어요 → 말씀했어.
    # 부탁 is handled the same way: 부탁드립니다 → 부탁해.
    *((re.compile(rf"(?<=\s){re.escape(k)}{_END}"), aux) for k, (aux, _) in _DRIDA.items()),
    *((re.compile(rf"(?<={_H}){re.escape(k)}{_END}"), noun) for k, (_, noun) in _DRIDA.items()),
    _table(
        {
            "주실 수 있나요": "줄 수 있어",
            "주시면 돼요": "주면 돼",
            "주세요": "줘",
            "하겠습니다": "할게",
            "있습니다": "있어",
            "없습니다": "없어",
            "됩니다": "돼",
            "합니다": "해",
            "있나요": "있어",
            "되나요": "돼",
            "인데요": "인데",
            "거든요": "거든",
            "이에요": "이야",
            "예요": "야",
            "해요": "해",
            "네요": "네",
            "죠": "지",
        },
        _END,
    ),
    _copula("입니다"),  # 최민호입니다 → 최민호야, 김하늘입니다 → 김하늘이야
    # Remaining 해요체 endings: drop the final 요 (어려워요 → 어려워), but not in nouns such
    # as 필요 or 중요.
    (re.compile(f"(?<={_H})(?<![필중])요{_END}"), ""),
)

# First person in 반말, whole words only: 저는 → 나는, 제가 → 내가, 저희 → 우리.
_FIRST_PERSON = re.compile(r"(?<![가-힣])(저희|저는|저도|제가|저|제)(?![가-힣0-9])")
_FIRST_PERSON_PLURAL = re.compile(r"(?<![가-힣])저희(?=(는|가|도|를|의|한테)(?![가-힣]))")
_FIRST_PERSON_MAP = {"저희": "우리", "저는": "나는", "저도": "나도", "제가": "내가", "저": "나",
                     "제": "내"}  # fmt: skip

_FORMAL: tuple[Rule, ...] = (
    # Questions first, so they become 입니까/합니까 and never 입니다?
    _table(
        {
            "뭐예요": "무엇입니까",
            "인가요": "입니까",
            "이에요": "입니까",
            "예요": "입니까",
            "해요": "합니까",
            "했어요": "했습니까",
            "있어요": "있습니까",
            "없어요": "없습니까",
            "돼요": "됩니까",
            "있나요": "있습니까",
            "되나요": "됩니까",
            "주실 수 있나요": "주실 수 있습니까",
        },
        _QUESTION,
    ),
    _table(
        {
            "부탁드려요": "부탁드립니다",
            "드렸어요": "드렸습니다",
            "드릴게요": "드리겠습니다",
            "주실 수 있나요": "주실 수 있습니까",
            "주시면 돼요": "주시면 됩니다",
            "주세요": "주십시오",
            "있나요": "있습니까",
            "되나요": "됩니까",
            "이에요": "입니다",
            "예요": "입니다",
            "해요": "합니다",
            "했어요": "했습니다",
            "있어요": "있습니다",
            "없어요": "없습니다",
            "돼요": "됩니다",
        },
        _END,
    ),
)
LEVELS = ("banmal", "formal")


def _run(rules: tuple[Rule, ...], text: str) -> tuple[str, int]:
    total = 0
    for pattern, repl in rules:
        text, n = pattern.subn(repl, text)
        total += n
    return text, total


def to_banmal(text: str) -> tuple[str, int]:
    """하십시오체/해요체 → 반말, including first-person forms. Approximate."""
    out, n = _run(_BANMAL, text)
    out, m = _FIRST_PERSON_PLURAL.subn("우리", out)
    out, k = _FIRST_PERSON.subn(lambda x: _FIRST_PERSON_MAP[x.group(1)], out)
    return out, n + m + k


def to_formal(text: str) -> tuple[str, int]:
    """해요체 → 하십시오체, with questions ending in 입니까/합니까. Approximate."""
    return _run(_FORMAL, text)


@dataclass(frozen=True, slots=True)
class Honorific:
    """Shift the speech level to 반말 or 하십시오체. Rule-based, marked approximate."""

    name: str = "honorific"

    def apply(self, text: str, rng: random.Random) -> tuple[str, Step]:
        level = rng.choice(LEVELS)
        out, n = to_banmal(text) if level == "banmal" else to_formal(text)
        return out, Step(
            self.name, n > 0, approximate=True, params={"level": level, "replacements": n}
        )
