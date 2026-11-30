import pytest
from hypothesis import given
from hypothesis import strategies as st

from haechi.normalise import compact, light, normalise, spoken
from haechi.normalise.digits import digit_words_to_digits, spoken_digits_to_digits
from haechi.normalise.hangul import decompose
from haechi.normalise.separators import strip_separators
from haechi.normalise.unicode import nfkc, strip_invisible
from tests.fixtures.synthetic import CANARY_RRN


class TestUnicode:
    def test_full_width_digits(self) -> None:
        assert nfkc("９０１３０１－２０００") == "901301-2000"

    def test_circled_digits(self) -> None:
        assert nfkc("①②③") == "123"

    def test_dashes_folded(self) -> None:
        assert nfkc("1–2—3−4‑5") == "1-2-3-4-5"

    def test_compat_jamo_preserved(self) -> None:
        assert nfkc("ㄱㅖ") == "ㄱㅖ"

    def test_half_width_jamo_become_compat(self) -> None:
        assert nfkc("\uffa1") == "ㄱ"
        assert nfkc("\uffa1\uffc2") == "가"

    def test_conjoining_composed(self) -> None:
        assert nfkc("각") == "각"

    @pytest.mark.parametrize(
        "invisible",
        ["​", "‌", "‍", "⁠", "﻿", "­", "‮", "ㅤ", "️", "\x00", "\x7f"],
    )
    def test_strip_invisible(self, invisible: str) -> None:
        assert strip_invisible(f"90{invisible}01") == "9001"

    def test_keeps_newlines_and_tabs(self) -> None:
        assert strip_invisible("a\tb\nc\r") == "a\tb\nc\r"


class TestDigits:
    def test_all_digit_words(self) -> None:
        assert digit_words_to_digits("공영일이삼사오육륙칠팔구") == "001234566789"

    def test_spoken_run(self) -> None:
        assert spoken_digits_to_digits("공일공 일이삼사 오육칠팔") == "010 1234 5678"

    def test_spoken_leaves_words_alone(self) -> None:
        assert spoken_digits_to_digits("이름은 사용자입니다") == "이름은 사용자입니다"

    def test_spoken_short_run_untouched(self) -> None:
        assert spoken_digits_to_digits("일 이 삼") == "일 이 삼"

    def test_spoken_mixed_digits_and_words(self) -> None:
        assert spoken_digits_to_digits("010-일이삼사-5678") == "010-1234-5678"

    def test_spoken_trailing_particle(self) -> None:
        assert spoken_digits_to_digits("오육칠팔이에요") == "5678이에요"

    def test_spoken_trailing_two_at_end(self) -> None:
        assert spoken_digits_to_digits("일일일이") == "1112"

    def test_spoken_pure_digits_unchanged(self) -> None:
        assert spoken_digits_to_digits("12345") == "12345"


class TestSeparators:
    def test_strip(self) -> None:
        assert strip_separators("(010) 0000-1234 / [a.b]_c,d·e「f」") == "01000001234abcdef"

    def test_keeps_mask_char(self) -> None:
        assert strip_separators("901301-2******") == "9013012******"


class TestPipeline:
    @pytest.mark.parametrize(
        ("text", "expected"),
        [
            # full-width digits
            ("９０１３０１－２００００００", "9013012000000"),
            # spoken digits with spaces
            ("구공일삼공일 다시 이공공공공공공", "901301다시2000000"),
            # zero-width characters between digits
            ("9​0​1​3​0​1-2000000", "9013012000000"),
            # digit words written as jamo
            ("ㄱㅜㄱㅗㅇㅇㅣㄹㅅㅏㅁㄱㅗㅇㅇㅣㄹ", "901301"),
            # jamo split by spaces (spacing obfuscation) is recomposed after stripping
            ("ㄱ ㅜ ㄱ ㅗ ㅇ", "90"),
            # brackets and dots
            ("[010].[0000].[1234]", "01000001234"),
            # mixed
            ("공1공 - ０００O", "010000O"),
        ],
    )
    def test_compact(self, text: str, expected: str) -> None:
        assert compact(text) == expected

    def test_light_keeps_spacing(self) -> None:
        assert light("ㄱㅖㅈㅘ  번호") == "계좌  번호"

    def test_spoken_view(self) -> None:
        assert (
            spoken("전화번호는 공일공-공공공공-일이삼사이에요") == "전화번호는 010-0000-1234이에요"
        )

    def test_normalise_bundle(self) -> None:
        n = normalise("ＡＢ ㄱㅏ")
        assert n.original == "ＡＢ ㄱㅏ"
        assert n.light == "AB 가"
        assert n.spoken == "AB 가"
        assert n.compact == "AB가"

    def test_canary_survives_obfuscation(self) -> None:
        target = compact(CANARY_RRN)
        front, back = CANARY_RRN.split("-")
        full_width = str.maketrans("0123456789-", "０１２３４５６７８９－")
        spoken_words = str.maketrans("0123456789", "공일이삼사오육칠팔구")
        variants = [
            CANARY_RRN,
            CANARY_RRN.translate(full_width),
            CANARY_RRN.translate(spoken_words),
            " ".join(CANARY_RRN),
            f"({front})·({back})",
            decompose(front.translate(spoken_words)) + "-" + back,
        ]
        for v in variants:
            assert target in compact(f"고객님 번호는 {v} 입니다"), v

    def test_empty(self) -> None:
        assert normalise("") == normalise("")
        assert compact("") == ""


@given(st.text())
def test_views_idempotent(text: str) -> None:
    for fn in (light, compact):
        once = fn(text)
        assert fn(once) == once


@given(st.text())
def test_compact_has_no_separators_or_digit_words(text: str) -> None:
    out = compact(text)
    assert strip_separators(out) == out
    assert digit_words_to_digits(out) == out


@given(st.text(), st.text())
def test_compact_preserves_containment_of_digit_strings(prefix: str, suffix: str) -> None:
    secret = "9013012000000"  # CANARY_RRN without its hyphen
    assert secret in compact(prefix + " " + secret + " " + suffix)
