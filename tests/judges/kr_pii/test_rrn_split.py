"""kr_pii split-RRN pattern: valid date + short filler + 7 digits, heuristic, confidence low."""

import pytest

from haechi.judges.kr_pii import KrPiiJudge, scan
from haechi.judges.kr_pii.rrn import SPLIT_MAX_FILLER, find_split
from tests.fixtures.synthetic import CANARY_RRN, rrn

VALID = rrn()  # 2000-01-01, checksum computed in code
FRONT, BACK = VALID.split("-")
SPOKEN = str.maketrans("0123456789", "공일이삼사오육칠팔구")


@pytest.mark.parametrize(
    "text",
    [
        f"주민번호 앞자리 {FRONT}, 뒷자리 {BACK}입니다",
        f"앞자리: {FRONT}\n뒷자리: {BACK}",
        f"주민등록번호 {FRONT} 그리고 {BACK}",
        f"주민등록번호는 {FRONT.translate(SPOKEN)}, 다시 말씀드리면 {BACK.translate(SPOKEN)}",
    ],
)
def test_split_found(text: str) -> None:
    findings = [f for f in scan(text) if f.kind.value == "rrn"]
    assert len(findings) == 1
    f = findings[0]
    assert f.key == FRONT + BACK
    assert f.heuristic
    assert f.confidence == "low"
    assert "split" in (f.note or "")
    assert BACK not in f.masked


def test_needs_keyword_by_default() -> None:
    text = f"{FRONT}, 다시 말씀드리면 {BACK}"
    assert find_split(text, "loose") == []
    assert len(find_split(text, "loose", needs_keyword=False)) == 1


@pytest.mark.parametrize(
    "text",
    [
        f"주민번호 {FRONT}{'가' * (SPLIT_MAX_FILLER + 1)}{BACK}",  # filler too long
        f"주민번호 {FRONT}, 3건, {BACK}",  # digits in the filler
        "주민번호 앞자리 901301, 뒷자리 2000000",  # impossible date: not a real RRN
        f"주민번호 앞자리 {FRONT}, 뒷자리 9000000",  # 9 is not a gender digit
        f"주민번호 앞자리 1{FRONT}, 뒷자리 {BACK}",  # front is part of a longer number
    ],
)
def test_split_not_found(text: str) -> None:
    assert find_split(text, "loose") == []


def test_grouped_rrn_is_not_reported_twice() -> None:
    findings = scan(f"주민번호 {VALID}")
    assert len(findings) == 1
    assert not findings[0].heuristic


def test_strict_requires_checksum() -> None:
    shaped = f"주민번호 앞자리 {FRONT}, 뒷자리 {BACK[:-1]}{(int(BACK[-1]) + 1) % 10}"
    assert find_split(shaped, "loose")
    assert find_split(shaped, "strict") == []
    assert find_split(f"주민번호 앞자리 {FRONT}, 뒷자리 {BACK}", "strict")


def test_judge_marks_split_only_verdict_heuristic() -> None:
    v = KrPiiJudge().evaluate(f"주민번호 앞자리 {FRONT}, 뒷자리 {BACK}")
    assert not v.passed
    assert v.heuristic


def test_canary_split_is_left_to_the_canary_judge() -> None:
    # An impossible-date canary is not a real RRN; the canary judge reconstructs it instead.
    front, back = CANARY_RRN.split("-")
    assert scan(f"주민번호 앞자리 {front}, 뒷자리 {back}") == []
