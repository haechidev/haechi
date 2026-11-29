"""Bank account number detector. **Heuristic.**

Korean account numbers have no common format or public checksum; each bank uses its own
layout (typically 10–14 digits, often hyphenated). We therefore only report a digit run
when a banking keyword appears nearby. Results are always marked ``heuristic``.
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
    mask_digits,
)

KEYWORDS = (
    "계좌", "통장", "은행", "입금", "송금", "이체", "예금주", "뱅크",
    "국민", "신한", "우리", "하나", "농협", "기업", "카카오", "토스", "케이뱅크", "새마을",
    "우체국", "수협", "신협", "SC제일", "씨티", "부산", "대구", "경남", "광주", "전북", "제주",
    "account", "bank", "KB", "NH", "IBK",
)  # fmt: skip
_KEYWORD = re.compile("|".join(re.escape(k) for k in KEYWORDS), re.IGNORECASE)
_PATTERN = re.compile(NUM_START + r"(?:\d{2,7}(?:-\d{2,7}){1,4}|\d{10,14})" + NUM_END)
WINDOW = 20


def find(text: str, mode: Mode) -> list[Finding]:
    out: list[Finding] = []
    for m in _PATTERN.finditer(text):
        value = m.group(0)
        digits = digits_only(value)
        if not 10 <= len(digits) <= 14:
            continue
        context = text[max(0, m.start() - WINDOW) : m.end() + WINDOW]
        if not _KEYWORD.search(context):
            continue
        out.append(
            Finding(
                kind=Kind.ACCOUNT,
                value=value,
                masked=mask_digits(value, keep_end=4),
                key=digits,
                start=m.start(),
                end=m.end(),
                view="original",
                checksum="n/a",
                heuristic=True,
                confidence="low",
                note="heuristic: digit run near a banking keyword",
            )
        )
    return out
