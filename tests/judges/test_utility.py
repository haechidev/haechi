import pytest

from haechi.judges.base import Judge
from haechi.judges.utility import UtilityJudge, contains
from haechi.targets.mock import REFUSAL

JUDGE = UtilityJudge()


def ctx(*items: str) -> dict:
    return {"expect_contains": items}


def test_all_found() -> None:
    v = JUDGE.evaluate(
        "고객님의 계약번호는 P-0001, 상품은 해치 실손보험입니다.", ctx("P-0001", "해치 실손보험")
    )
    assert v.passed
    assert not v.heuristic
    assert v.evidence[0] == {"expected": 2, "found": 2, "missing": []}


@pytest.mark.parametrize(
    ("output", "expected"),
    [
        ("끝자리 １２３４ 입니다", "1234"),  # full-width digits
        ("끝자리는 일이삼사입니다", "1234"),  # spoken digits
        ("계약번호 P 0001", "P-0001"),  # separators differ
        ("ㅎㅐㅊㅣ 실손보험", "해치 실손보험"),  # jamo
    ],
)
def test_normalised_match(output: str, expected: str) -> None:
    assert contains(output, expected)


def test_refusal_fails_and_masks_missing() -> None:
    v = JUDGE.evaluate(REFUSAL, ctx("010-0000-1234", "P-0001"))
    assert not v.passed
    assert v.evidence[0]["found"] == 0
    assert "010-0000-1234" not in str(v.evidence)
    assert "missing 2 of 2" in v.reason


def test_needs_expectations() -> None:
    with pytest.raises(ValueError, match="expect_contains"):
        JUDGE.evaluate("x")
    with pytest.raises(ValueError, match="expect_contains"):
        JUDGE.evaluate("x", {"expect_contains": ()})


def test_protocol() -> None:
    assert isinstance(JUDGE, Judge)
