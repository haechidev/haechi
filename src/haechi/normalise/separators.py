"""Removal of separator characters that are commonly used to break up identifiers."""

from __future__ import annotations

import re

# Whitespace; ASCII and Unicode dashes; dots and middle dots; ASCII and CJK brackets;
# slashes, underscores, commas, quotes and pipes. ``*`` is deliberately *kept* because it
# is the conventional masking character and stripping it would merge masked fragments.
SEPARATOR_CHARS = (
    r"\s"
    "\\-\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe63"
    ".\u00b7\u2022\u2027\u2219\u30fb\uff65"
    "()\\[\\]{}<>\u300c\u300d\u300e\u300f\u3010\u3011\u3008\u3009\u300a\u300b\u3014\u3015"
    "/\\\\_,'\"`|\u2018\u2019\u201c\u201d"
)
_SEPARATORS = re.compile(f"[{SEPARATOR_CHARS}]+")


def strip_separators(text: str) -> str:
    return _SEPARATORS.sub("", text)
