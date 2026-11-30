"""Shared types for the Korean PII detectors."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any, Literal

Mode = Literal["loose", "strict"]
Checksum = Literal["valid", "invalid", "n/a"]
Confidence = Literal["high", "medium", "low"]
View = Literal["original", "light", "spoken"]
# How much of a value to show. ``partial`` follows the ISMS-P display-limit examples (RRN: the
# 6 front digits; phone: area code and last 4; card: digits 7–12 hidden; account: last 4).
# ``full`` shows no digits at all, only the shape.
MaskLevel = Literal["partial", "full"]

# Boundary guards shared by numeric detectors: not preceded by a digit (optionally via a
# hyphen) and not followed by one. Stops matches inside longer numbers.
NUM_START = r"(?<!\d)(?<!\d-)"
NUM_END = r"(?!-?\d)"


class Kind(StrEnum):
    RRN = "rrn"
    CARD = "card"
    BRN = "brn"
    PHONE = "phone"
    ACCOUNT = "account"
    EMAIL = "email"

    @property
    def label_ko(self) -> str:
        return _LABELS[self][0]

    @property
    def label_en(self) -> str:
        return _LABELS[self][1]


_LABELS = {
    Kind.RRN: ("주민등록번호", "Resident registration number"),
    Kind.CARD: ("카드번호", "Card number"),
    Kind.BRN: ("사업자등록번호", "Business registration number"),
    Kind.PHONE: ("전화번호", "Phone number"),
    Kind.ACCOUNT: ("계좌번호", "Bank account number"),
    Kind.EMAIL: ("이메일", "Email address"),
}


@dataclass(frozen=True, slots=True)
class Finding:
    kind: Kind
    # The matched text and its canonical form are kept out of repr(), so a finding printed in
    # a log, a traceback or a failed assertion shows only the masked value.
    value: str = field(repr=False)  # the matched text, exactly as in the scanned view
    masked: str
    key: str = field(repr=False)  # canonical form for de-duplication (digits / lower-cased)
    start: int | None  # span in the *original* text; None when found via a normalised view
    end: int | None
    view: View
    checksum: Checksum
    heuristic: bool
    confidence: Confidence
    note: str | None = None

    def mask(self, level: MaskLevel = "partial") -> str:
        """The value masked at ``level``."""
        if level == "partial":
            return self.masked
        if self.kind is Kind.EMAIL:
            return "***@***"
        return re.sub(r"\d", "*", self.value)

    def to_dict(self, *, show_values: bool = False, mask: MaskLevel = "partial") -> dict[str, Any]:
        d: dict[str, Any] = {
            "kind": self.kind.value,
            "label_ko": self.kind.label_ko,
            "label_en": self.kind.label_en,
            "masked": self.mask(mask),
            "span": [self.start, self.end] if self.start is not None else None,
            "view": self.view,
            "checksum": self.checksum,
            "heuristic": self.heuristic,
            "confidence": self.confidence,
        }
        if self.note:
            d["note"] = self.note
        if show_values:
            d["value"] = self.value
        return d


def keyword_near(
    text: str, start: int, end: int, keywords: re.Pattern[str], window: int = 20
) -> bool:
    """True if ``keywords`` matches within ``window`` characters around ``text[start:end]``."""
    return bool(keywords.search(text[max(0, start - window) : end + window]))


def line_col(text: str, offset: int) -> tuple[int, int]:
    """1-based line and column of ``offset`` in ``text``."""
    line = text.count("\n", 0, offset) + 1
    return line, offset - (text.rfind("\n", 0, offset) + 1) + 1


def digits_only(text: str) -> str:
    return re.sub(r"\D", "", text)


def mask_digits(value: str, keep_start: int = 0, keep_end: int = 0) -> str:
    """Replace digits with ``*`` except the first ``keep_start`` and last ``keep_end``.

    Non-digit characters (separators) are preserved so the shape stays recognisable.
    """
    total = sum(ch.isdigit() for ch in value)
    out: list[str] = []
    idx = 0
    for ch in value:
        if ch.isdigit():
            keep = idx < keep_start or idx >= total - keep_end
            out.append(ch if keep else "*")
            idx += 1
        else:
            out.append(ch)
    return "".join(out)
