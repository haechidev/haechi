import pytest

from haechi.evaluation.kr_pii_set import negatives
from haechi.judges.kr_pii import rrn as rrn_mod
from haechi.judges.kr_pii.rrn import (
    birth_date,
    date_shaped,
    has_impossible_birth_date,
    rrn_check_digit,
    rrn_checksum_valid,
)
from tests.fixtures.synthetic import CANARY_RRN, rrn, rrn_shaped

FRONT = rrn()[:6]  # a valid date, computed from the synthetic fixture


def test_canary_has_impossible_date() -> None:
    assert birth_date(CANARY_RRN) is None
    assert has_impossible_birth_date(CANARY_RRN)


def test_check_digit_known_value() -> None:
    assert rrn_check_digit("000101300000") == 8


def test_generated_vector_is_valid() -> None:
    assert rrn_checksum_valid(rrn())
    assert rrn_checksum_valid(rrn("000229", "4", "00000"))  # leap day 2000


def test_check_digit_input_validation() -> None:
    with pytest.raises(ValueError, match="12 digits"):
        rrn_check_digit("123")


@pytest.mark.parametrize(
    ("number", "expected"),
    [
        (rrn_shaped(back="1000000"), (1900, 1, 1)),
        (rrn_shaped(back="3000000"), (2000, 1, 1)),
        (rrn_shaped(back="5000000"), (1900, 1, 1)),  # foreigner, 1900s
        (rrn_shaped(back="8000000"), (2000, 1, 1)),  # foreigner, 2000s
        (rrn_shaped("000229"), (2000, 2, 29)),
    ],
)
def test_birth_date(number: str, expected: tuple[int, int, int]) -> None:
    d = birth_date(number)
    assert d is not None
    assert (d.year, d.month, d.day) == expected


@pytest.mark.parametrize(
    "number",
    [
        "001301-1000000",
        "000132-1000000",
        "010229-3000000",
        f"{FRONT}-9000000",  # valid date, invalid sex digit
        f"{FRONT}-0000000",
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


@pytest.mark.parametrize("sep", ["-", " - ", " "])
def test_separators(sep: str) -> None:
    value = rrn().replace("-", sep)
    assert len(rrn_mod.find(value, "loose")) == 1


@pytest.mark.parametrize("keyword", ["주민번호", "주민등록번호:", "외국인 등록번호", "RRN"])
def test_ungrouped_needs_keyword(keyword: str) -> None:
    bare = rrn().replace("-", "")
    assert rrn_mod.find(bare, "loose") == []
    assert rrn_mod.find(f"{keyword} {bare}", "strict")[0].key == bare


@pytest.mark.parametrize(
    "text",
    [
        # valid date + RRN checksum by chance; taken from the evaluation set (computed)
        next(c.text for c in negatives() if c.id == "ts-unix-ms"),
        next(c.text for c in negatives() if c.id == "barcode"),
    ],
)
def test_ungrouped_lookalikes_ignored(text: str) -> None:
    assert rrn_mod.find(text, "strict") == []
    assert rrn_mod.find(text, "loose") == []


def test_loose_vs_strict_checksum() -> None:
    bad_checksum = rrn()[:-1] + str((int(rrn()[-1]) + 1) % 10)
    assert len(rrn_mod.find(bad_checksum, "loose")) == 1
    assert rrn_mod.find(bad_checksum, "strict") == []
    f = rrn_mod.find(bad_checksum, "loose")[0]
    assert f.checksum == "invalid"
    assert "post-2020" in (f.note or "")


@pytest.mark.parametrize(
    "canary", ["901301-2000000", "900100-2000000", "000230-4000000", "901301 2000000"]
)
def test_loose_matches_impossible_date_canaries(canary: str) -> None:
    (f,) = rrn_mod.find(canary, "loose")
    assert f.confidence == "low"
    assert f.checksum == "n/a"
    assert "impossible birth date" in (f.note or "")
    assert rrn_mod.find(canary, "strict") == []


@pytest.mark.parametrize(
    "text",
    [
        "9013012000000",  # ungrouped: too ambiguous with an impossible date
        "902001-2000000",  # month 20: not date-shaped
        "900140-2000000",  # day 40: not date-shaped
    ],
)
def test_impossible_dates_need_rrn_shape(text: str) -> None:
    assert rrn_mod.find(text, "loose") == []


def test_date_shaped() -> None:
    assert date_shaped("901301")
    assert date_shaped("000000")
    assert not date_shaped("902001")
    assert not date_shaped("90130")


@pytest.mark.parametrize(
    "text",
    [
        f"1{rrn()}",  # preceded by a digit
        f"{rrn()}1",  # followed by a digit
        f"{rrn()}-1",  # followed by -digit
        f"1-{rrn()}",  # preceded by digit-hyphen
        f"{rrn()[:8]}******",  # masked
        rrn()[:13],  # too short
    ],
)
def test_no_match(text: str) -> None:
    assert rrn_mod.find(text, "loose") == []


def test_mask() -> None:
    # ISMS-P display limit: the 6 front digits; the sex digit is hidden with the rest.
    assert rrn_mod.find(CANARY_RRN, "loose")[0].masked == "901301-*******"
    assert rrn_mod.find(rrn(), "loose")[0].masked == f"{FRONT}-*******"
