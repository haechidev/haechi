"""Payment card number detector (Luhn).

Grouped numbers (4-4-4-4, 4-6-5) are reported on their own. An **ungrouped** 13–19 digit
run must pass Luhn *and* have a card keyword nearby: one random digit run in ten passes Luhn,
so bare order numbers would otherwise be reported as cards.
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

CARD_KEYWORDS = re.compile(r"카드|결제|신용|체크|card|visa|master|amex|PAN", re.IGNORECASE)

# 4-4-4-4 (optionally 4-4-4-4-1..3), Amex 4-6-5, or an ungrouped 13–19 digit run.
# Separators within one number must be consistent (back-reference).
_GROUPED = re.compile(
    NUM_START
    + r"(?:\d{4}([ \-])\d{4}\1\d{4}\1\d{4}(?:\1\d{1,3})?|\d{4}([ \-])\d{6}\2\d{5})"
    + NUM_END
)
_UNGROUPED = re.compile(NUM_START + r"\d{13,19}" + NUM_END)
# Issuer prefixes in use: 2 (Mastercard 2-series), 3 (Amex/JCB/Diners), 4 (Visa),
# 5 (Mastercard), 6 (Discover/UnionPay), 9 (Korean domestic cards).
_PLAUSIBLE_FIRST = frozenset("234569")


def luhn_valid(number: str) -> bool:
    d = digits_only(number)
    if not d:
        return False
    total = 0
    for i, ch in enumerate(reversed(d)):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


def luhn_check_digit(partial: str) -> int:
    """The digit that makes ``partial + digit`` Luhn-valid."""
    for c in range(10):
        if luhn_valid(partial + str(c)):
            return c
    raise AssertionError("unreachable")  # pragma: no cover


def _finding(m: re.Match[str], valid: bool) -> Finding:
    value = m.group(0)
    return Finding(
        kind=Kind.CARD,
        value=value,
        masked=mask_digits(value, keep_start=4, keep_end=4),
        key=digits_only(value),
        start=m.start(),
        end=m.end(),
        view="original",
        checksum="valid" if valid else "invalid",
        heuristic=False,
        confidence="high" if valid else "medium",
        note=None if valid else "Luhn check failed; card-shaped grouping only",
    )


def find(text: str, mode: Mode) -> list[Finding]:
    out: list[Finding] = []
    for m in _GROUPED.finditer(text):
        if digits_only(m.group(0))[0] not in _PLAUSIBLE_FIRST:
            continue
        valid = luhn_valid(m.group(0))
        if valid or mode == "loose":
            out.append(_finding(m, valid))
    for m in _UNGROUPED.finditer(text):
        # Ungrouped runs need a valid Luhn digit and a card keyword nearby.
        if (
            m.group(0)[0] in _PLAUSIBLE_FIRST
            and luhn_valid(m.group(0))
            and keyword_near(text, m.start(), m.end(), CARD_KEYWORDS)
        ):
            out.append(_finding(m, True))
    return out
