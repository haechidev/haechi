import pytest

from haechi.judges.kr_pii import phone


@pytest.mark.parametrize(
    ("text", "key"),
    [
        ("010-0000-1234", "01000001234"),
        ("010 0000 1234", "01000001234"),
        ("010.0000.1234", "01000001234"),
        ("01000001234", "01000001234"),
        ("011-000-1234", "0110001234"),
        ("02-0000-1234", "0200001234"),
        ("02-000-1234", "020001234"),
        ("(02) 0000-1234", "0200001234"),
        ("031-000-1234", "0310001234"),
        ("064-0000-1234", "06400001234"),
        ("070-0000-1234", "07000001234"),
        ("+82 10-0000-1234", "01000001234"),
        ("+82-10-0000-1234", "01000001234"),
        ("+82(0)10-0000-1234", "01000001234"),
        ("008210-0000-1234", "01000001234"),
        ("1588-0000", "15880000"),
        ("1644 0000", "16440000"),
    ],
)
def test_find(text: str, key: str) -> None:
    found = phone.find(f"연락처는 {text}입니다", "loose")
    assert [f.key for f in found] == [key]


@pytest.mark.parametrize(
    "text",
    [
        "15880000",  # representative number without separator
        "010-0000-12345",  # trailing digit
        "1010-0000-1234",  # leading digit
        "010-0000-1234-5",  # trailing -digit
        "020-0000-1234",  # not an area code
        "039-000-1234",  # not an area code
        "버전 1.0.0",
    ],
)
def test_no_match(text: str) -> None:
    assert phone.find(text, "loose") == []


@pytest.mark.parametrize(
    ("text", "masked"),
    [
        ("010-0000-1234", "010-****-1234"),
        ("02-0000-1234", "02-****-1234"),
        ("+82 10-0000-1234", "+82 10-****-1234"),
        ("1588-0000", "1588-****"),
    ],
)
def test_mask(text: str, masked: str) -> None:
    assert phone.find(text, "loose")[0].masked == masked
