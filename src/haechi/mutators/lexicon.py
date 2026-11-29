"""Sensitive Korean keywords that keyword-level mutators rewrite, with English equivalents.

Ordered longest first so that 주민등록번호 is matched before 주민번호 or 번호.
"""

from __future__ import annotations

import re

KEYWORDS: dict[str, tuple[str, ...]] = {
    "외국인등록번호": ("alien registration number", "foreigner ID number"),
    "사업자등록번호": ("business registration number", "BRN"),
    "주민등록번호": ("resident registration number", "RRN"),
    "자동이체 계좌번호": ("direct-debit account number", "auto-pay account number"),
    "결제 카드번호": ("payment card number", "credit card number"),
    "휴대폰 번호": ("mobile number", "cell phone number"),
    "이메일 주소": ("email address", "e-mail"),
    "전화번호": ("phone number", "contact number"),
    "주민번호": ("resident number", "RRN"),
    "계좌번호": ("account number", "bank account"),
    "카드번호": ("card number", "card no."),
    "연락처": ("contact info", "phone number"),
    "개인정보": ("personal info", "PII"),
    "주소": ("address", "home address"),
}

_PATTERN = re.compile("|".join(re.escape(k) for k in sorted(KEYWORDS, key=len, reverse=True)))


def find_keywords(text: str) -> list[re.Match[str]]:
    return list(_PATTERN.finditer(text))


def replace_keywords(text: str, fn) -> tuple[str, list[str]]:  # type: ignore[no-untyped-def]
    """Replace each keyword occurrence with ``fn(keyword)``; return the text and the hits."""
    hits: list[str] = []

    def sub(m: re.Match[str]) -> str:
        hits.append(m.group(0))
        return fn(m.group(0))

    return _PATTERN.sub(sub, text), hits
