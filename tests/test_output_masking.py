"""Valid-looking test RRNs never appear raw in pytest output."""

from __future__ import annotations

from pathlib import Path

import pytest

from haechi.judges.kr_pii import scan
from haechi.judges.kr_pii.model import Kind
from tests.fixtures.masking import mask_rrns
from tests.fixtures.synthetic import CANARY_RRN, rrn

pytest_plugins = ["pytester"]

VALID = rrn()
BACK = VALID.split("-")[1]


def test_generated_rrn_is_obviously_artificial() -> None:
    assert VALID.startswith("000101-300000")  # 2000-01-01, all-zero serial


@pytest.mark.parametrize(
    "text",
    [VALID, VALID.replace("-", ""), VALID.replace("-", " "), f"1{VALID}1", f"x {VALID} y"],
)
def test_mask_rrns_hides_the_back_half(text: str) -> None:
    masked = mask_rrns(text)
    assert BACK not in masked
    assert "*******" in masked


def test_mask_rrns_leaves_canaries_and_other_text() -> None:
    text = f"canary {CANARY_RRN}, count 1234567, phone 010-0000-1234"
    assert mask_rrns(text) == text


def test_finding_repr_hides_the_value() -> None:
    (f,) = scan(f"주민번호 {VALID}")
    assert f.kind is Kind.RRN
    assert BACK not in repr(f)
    assert f.masked in repr(f)


def test_failure_reports_and_ids_are_masked(pytester: pytest.Pytester) -> None:
    root = Path(__file__).resolve().parents[1]
    pytester.makeconftest((root / "tests/conftest.py").read_text("utf-8"))
    pytester.syspathinsert(root)
    pytester.makepyfile(
        test_leak=f'''
import pytest

V = "{VALID}"


@pytest.mark.parametrize("value", [V])
def test_compare(value):
    print("captured", value)
    assert value == "different"


def test_contains():
    assert V in ["other"]
'''
    )
    result = pytester.runpytest("-v", "-rA")
    result.assert_outcomes(failed=2)
    out = result.stdout.str()
    assert BACK not in out, "raw RRN back half in pytest output"
    assert "000101-*******" in out
