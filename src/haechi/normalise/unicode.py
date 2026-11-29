"""Unicode-level clean-up: NFKC and removal of invisible characters."""

from __future__ import annotations

import re
import unicodedata

from haechi.normalise.hangul import HANGUL_FILLERS, conjoining_to_compat, is_compat_jamo

_KEEP_CONTROLS = frozenset("\t\n\r")
# Dash variants that survive NFKC; folded to ASCII hyphen-minus.
_DASHES = str.maketrans(dict.fromkeys("\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63", "-"))
_COMPAT_JAMO_RUN = re.compile("([\u3131-\u318e]+)")


def _is_invisible(ch: str) -> bool:
    if ch in HANGUL_FILLERS:
        return True
    cat = unicodedata.category(ch)
    if cat == "Cf":  # zero-width space/joiners, soft hyphen, BOM, bidi controls, tags
        return True
    if cat == "Cc":
        return ch not in _KEEP_CONTROLS
    # Variation selectors (incl. the supplementary block) carry no content.
    cp = ord(ch)
    return 0xFE00 <= cp <= 0xFE0F or 0xE0100 <= cp <= 0xE01EF


def strip_invisible(text: str) -> str:
    """Remove zero-width, format, control (except tab/newline) and Hangul filler characters."""
    return "".join(ch for ch in text if not _is_invisible(ch))


def nfkc(text: str) -> str:
    """NFKC-normalise ``text`` while keeping Hangul compatibility jamo intact.

    Plain NFKC would turn compatibility jamo (ㄱ) into conjoining jamo (ᄀ) and half-compose
    them. We protect jamo runs so :func:`haechi.normalise.hangul.compose` can compose them
    properly, and map any conjoining jamo left over after NFKC (including half-width
    jamo) back to compatibility jamo. Unicode dashes are folded to ``-``.
    """
    parts = _COMPAT_JAMO_RUN.split(text)
    out = [
        part if part and is_compat_jamo(part[0]) else unicodedata.normalize("NFKC", part)
        for part in parts
    ]
    return conjoining_to_compat("".join(out)).translate(_DASHES)
