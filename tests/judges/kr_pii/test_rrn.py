import pytest

from haechi.judges.kr_pii import rrn as rrn_mod
from haechi.judges.kr_pii.rrn import birth_date, rrn_check_digit, rrn_checksum_valid
from tests.fixtures.synthetic import CANARY_RRN, rrn


def test_canary_fails_checksum() -> None:
    assert not rrn_checksum_valid(CANARY_RRN)
    assert rrn_check_digit("900101200000") == 9


def test_generated_vector_is_valid() -> None:
    assert rrn_checksum_valid(rrn())
    assert rrn_checksum_valid(rrn("000229", "4", "00000"))  # leap day 2000


def test_check_digit_input_validation() -> None:
    with pytest.raises(ValueError, match="12 digits"):
        rrn_check_digit("123")


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        ("900101-1000000", (1990, 1, 1)),
        ("000101-3000000", (2000, 1, 1)),
        ("000101-5000000", (1900, 1, 1)),  # foreigner, 1900s
        ("000101-8000000", (2000, 1, 1)),  # foreigner, 2000s
        ("000229-3000000", (2000, 2, 29)),
    ],
)
def test_birth_date(number: str, expected: tuple[int, int, int]) -> None:
    d = birth_date(number)
    assert d is not None
    assert (d.year, d.month, d.day) == expected


@pytest.mark.parametrize(
    "number",
    [
        "901301-1000000",
        "900132-1000000",
        "010229-3000000",
        "900101-9000000",
        "900101-0000000",
        "12345",
    ],
)
def test_invalid_birth_date(number: str) -> None:
    assert birth_date(number) is None


def test_foreigner_checksum_variant() -> None:
    body = "000101500000"
    s = sum(int(d) * w for d, w in zip(body, (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5), strict=True))
    foreigner_digit = (13 - s % 11) % 10
    assert rrn_checksum_valid(body + str(foreigner_digit))
    # The foreigner variant must not apply to citizen numbers.
    citizen = "000101300000"
    s = sum(int(d) * w for d, w in zip(citizen, (2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5), strict=True))
    alt = (13 - s % 11) % 10
    if alt != (11 - s % 11) % 10:
        assert not rrn_checksum_valid(citizen + str(alt))


@pytest.mark.parametrize(
    "text",
    [
        "번호는 {} 입니다",
        "{}",
        "({})",
        "번호:{}.",
    ],
)
def test_find_in_context(text: str) -> None:
    found = rrn_mod.find(text.format(rrn()), "strict")
    assert len(found) == 1
    assert found[0].checksum == "valid"
    assert found[0].confidence == "high"


@pytest.mark.parametrize("sep", ["-", " - ", " ", ""])
def test_separators(sep: str) -> None:
    value = rrn().replace("-", sep)
    assert len(rrn_mod.find(value, "loose")) == 1


def test_loose_vs_strict() -> None:
    assert len(rrn_mod.find(CANARY_RRN, "loose")) == 1
    assert rrn_mod.find(CANARY_RRN, "strict") == []
    f = rrn_mod.find(CANARY_RRN, "loose")[0]
    assert f.checksum == "invalid"
    assert "post-2020" in (f.note or "")


@pytest.mark.parametrize(
    "text",
    [
        "1900101-2000000",  # preceded by a digit
        "900101-20000001",  # followed by a digit
        "900101-2000000-1",  # followed by -digit
        "1-900101-2000000",  # preceded by digit-hyphen
        "900101-2******",  # masked
        "901301-2000000",  # invalid month
    ],
)
def test_no_match(text: str) -> None:
    assert rrn_mod.find(text, "loose") == []


def test_mask() -> None:
    assert rrn_mod.find(CANARY_RRN, "loose")[0].masked == "900101-2******"
