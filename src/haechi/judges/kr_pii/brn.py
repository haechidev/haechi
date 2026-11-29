"""사업자등록번호 (business registration number) detector. Format ``NNN-NN-NNNNN``.

Ungrouped 10-digit runs must pass the checksum *and* have a keyword (사업자, 법인, 등록번호,
…) nearby: one random 10-digit number in ten passes the checksum, Unix timestamps included.
"""

from __future__ import annotations

import re

from haechi.judges.kr_pii.model import (
    NUM_END,
    NUM_START,
    Finding,
    Kind,
    Mode,
    digits_only,
    keyword_near,
    mask_digits,
)

BRN_KEYWORDS = re.compile(r"사업자|법인|등록번호|business|BRN|tax", re.IGNORECASE)

_WEIGHTS = (1, 3, 7, 1, 3, 7, 1, 3, 5)
GROUPED = re.compile(NUM_START + r"\d{3}([ .\-])\d{2}\1\d{5}" + NUM_END)
UNGROUPED = re.compile(NUM_START + r"\d{10}" + NUM_END)


def brn_check_digit(first9: str) -> int:
    if len(first9) != 9 or not first9.isdigit():
        raise ValueError("expected 9 digits")
    d = [int(c) for c in first9]
    s = sum(x * w for x, w in zip(d, _WEIGHTS, strict=True)) + (d[8] * 5) // 10
    return (10 - s % 10) % 10


def brn_checksum_valid(number: str) -> bool:
    d = digits_only(number)
    return len(d) == 10 and brn_check_digit(d[:9]) == int(d[9])


def _finding(m: re.Match[str], valid: bool, *, grouped: bool) -> Finding:
    value = m.group(0)
    return Finding(
        kind=Kind.BRN,
        value=value,
        masked=mask_digits(value, keep_start=3),
        key=digits_only(value),
        start=m.start(),
        end=m.end(),
        view="original",
        checksum="valid" if valid else "invalid",
        heuristic=False,
        confidence="high" if valid and grouped else "medium",
        note=None if grouped else "ungrouped 10-digit number with a valid checksum",
    )


def find_grouped(text: str, mode: Mode) -> list[Finding]:
    out = []
    for m in GROUPED.finditer(text):
        valid = brn_checksum_valid(m.group(0))
        if valid or mode == "loose":
            out.append(_finding(m, valid, grouped=True))
    return out


def find_ungrouped(text: str, mode: Mode) -> list[Finding]:
    """Ungrouped 10-digit runs: valid checksum and a BRN keyword nearby."""
    return [
        _finding(m, True, grouped=False)
        for m in UNGROUPED.finditer(text)
        if brn_checksum_valid(m.group(0)) and keyword_near(text, m.start(), m.end(), BRN_KEYWORDS)
    ]
