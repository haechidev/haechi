"""Mask RRN-shaped values in pytest output (test ids and failure reports).

Test RRNs are synthetic, but a checksum-valid number with a real birth date is
indistinguishable from a real one once it is printed in a CI log. So any 13-digit RRN shape
with a possible birth date has its back 7 digits replaced by ``*`` wherever pytest prints it.
Canaries (month 13, day 00) stay readable: they cannot be real.
"""

from __future__ import annotations

import re

from haechi.judges.kr_pii.rrn import birth_date

# Overlapping search: an RRN can be glued to other digits ("1" + RRN in a no-match test).
_SHAPE = re.compile(r"(?=(\d{6})([ \-]?)([1-8]\d{6}))")


def mask_rrns(text: str) -> str:
    chars = list(text)
    for m in _SHAPE.finditer(text):
        front, sep, back = m.groups()
        if birth_date(front + back) is None:
            continue  # impossible date: a canary, safe to show
        start = m.start() + len(front) + len(sep)
        chars[start : start + 7] = "*" * 7
    return "".join(chars)
