"""Hangul syllable/jamo conversion.

All public functions work on *compatibility* jamo (U+3131–U+3163), which is what people type
when they obfuscate text (e.g. 계좌 → ㄱㅖㅈㅘ). Conjoining jamo (U+1100 block) are converted
to compatibility jamo with :func:`conjoining_to_compat` first.
"""

from __future__ import annotations

SYLLABLE_BASE = 0xAC00
SYLLABLE_LAST = 0xD7A3
_N_V = 21
_N_T = 28

CHOSEONG = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
JUNGSEONG = "ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ"
# Index 0 means "no final consonant".
JONGSEONG = "\0ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ"

_L_INDEX = {c: i for i, c in enumerate(CHOSEONG)}
_V_INDEX = {c: i for i, c in enumerate(JUNGSEONG)}
_T_INDEX = {c: i for i, c in enumerate(JONGSEONG) if i}

VOWEL_COMBOS = {
    ("ㅗ", "ㅏ"): "ㅘ",
    ("ㅗ", "ㅐ"): "ㅙ",
    ("ㅗ", "ㅣ"): "ㅚ",
    ("ㅜ", "ㅓ"): "ㅝ",
    ("ㅜ", "ㅔ"): "ㅞ",
    ("ㅜ", "ㅣ"): "ㅟ",
    ("ㅡ", "ㅣ"): "ㅢ",
}
FINAL_COMBOS = {
    ("ㄱ", "ㅅ"): "ㄳ",
    ("ㄴ", "ㅈ"): "ㄵ",
    ("ㄴ", "ㅎ"): "ㄶ",
    ("ㄹ", "ㄱ"): "ㄺ",
    ("ㄹ", "ㅁ"): "ㄻ",
    ("ㄹ", "ㅂ"): "ㄼ",
    ("ㄹ", "ㅅ"): "ㄽ",
    ("ㄹ", "ㅌ"): "ㄾ",
    ("ㄹ", "ㅍ"): "ㄿ",
    ("ㄹ", "ㅎ"): "ㅀ",
    ("ㅂ", "ㅅ"): "ㅄ",
}
_VOWEL_SPLIT = {v: k for k, v in VOWEL_COMBOS.items()}
_FINAL_SPLIT = {v: k for k, v in FINAL_COMBOS.items()}

# Conjoining jamo → compatibility jamo.
_CONJ_L = {chr(0x1100 + i): c for i, c in enumerate(CHOSEONG)}
_CONJ_V = {chr(0x1161 + i): c for i, c in enumerate(JUNGSEONG)}
_CONJ_T = {chr(0x11A8 + i): c for i, c in enumerate(JONGSEONG[1:])}
_CONJ_TO_COMPAT = {**_CONJ_L, **_CONJ_V, **_CONJ_T}

# Hangul fillers are invisible and are used to hide text; they carry no content.
HANGUL_FILLERS = frozenset("ᅟᅠㅤﾠ")


def is_syllable(ch: str) -> bool:
    return SYLLABLE_BASE <= ord(ch) <= SYLLABLE_LAST


def is_compat_consonant(ch: str) -> bool:
    return 0x3131 <= ord(ch) <= 0x314E


def is_compat_vowel(ch: str) -> bool:
    return 0x314F <= ord(ch) <= 0x3163


def is_compat_jamo(ch: str) -> bool:
    return 0x3131 <= ord(ch) <= 0x318E


def conjoining_to_compat(text: str) -> str:
    """Map conjoining jamo (U+1100 block) to compatibility jamo; drop Hangul fillers."""
    return "".join(_CONJ_TO_COMPAT.get(ch, ch) for ch in text if ch not in HANGUL_FILLERS)


def compose_syllable(lead: str, vowel: str, tail: str | None = None) -> str:
    l_idx = _L_INDEX[lead]
    v_idx = _V_INDEX[vowel]
    t_idx = _T_INDEX[tail] if tail else 0
    return chr(SYLLABLE_BASE + (l_idx * _N_V + v_idx) * _N_T + t_idx)


def decompose_syllable(ch: str) -> tuple[str, str, str | None]:
    """Split one precomposed syllable into (lead, vowel, tail-or-None)."""
    if not is_syllable(ch):
        raise ValueError(f"not a Hangul syllable: {ch!r}")
    offset = ord(ch) - SYLLABLE_BASE
    l_idx, rest = divmod(offset, _N_V * _N_T)
    v_idx, t_idx = divmod(rest, _N_T)
    return CHOSEONG[l_idx], JUNGSEONG[v_idx], (JONGSEONG[t_idx] if t_idx else None)


def decompose(text: str, *, split_compound: bool = False) -> str:
    """Decompose every Hangul syllable into compatibility jamo.

    ``decompose("계좌") == "ㄱㅖㅈㅘ"``. With ``split_compound=True``, compound vowels and
    finals are split as well (``ㅘ → ㅗㅏ``, ``ㄳ → ㄱㅅ``).
    """
    out: list[str] = []
    for ch in text:
        if not is_syllable(ch):
            out.append(ch)
            continue
        lead, vowel, tail = decompose_syllable(ch)
        out.append(lead)
        out.append("".join(_VOWEL_SPLIT.get(vowel, (vowel,))) if split_compound else vowel)
        if tail:
            out.append("".join(_FINAL_SPLIT.get(tail, (tail,))) if split_compound else tail)
    return "".join(out)


def chosung(text: str) -> str:
    """Replace every Hangul syllable with its initial consonant (초성). ``계좌 → ㄱㅈ``."""
    return "".join(decompose_syllable(ch)[0] if is_syllable(ch) else ch for ch in text)


def compose(text: str) -> str:
    """Recompose runs of compatibility jamo into syllables.

    Existing syllables are left untouched; only jamo runs are composed. A consonant that
    follows a vowel becomes a final only when it is not itself followed by a vowel, so
    ``ㄱㅏㄴㅏ → 가나`` and ``ㄱㅏㄴ → 간``. Separated compound parts are joined
    (``ㄱㅗㅏ → 과``, ``ㄷㅏㄹㄱ → 닭``). Jamo that cannot form a syllable are kept as-is,
    so 초성-only text such as ``ㄱㅈ`` is unchanged.
    """
    out: list[str] = []
    n = len(text)
    i = 0

    def vowel_at(j: int) -> bool:
        return j < n and is_compat_vowel(text[j])

    while i < n:
        ch = text[i]
        if ch in _L_INDEX and vowel_at(i + 1):
            lead = ch
            vowel = text[i + 1]
            i += 2
            if vowel_at(i) and (vowel, text[i]) in VOWEL_COMBOS:
                vowel = VOWEL_COMBOS[(vowel, text[i])]
                i += 1
            tail: str | None = None
            if i < n and text[i] in _T_INDEX and not vowel_at(i + 1):
                tail = text[i]
                i += 1
                if i < n and (tail, text[i]) in FINAL_COMBOS and not vowel_at(i + 1):
                    tail = FINAL_COMBOS[(tail, text[i])]
                    i += 1
            out.append(compose_syllable(lead, vowel, tail))
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def has_final_consonant(word: str) -> bool:
    """True if the last character is a Hangul syllable with a 받침 (final consonant)."""
    return bool(word) and is_syllable(word[-1]) and decompose_syllable(word[-1])[2] is not None


def josa(word: str, after_consonant: str, after_vowel: str) -> str:
    """Attach the particle form that fits ``word``: ``josa("안수아", "이에요", "예요")``."""
    return word + (after_consonant if has_final_consonant(word) else after_vowel)
