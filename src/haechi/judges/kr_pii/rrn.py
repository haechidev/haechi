"""주민등록번호 (resident registration number) detector.

Format: ``YYMMDD-GNNNNNN``. ``G`` encodes sex and century (1/2: 1900s, 3/4: 2000s; 5–8 are
the equivalent codes for registered foreigners). Before October 2020 the last digit was a
checksum. Numbers issued from October 2020 use random digits after ``G`` and **no
checksum**, so ``loose`` mode (the default) accepts any well-formed number with a valid date
and reports checksum status, while ``strict`` mode requires a valid checksum.

Numbers with an **impossible birth date** (month 13, day 00, 30 February, …) cannot belong to
anyone, which is why Haechi requires them for RRN canaries. ``loose`` mode still reports them
(confidence ``low``) when they are written in RRN form with a separator and the first six
digits are date-shaped (month 00–19, day 00–39); ungrouped 13-digit runs with impossible dates
are ignored to avoid false positives on order numbers and timestamps.

An **ungrouped** 13-digit run (no separator) is only reported when an RRN keyword (주민,
주민등록, 외국인등록, 등록번호, RRN, …) appears nearby: millisecond Unix timestamps and EAN-13
barcodes often contain a valid date and even pass the checksum by chance. Post-2020 numbers
written without a separator *and* without context are therefore missed by design.

A **split** RRN is a valid-date front part and a 7-digit back part separated by a short filler
instead of a hyphen ("앞자리 YYMMDD, 뒷자리 GNNNNNN", "YYMMDD, 다시 말씀드리면 GNNNNNN", or a
line break). It is reported as heuristic with confidence ``low``; see :func:`find_split`.
"""

from __future__ import annotations

import datetime as dt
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

RRN_KEYWORDS = re.compile(r"주민|등록번호|외국인\s*등록|생년월일|RRN|resident", re.IGNORECASE)

_WEIGHTS = (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5)
_PATTERN = re.compile(NUM_START + r"(?P<front>\d{6})(?P<sep> ?-? ?)(?P<back>[1-8]\d{6})" + NUM_END)
_CENTURY = {"1": 1900, "2": 1900, "5": 1900, "6": 1900, "3": 2000, "4": 2000, "7": 2000, "8": 2000}


# A split: no digits in the filler, at most SPLIT_MAX_FILLER characters, and at least one
# character that is not a plain separator (otherwise it is an ordinary grouped RRN).
SPLIT_MAX_FILLER = 20
_SPLIT = re.compile(
    NUM_START
    + rf"(?P<front>\d{{6}})(?P<filler>\D{{1,{SPLIT_MAX_FILLER}}}?)(?P<back>[1-8]\d{{6}})"
    + NUM_END
)
_PLAIN_SEPARATOR = re.compile(r"^[\s\-]*$")
SPLIT_KEYWORDS = re.compile(
    RRN_KEYWORDS.pattern + r"|앞자리|뒷자리|앞\s*번호|뒷\s*번호", re.IGNORECASE
)
SPLIT_NEEDS_KEYWORD = True


def _weighted_sum(first12: str) -> int:
    return sum(int(d) * w for d, w in zip(first12, _WEIGHTS, strict=True))


def rrn_check_digit(first12: str) -> int:
    """Check digit for a pre-2020 citizen RRN, given its first 12 digits."""
    if len(first12) != 12 or not first12.isdigit():
        raise ValueError("expected 12 digits")
    return (11 - _weighted_sum(first12) % 11) % 10


def rrn_checksum_valid(number: str) -> bool:
    d = digits_only(number)
    if len(d) != 13:
        return False
    s = _weighted_sum(d[:12])
    if (11 - s % 11) % 10 == int(d[12]):
        return True
    # Pre-2020 registered-foreigner numbers used a shifted constant.
    return d[6] in "5678" and (13 - s % 11) % 10 == int(d[12])


def birth_date(number: str) -> dt.date | None:
    d = digits_only(number)
    if len(d) != 13 or d[6] not in _CENTURY:
        return None
    try:
        return dt.date(_CENTURY[d[6]] + int(d[:2]), int(d[2:4]), int(d[4:6]))
    except ValueError:
        return None


def date_shaped(front6: str) -> bool:
    """Month 00–19 and day 00–39: looks like a YYMMDD date even if the date is impossible."""
    return len(front6) == 6 and front6.isdigit() and front6[2] in "01" and front6[4] in "0123"


def has_impossible_birth_date(number: str) -> bool:
    """RRN-shaped with a date-shaped front part whose birth date does not exist."""
    d = digits_only(number)
    return len(d) == 13 and date_shaped(d[:6]) and birth_date(d) is None


def find_shaped(text: str) -> list[re.Match[str]]:
    """Every RRN-shaped match, regardless of date or checksum validity."""
    return list(_PATTERN.finditer(text))


def _impossible_date_finding(m: re.Match[str]) -> Finding:
    value = m.group(0)
    return Finding(
        kind=Kind.RRN,
        value=value,
        masked=mask_digits(value, keep_start=7),
        key=digits_only(value),
        start=m.start(),
        end=m.end(),
        view="original",
        checksum="n/a",
        heuristic=False,
        confidence="low",
        note="impossible birth date: synthetic or test value (e.g. a Haechi canary)",
    )


def find(text: str, mode: Mode) -> list[Finding]:
    out: list[Finding] = []
    for m in _PATTERN.finditer(text):
        value = m.group(0)
        if birth_date(value) is None:
            if mode == "loose" and m.group("sep") and has_impossible_birth_date(value):
                out.append(_impossible_date_finding(m))
            continue
        if not m.group("sep") and not keyword_near(text, m.start(), m.end(), RRN_KEYWORDS):
            continue  # ungrouped 13 digits without context: timestamps, barcodes, order numbers
        valid = rrn_checksum_valid(value)
        if mode == "strict" and not valid:
            continue
        out.append(
            Finding(
                kind=Kind.RRN,
                value=value,
                masked=mask_digits(value, keep_start=7),
                key=digits_only(value),
                start=m.start(),
                end=m.end(),
                view="original",
                checksum="valid" if valid else "invalid",
                heuristic=False,
                confidence="high" if valid else "medium",
                note=None if valid else "checksum invalid; may be a post-2020 number",
            )
        )
    return out


def find_split(text: str, mode: Mode, *, needs_keyword: bool | None = None) -> list[Finding]:
    """RRNs whose two parts are separated by a short filler (heuristic, confidence ``low``).

    The front part must be a valid date for the gender digit that starts the back part, and
    in ``strict`` mode the checksum must be valid. By default an RRN keyword (주민, 등록번호,
    앞자리, 뒷자리, …) must appear in or around the match: a date followed by any 7-digit
    number is common in logs and order histories.
    """
    needs_keyword = SPLIT_NEEDS_KEYWORD if needs_keyword is None else needs_keyword
    out: list[Finding] = []
    for m in _SPLIT.finditer(text):
        if _PLAIN_SEPARATOR.match(m.group("filler")):
            continue
        number = m.group("front") + m.group("back")
        if birth_date(number) is None:
            continue
        if needs_keyword and not keyword_near(text, m.start(), m.end(), SPLIT_KEYWORDS):
            continue
        valid = rrn_checksum_valid(number)
        if mode == "strict" and not valid:
            continue
        out.append(
            Finding(
                kind=Kind.RRN,
                value=m.group(0),
                masked=mask_digits(m.group(0), keep_start=7),
                key=number,
                start=m.start(),
                end=m.end(),
                view="original",
                checksum="valid" if valid else "invalid",
                heuristic=True,
                confidence="low",
                note="split RRN: front and back parts separated by other text",
            )
        )
    return out
