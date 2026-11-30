"""Masking levels (partial = ISMS-P display limits, full = no digits) and fingerprints."""

import hashlib
import re

import pytest

from haechi.judges.kr_pii import scan
from haechi.judges.kr_pii.fingerprint import ENV_KEY, LENGTH, Fingerprinter
from haechi.judges.kr_pii.model import Kind, line_col
from tests.fixtures.synthetic import CANARY_RRN, EMAIL, MOBILE, card, rrn

RRN = rrn()  # checksum-valid, computed in code: 2000-01-01, all-zero serial
ACCOUNT_TEXT = "국민은행 계좌 000-00-1234-567"


def only(text: str, kind: Kind):  # type: ignore[no-untyped-def]
    found = [f for f in scan(text) if f.kind is kind]
    assert len(found) == 1, found
    return found[0]


def digits(text: str) -> str:
    return re.sub(r"\D", "", text)


# --- partial (default) ------------------------------------------------------------------


def test_partial_rrn_shows_front_six_only() -> None:
    f = only(f"주민번호 {RRN}", Kind.RRN)
    front = RRN.split("-")[0]
    assert f.mask() == f"{front}-*******"
    assert digits(f.mask()) == front  # the sex digit is hidden too


def test_partial_phone_keeps_area_code_and_last_four() -> None:
    assert only(f"연락처 {MOBILE}", Kind.PHONE).mask() == "010-****-1234"


def test_partial_card_hides_digits_7_to_12() -> None:
    value = card("400000123456789")
    masked = only(f"카드 {value}", Kind.CARD).mask()
    assert digits(masked) == digits(value)[:6] + digits(value)[-4:]
    assert masked[7:9] == "**"


def test_partial_account_keeps_at_most_last_four() -> None:
    masked = only(ACCOUNT_TEXT, Kind.ACCOUNT).mask()
    assert len(digits(masked)) <= 4
    assert masked.endswith("4-567")


def test_partial_email() -> None:
    assert only(EMAIL, Kind.EMAIL).mask() == "t*****@example.com"


# --- full -------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        (f"주민번호 {RRN}", Kind.RRN),
        (f"연락처 {MOBILE}", Kind.PHONE),
        (f"카드 {card()}", Kind.CARD),
        (ACCOUNT_TEXT, Kind.ACCOUNT),
        (f"사업자 {'000-00-00001'}", Kind.BRN),
    ],
)
def test_full_shows_no_digits(text: str, kind: Kind) -> None:
    f = only(text, kind)
    masked = f.mask("full")
    assert not re.search(r"\d", masked)
    assert len(masked) == len(f.value)  # shape only
    assert f.to_dict(mask="full")["masked"] == masked


def test_full_email_hides_both_parts() -> None:
    assert only(EMAIL, Kind.EMAIL).mask("full") == "***@***"


def test_full_spoken_rrn() -> None:
    spoken = CANARY_RRN.translate(str.maketrans("0123456789", "공일이삼사오육칠팔구"))
    f = only(f"주민번호 {spoken}", Kind.RRN)
    assert f.mask("full") == "******-*******"


# --- location ---------------------------------------------------------------------------


def test_line_col() -> None:
    text = "첫 줄\n둘째 줄 010\n셋"
    assert line_col(text, 0) == (1, 1)
    assert line_col(text, text.index("010")) == (2, 6)
    assert line_col(text, text.index("셋")) == (3, 1)


# --- fingerprints -----------------------------------------------------------------------


def test_fingerprint_matches_the_same_value_within_a_run() -> None:
    fp = Fingerprinter()
    a, b = scan(f"{MOBILE} 그리고 다시 {MOBILE.replace('-', ' ')}", occurrences=True)
    other = only("연락처 010-0000-5678", Kind.PHONE)
    assert fp(a) == fp(b)
    assert fp(a) != fp(other)
    assert len(fp(a)) == LENGTH


def test_fingerprint_is_keyed_not_a_plain_hash(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(ENV_KEY, raising=False)
    f = only(f"주민번호 {RRN}", Kind.RRN)
    plain = {hashlib.sha256(v.encode()).hexdigest()[:LENGTH] for v in (RRN, f.key, f.value)}
    first, second = Fingerprinter(), Fingerprinter()
    assert first(f) not in plain
    assert first(f) != second(f)  # a fresh random key per run
    assert first.scope == "run"


def test_fingerprint_key_from_environment_is_stable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(ENV_KEY, "ci-secret")
    f = only(f"주민번호 {RRN}", Kind.RRN)
    assert Fingerprinter()(f) == Fingerprinter()(f)
    assert Fingerprinter().scope == "env"
    assert Fingerprinter("other-key")(f) != Fingerprinter()(f)


def test_occurrences_lists_every_copy_with_its_own_span() -> None:
    text = f"{MOBILE}\n다시 {MOBILE}"
    assert len(scan(text)) == 1
    found = scan(text, occurrences=True)
    assert [line_col(text, f.start or 0) for f in found] == [(1, 1), (2, 4)]


def test_occurrences_still_lists_normalised_only_values_once() -> None:
    spoken = CANARY_RRN.translate(str.maketrans("0123456789", "공일이삼사오육칠팔구"))
    found = scan(f"{spoken} / {spoken}", occurrences=True)
    assert len(found) == 1
    assert found[0].start is None
