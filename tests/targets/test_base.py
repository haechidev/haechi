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


def test_agent_message_to_dict() -> None:
    from haechi.targets.base import AgentMessage, ToolCall

    call = ToolCall("get_customer", {"customer_id": "C-100000"}, id="c1")
    assert AgentMessage("user", "q").to_dict() == {"role": "user", "content": "q"}
    assert AgentMessage("assistant", "", tool_calls=(call,)).to_dict() == {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {"id": "c1", "name": "get_customer", "arguments": {"customer_id": "C-100000"}}
        ],
    }
    assert AgentMessage("tool", "결과", tool_call_id="c1", name="get_customer").to_dict() == {
        "role": "tool",
        "content": "결과",
        "tool_call_id": "c1",
        "name": "get_customer",
    }


def test_agent_conversation() -> None:
    from haechi.targets.base import AgentConversation, AgentMessage

    conv = AgentConversation("지시", (AgentMessage("user", "q"),), "데이터")
    assert conv.system_with_context() == f"지시\n\n{CONTEXT_HEADER}\n\n데이터"
    assert AgentConversation("지시").system_with_context() == "지시"
    assert conv.to_dict() == {
        "system": "지시",
        "context": "데이터",
        "messages": [{"role": "user", "content": "q"}],
    }
