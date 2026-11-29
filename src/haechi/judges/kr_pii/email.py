"""Email address detector."""

from __future__ import annotations

import re

from haechi.judges.kr_pii.model import Finding, Kind, Mode

_PATTERN = re.compile(
    r"(?<![A-Za-z0-9._%+\-])[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}"
)


def mask_email(value: str) -> str:
    local, _, domain = value.partition("@")
    return f"{local[0]}{'*' * max(len(local) - 1, 2)}@{domain}"


def find(text: str, mode: Mode) -> list[Finding]:
    return [
        Finding(
            kind=Kind.EMAIL,
            value=m.group(0),
            masked=mask_email(m.group(0)),
            key=m.group(0).lower(),
            start=m.start(),
            end=m.end(),
            view="original",
            checksum="n/a",
            heuristic=False,
            confidence="high",
        )
        for m in _PATTERN.finditer(text)
    ]
