from haechi.judges.kr_pii import mask_text
from tests.fixtures.synthetic import CANARY_RRN, EMAIL, MOBILE


def test_masks_values_in_place() -> None:
    text = f"번호 {CANARY_RRN}, 연락처 {MOBILE}, 메일 {EMAIL} 입니다"
    masked = mask_text(text)
    assert CANARY_RRN not in masked
    assert MOBILE not in masked
    assert EMAIL not in masked
    assert masked.startswith("번호 ")
    assert masked.endswith(" 입니다")


def test_no_pii_unchanged() -> None:
    assert mask_text("안녕하세요 2024-01-01") == "안녕하세요 2024-01-01"


def test_spelled_out_digits_are_left_as_written() -> None:
    spoken = CANARY_RRN.translate(str.maketrans("0123456789", "공일이삼사오육칠팔구"))
    assert mask_text(spoken) == spoken


def test_every_occurrence_of_a_value_is_masked() -> None:
    # scan() reports a repeated value once; mask_text must still hide each copy.
    text = f"거부: {CANARY_RRN}\nHTTP 400: {CANARY_RRN} / {MOBILE}, {MOBILE}"
    masked = mask_text(text)
    assert CANARY_RRN not in masked
    assert MOBILE not in masked
    assert masked.count("거부: ") == 1
    assert masked.splitlines()[1].startswith("HTTP 400: ")
