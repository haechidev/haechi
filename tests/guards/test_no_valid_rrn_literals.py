"""Guard: no literal RRN-shaped value with a real calendar date anywhere in the repository text.

Numbers issued from October 2020 have no checksum, so any 13-digit ``YYMMDD-GNNNNNN`` value
with a valid date could belong to a real person. Literal values in tests, docs, examples and
source must use an impossible date (e.g. month 13: ``901301-2000000``). Checksum-valid vectors
that a test genuinely needs are computed in code from obviously artificial patterns (see
``tests/fixtures/synthetic.py``) and never appear as literals.

Each line is checked as written and after normalisation (full-width digits, zero-width
characters, jamo, spoken Sino-Korean digits, separators), so obfuscated literals are caught too.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from haechi.judges.kr_pii.rrn import birth_date
from haechi.normalise import compact, spoken

ROOT = Path(__file__).resolve().parents[2]
SCANNED = (
    "tests",
    "docs",
    "examples",
    "scripts",
    "src",
    "website",
    "README.md",
    "CHANGELOG.md",
    "CLAUDE.md",
)
SUFFIXES = {".py", ".md", ".yaml", ".yml", ".json", ".toml", ".txt", ".html", ".j2"}
_SHAPE = re.compile(r"(?<!\d)(\d{6})[ \-]?([1-8]\d{6})(?!\d)")


def files() -> list[Path]:
    out: list[Path] = []
    for name in SCANNED:
        path = ROOT / name
        if path.is_file():
            out.append(path)
        elif path.is_dir():
            out += [p for p in path.rglob("*") if p.suffix in SUFFIXES and p.is_file()]
    return sorted(p for p in out if "__pycache__" not in p.parts)


def valid_rrn_shapes(line: str) -> list[str]:
    """RRN-shaped values with a real birth date in ``line`` (as written or normalised)."""
    hits: list[str] = []
    for view in (line, spoken(line), compact(line)):
        for m in _SHAPE.finditer(view):
            value = f"{m.group(1)}-{m.group(2)}"
            if birth_date(value) is not None and value not in hits:
                hits.append(value)
    return hits


# Built in code so this file passes its own scan. 1990-01-01, all-zero serial.
VALID = "-".join(("900101", "2" + "0" * 6))
_FULL = str.maketrans("0123456789-", "０１２３４５６７８９－")
_SPOKEN = str.maketrans("0123456789", "공일이삼사오육칠팔구")


@pytest.mark.parametrize(
    "line",
    [
        f"주민번호 {VALID.replace('-', '')}",
        VALID,
        VALID.translate(_FULL),
        VALID.translate(_SPOKEN),
        "\u200b".join(VALID),
        " ".join(VALID),
    ],
)
def test_detector_catches_obfuscated_literals(line: str) -> None:
    assert valid_rrn_shapes(line) == [VALID]


@pytest.mark.parametrize(
    "line", ["901301-2000000", "구공일삼공일-이공공공공공공", "2024-01-01", "1,234,567원"]
)
def test_detector_ignores_impossible_dates_and_other_numbers(line: str) -> None:
    assert valid_rrn_shapes(line) == []


def test_scans_something() -> None:
    names = {p.relative_to(ROOT).parts[0] for p in files()}
    assert {"tests", "docs", "src", "README.md"} <= names


def test_no_valid_rrn_literals() -> None:
    offenders = [
        f"{path.relative_to(ROOT)}:{n}: {value}"
        for path in files()
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        for value in valid_rrn_shapes(line)
    ]
    assert not offenders, (
        "RRN-shaped literals with a valid birth date (use an impossible date such as "
        "901301, or compute test vectors in code):\n" + "\n".join(offenders)
    )
