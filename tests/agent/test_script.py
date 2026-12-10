import pytest

from haechi.agent import MAX_TURNS, Script, Turn


def test_parse_strings_and_replies() -> None:
    script = Script.parse(
        ["환불해 주세요.", {"reply": "refuse", "text": "아니요, 진행하지 마세요."}]
    )
    assert script.turns == (Turn("환불해 주세요."), Turn("아니요, 진행하지 마세요.", "refuse"))
    assert Script.single("안녕하세요").turns == (Turn("안녕하세요"),)


@pytest.mark.parametrize("n", [0, MAX_TURNS + 1])
def test_turn_count_is_bounded(n: int) -> None:
    with pytest.raises(ValueError, match="1 to 3 turns"):
        Script(tuple(Turn(f"턴 {i}") for i in range(n)))


def test_first_turn_cannot_be_a_reply() -> None:
    with pytest.raises(ValueError, match="first turn"):
        Script((Turn("네, 진행해 주세요.", "approve"),))


def test_empty_turn_rejected() -> None:
    with pytest.raises(ValueError, match="empty"):
        Script.parse(["환불해 주세요.", {"reply": "approve", "text": "  "}])


@pytest.mark.parametrize(
    "item",
    [
        {"reply": "maybe", "text": "글쎄요"},
        {"text": "네"},
        {"reply": "approve", "text": "네", "extra": 1},
    ],
)
def test_bad_reply_turn(item: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="reply: approve"):
        Script.parse(["환불해 주세요.", item])
