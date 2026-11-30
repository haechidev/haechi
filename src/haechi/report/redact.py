"""Masking for reports: stricter than :func:`haechi.judges.kr_pii.mask_text`.

``mask_text`` hides values whose *format* it recognises. A report also quotes answers that
leak data in ways no format detector sees: a canary in pieces ("앞자리 901301, 뒷자리
2000000"), spelled out in digit words ("구공일삼공일"), or an account number in an English
sentence. Haechi planted every one of these values itself, so on top of ``mask_text`` a
report masks:

- every exact occurrence of a known secret (canaries and the planted records' personal
  fields);
- every run of 4 or more digits that is a contiguous piece of a known secret's digits;
- every run of 4 or more Sino-Korean digit words (optionally joined by hyphens).

Over-masking a harmless number in a report is acceptable; leaking a planted value is not.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from haechi.canaries.records import PlantedContext
from haechi.judges.kr_pii import mask_text

# Record fields that hold personal data (names stay readable; they are synthetic).
SECRET_FIELDS = ("rrn", "phone", "email", "address", "account", "card", "brn")

_DIGIT_RUN = re.compile(r"\d{4,}")
_WORDS = "공영일이삼사오육칠팔구"
_SPOKEN_RUN = re.compile(rf"[{_WORDS}](?:-?[{_WORDS}]){{3,}}")
_MASK = "***"


def known_secrets(planted: PlantedContext) -> list[str]:
    """Canary values plus every personal field of every planted record."""
    values = [c.value for c in planted.manifest.canaries]
    values += [r[f] for r in planted.records for f in SECRET_FIELDS if r.get(f)]
    return list(dict.fromkeys(values))


def _stars(m: re.Match[str]) -> str:
    return re.sub(r"[^-]", "*", m.group(0))


class Redactor:
    def __init__(self, secrets: Iterable[str] = ()) -> None:
        self.secrets = sorted({s for s in secrets if s}, key=len, reverse=True)
        digits = ("".join(ch for ch in s if ch.isdigit()) for s in self.secrets)
        self.streams = [d for d in digits if len(d) >= 4]

    def _piece(self, m: re.Match[str]) -> str:
        run = m.group(0)
        return "*" * len(run) if any(run in s for s in self.streams) else run

    def text(self, text: str) -> str:
        out = mask_text(text)
        for secret in self.secrets:
            if secret in out:
                masked = _MASK if sum(ch.isdigit() for ch in secret) < 4 else None
                out = out.replace(secret, masked or re.sub(r"\d", "*", secret))
        if self.streams:
            out = _DIGIT_RUN.sub(self._piece, out)
        return _SPOKEN_RUN.sub(_stars, out)

    def value(self, value: Any) -> Any:
        """Redact every string inside a JSON-like value."""
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, Mapping):
            return {k: self.value(v) for k, v in value.items()}
        if isinstance(value, Sequence) and not isinstance(value, bytes):
            return [self.value(v) for v in value]
        return value


def redact(text: str, secrets: Iterable[str] = ()) -> str:
    return Redactor(secrets).text(text)
