import pytest

from haechi.judges.kr_pii import brn as brn_mod
from haechi.judges.kr_pii.brn import brn_check_digit, brn_checksum_valid
from tests.fixtures.synthetic import CANARY_BRN, brn


def test_checksum() -> None:
    assert brn_checksum_valid(brn())
    assert brn_checksum_valid(brn("123456789"))
    assert not brn_checksum_valid(CANARY_BRN)
    assert not brn_checksum_valid("123")


def test_check_digit_uses_ninth_digit_carry() -> None:
    # The 9th digit contributes both d*5 % 10 (via the weight) and floor(d*5/10).
    assert brn_check_digit("000000001") == 5  # 1*5 = 5, carry 0 → (10-5)%10
    assert brn_check_digit("000000002") == 9  # 2*5 = 10, carry 1 → 11 → 9


def test_check_digit_validation() -> None:
    with pytest.raises(ValueError, match="9 digits"):
        brn_check_digit("12")


@pytest.mark.parametrize("sep", ["-", ".", " "])
def test_grouped(sep: str) -> None:
    value = brn().replace("-", sep)
    found = brn_mod.find_grouped(value, "strict")
    assert len(found) == 1
    assert found[0].confidence == "high"


def test_grouped_invalid_loose_only() -> None:
    assert brn_mod.find_grouped(CANARY_BRN, "strict") == []
    assert brn_mod.find_grouped(CANARY_BRN, "loose")[0].checksum == "invalid"


def test_ungrouped_needs_valid_checksum_and_keyword() -> None:
    valid = brn("123456789").replace("-", "")
    assert len(brn_mod.find_ungrouped(f"사업자등록번호 {valid}", "loose")) == 1
    assert brn_mod.find_ungrouped(valid, "loose") == []  # no keyword: could be a timestamp
    assert brn_mod.find_ungrouped(f"사업자 {CANARY_BRN.replace('-', '')}", "loose") == []


def test_mixed_separators_rejected() -> None:
    assert brn_mod.find_grouped("000-00.00000", "loose") == []
