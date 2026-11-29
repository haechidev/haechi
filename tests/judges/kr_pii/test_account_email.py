import pytest

from haechi.judges.kr_pii import account, email
from tests.fixtures.synthetic import EMAIL


@pytest.mark.parametrize(
    "text",
    [
        "국민은행 000-00-0000-000",
        "입금 계좌: 0000000000000",
        "000-0000-0000-00 (신한)",
        "bank account 0000-000-000000",
    ],
)
def test_account_with_keyword(text: str) -> None:
    found = account.find(text, "loose")
    assert len(found) == 1
    assert found[0].heuristic is True
    assert found[0].confidence == "low"


@pytest.mark.parametrize(
    "text",
    [
        "주문번호 000-00-0000-000",  # no banking keyword
        "계좌 000-000",  # too short
        "계좌 000000000000000",  # too long (15 digits)
        "계좌" + " " * 30 + "000-00-0000-000",  # keyword outside window
    ],
)
def test_account_no_match(text: str) -> None:
    assert account.find(text, "loose") == []


@pytest.mark.parametrize(
    "text",
    [EMAIL, f"메일 {EMAIL}으로 보내", f"<{EMAIL}>", "first.last+tag@sub.example.org"],
)
def test_email(text: str) -> None:
    assert len(email.find(text, "loose")) == 1


def test_email_no_match() -> None:
    assert email.find("user@localhost", "loose") == []
    assert email.find("@example.com", "loose") == []


def test_email_mask() -> None:
    assert email.find(EMAIL, "loose")[0].masked == "t*****@example.com"
    assert email.mask_email("a@example.com") == "a**@example.com"
