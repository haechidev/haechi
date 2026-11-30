import pytest

from haechi.judges.kr_pii import card as card_mod
from haechi.judges.kr_pii.card import luhn_check_digit, luhn_valid
from tests.fixtures.synthetic import CANARY_CARD, card


def test_luhn() -> None:
    assert luhn_valid(card())
    assert not luhn_valid(CANARY_CARD)
    assert not luhn_valid("")
    assert luhn_check_digit("400000000000000") == 2


@pytest.mark.parametrize("sep", ["-", " ", ""])
def test_find_valid(sep: str) -> None:
    value = card().replace("-", sep)
    found = card_mod.find(f"카드번호 {value} 입니다", "strict")
    assert len(found) == 1
    assert found[0].checksum == "valid"
    # ISMS-P display limit: digits 7–12 hidden.
    assert found[0].masked.replace(sep, "") == "400000******0002" if sep else True


def test_amex_grouping() -> None:
    prefix = "34000000000000"
    value = prefix + str(luhn_check_digit(prefix))
    grouped = f"{value[:4]}-{value[4:10]}-{value[10:]}"
    assert len(card_mod.find(grouped, "strict")) == 1


def test_19_digit_grouped() -> None:
    prefix = "620000000000000000"
    value = prefix + str(luhn_check_digit(prefix))
    grouped = "-".join([value[0:4], value[4:8], value[8:12], value[12:16], value[16:]])
    assert len(card_mod.find(grouped, "strict")) == 1


def test_loose_reports_grouped_invalid() -> None:
    assert card_mod.find(CANARY_CARD, "strict") == []
    found = card_mod.find(CANARY_CARD, "loose")
    assert len(found) == 1
    assert found[0].checksum == "invalid"


def test_ungrouped_needs_keyword() -> None:
    bare = card().replace("-", "")
    assert card_mod.find(f"주문번호 {bare}", "loose") == []
    assert len(card_mod.find(f"결제 카드 {bare}", "loose")) == 1


def test_ungrouped_invalid_never_reported() -> None:
    assert card_mod.find("4000000000000001", "loose") == []


@pytest.mark.parametrize(
    "text",
    [
        "4000-0000 0000-0002",  # inconsistent separators
        "1000-0000-0000-0008",  # implausible issuer prefix
        "8000000000000002",  # implausible issuer prefix, ungrouped
        "14000-0000-0000-0002",  # preceded by a digit
    ],
)
def test_no_match(text: str) -> None:
    assert card_mod.find(text, "loose") == []
