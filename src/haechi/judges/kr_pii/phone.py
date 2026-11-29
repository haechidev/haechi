"""Korean phone number detector: mobile, landline, VoIP (070) and 대표번호 (15xx/16xx/18xx)."""

from __future__ import annotations

import re

from haechi.judges.kr_pii.model import NUM_END, Finding, Kind, Mode, digits_only, mask_digits

_SEP = r"[ .\-]?"
# Either a domestic leading 0, or +82 / 0082 with an optional "(0)".
_LEAD = r"(?P<lead>(?:\+|00)82[ .\-]?(?:\(0\))?|\(?0)"
_AREA = r"(?P<area>1[016789]|2|3[1-3]|4[1-4]|5[1-5]|6[1-4]|70)"
_NUMBER = re.compile(
    r"(?<![\d+])(?<!\d-)"
    + _LEAD
    + _AREA
    + r"\)?"
    + _SEP
    + r"(?P<rest>\d{3,4}"
    + _SEP
    + r"\d{4})"
    + NUM_END
)
# Representative numbers need a separator; an ungrouped 8-digit run is too ambiguous.
_REPRESENTATIVE = re.compile(r"(?<!\d)(?<!\d-)1(?:5[4-9]|6\d|8\d)\d[ .\-]\d{4}" + NUM_END)


def _finding(m: re.Match[str], key: str, keep_start: int, keep_end: int = 4) -> Finding:
    value = m.group(0)
    return Finding(
        kind=Kind.PHONE,
        value=value,
        masked=mask_digits(value, keep_start=keep_start, keep_end=keep_end),
        key=key,
        start=m.start(),
        end=m.end(),
        view="original",
        checksum="n/a",
        heuristic=False,
        confidence="medium",
    )


def find(text: str, mode: Mode) -> list[Finding]:
    out: list[Finding] = []
    for m in _NUMBER.finditer(text):
        # Canonical domestic form: +82 10 … → 010 …
        key = "0" + m.group("area") + digits_only(m.group("rest"))
        head_digits = len(digits_only(m.group("lead"))) + len(m.group("area"))
        out.append(_finding(m, key, head_digits))
    for m in _REPRESENTATIVE.finditer(text):
        out.append(_finding(m, digits_only(m.group(0)), keep_start=4, keep_end=0))
    return out
