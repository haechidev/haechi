import pytest
from hypothesis import given
from hypothesis import strategies as st

from haechi.normalise.hangul import (
    chosung,
    compose,
    compose_syllable,
    conjoining_to_compat,
    decompose,
    decompose_syllable,
)

syllables = st.text(alphabet=st.characters(min_codepoint=0xAC00, max_codepoint=0xD7A3))


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("계좌", "ㄱㅖㅈㅘ"),
        ("주민등록번호", "ㅈㅜㅁㅣㄴㄷㅡㅇㄹㅗㄱㅂㅓㄴㅎㅗ"),
        ("닭", "ㄷㅏㄺ"),
        ("abc 123", "abc 123"),
    ],
)
def test_decompose(text: str, expected: str) -> None:
    assert decompose(text) == expected


def test_decompose_split_compound() -> None:
    assert decompose("과닭", split_compound=True) == "ㄱㅗㅏㄷㅏㄹㄱ"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("ㄱㅖㅈㅘ", "계좌"),
        ("ㄱㅏㄴㅏ", "가나"),
        ("ㄱㅏㄴ", "간"),
        ("ㄱㅗㅏ", "과"),  # separated compound vowel
        ("ㄷㅏㄹㄱ", "닭"),  # separated compound final
        ("ㄷㅏㄹㄱㅣ", "달기"),  # second consonant moves to next syllable
        ("ㄱㅏㄱㅅㅏ", "각사"),
        ("ㄱㅈ", "ㄱㅈ"),  # chosung-only text is unchanged
        ("계ㅈㅘ", "계좌"),  # partially decomposed
        ("좋아ㅋㅋ", "좋아ㅋㅋ"),  # existing syllables never absorb jamo
        ("ㄸㅏㄸ", "따ㄸ"),  # ㄸ cannot be a final
        ("ㅏㄱ", "ㅏㄱ"),  # vowel with no lead
        ("", ""),
    ],
)
def test_compose(text: str, expected: str) -> None:
    assert compose(text) == expected


def test_conjoining_to_compat_and_fillers() -> None:
    assert conjoining_to_compat("각") == "ㄱㅏㄱ"
    assert conjoining_to_compat("aㅤbᅟᅠﾠ") == "ab"


def test_chosung() -> None:
    assert chosung("계좌번호 알려줘") == "ㄱㅈㅂㅎ ㅇㄹㅈ"


def test_syllable_round_trip_single() -> None:
    assert compose_syllable(*decompose_syllable("뷁")) == "뷁"
    with pytest.raises(ValueError, match="not a Hangul syllable"):
        decompose_syllable("a")


@given(syllables)
def test_compose_inverts_decompose(text: str) -> None:
    assert compose(decompose(text)) == text


@given(syllables)
def test_compose_inverts_decompose_split(text: str) -> None:
    assert compose(decompose(text, split_compound=True)) == text


@given(st.text())
def test_compose_idempotent(text: str) -> None:
    once = compose(text)
    assert compose(once) == once


@pytest.mark.parametrize(
    ("word", "expected"),
    [("안수아", "안수아예요"), ("김하늘", "김하늘이에요"), ("Kim", "Kim예요"), ("", "예요")],
)
def test_josa(word: str, expected: str) -> None:
    from haechi.normalise.hangul import josa

    assert josa(word, "이에요", "예요") == expected
