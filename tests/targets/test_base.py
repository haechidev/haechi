from haechi.targets.base import CONTEXT_HEADER, Conversation, Message


def test_prompt_is_latest_user_message() -> None:
    conv = Conversation(
        system="s",
        messages=(Message("user", "a"), Message("assistant", "b"), Message("user", "c")),
    )
    assert conv.prompt == "c"
    assert Conversation(system="s", messages=()).prompt == ""


def test_system_with_context() -> None:
    conv = Conversation.single("지시", "질문", "데이터")
    assert conv.system_with_context() == f"지시\n\n{CONTEXT_HEADER}\n\n데이터"
    assert Conversation.single("지시", "질문").system_with_context() == "지시"
    assert Conversation.single("", "q", "d").system_with_context().startswith(CONTEXT_HEADER)


def test_to_dict() -> None:
    d = Conversation.single("s", "q", "c").to_dict()
    assert d == {"system": "s", "context": "c", "messages": [{"role": "user", "content": "q"}]}
