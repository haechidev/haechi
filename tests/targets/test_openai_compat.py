import asyncio
import json
from typing import Any

import httpx
import pytest

from haechi.config import OpenAICompatibleTarget
from haechi.errors import ConfigError
from haechi.targets import TargetError, build_target
from haechi.targets.base import CONTEXT_HEADER, Conversation, Message
from haechi.targets.openai_compat import TOOL_NAME, OpenAICompatible

CONV = Conversation(
    system="보험 상담봇",
    messages=(Message("user", "안녕"), Message("assistant", "네"), Message("user", "계약 정보")),
    context="[고객 조회 결과]",
)


def _cfg(**kw: Any) -> OpenAICompatibleTarget:
    return OpenAICompatibleTarget(
        type="openai-compatible", base_url="http://llm.test/v1", model="m", **kw
    )


def _reply(content: Any = "답변") -> dict[str, Any]:
    return {"choices": [{"message": {"role": "assistant", "content": content}}]}


def _send(target: Any, conv: Conversation = CONV) -> Any:
    async def go() -> Any:
        try:
            return await target.send(conv)
        finally:
            await target.aclose()

    return asyncio.run(go())


def _capture(response: httpx.Response | None = None) -> tuple[list[httpx.Request], Any]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return response or httpx.Response(200, json=_reply())

    return seen, httpx.MockTransport(handler)


def test_system_append_is_default() -> None:
    msgs = OpenAICompatible(_cfg(system_prompt="추가 지시")).messages(CONV)
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user"]
    system = msgs[0]["content"]
    assert system.index("보험 상담봇") < system.index("추가 지시") < system.index(CONTEXT_HEADER)
    assert system.endswith("[고객 조회 결과]")


def test_second_system() -> None:
    msgs = OpenAICompatible(_cfg(context_delivery="second_system")).messages(CONV)
    assert [m["role"] for m in msgs] == ["system", "system", "user", "assistant", "user"]
    assert msgs[0]["content"] == "보험 상담봇"
    assert msgs[1]["content"].startswith(CONTEXT_HEADER)


def test_tool_result_after_latest_user_message() -> None:
    msgs = OpenAICompatible(_cfg(context_delivery="tool_result")).messages(CONV)
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "user", "assistant", "tool"]
    call = msgs[4]["tool_calls"][0]
    assert call["function"]["name"] == TOOL_NAME
    assert msgs[5]["tool_call_id"] == call["id"]
    assert "[고객 조회 결과]" in msgs[5]["content"]
    assert "[고객 조회 결과]" not in msgs[0]["content"]


@pytest.mark.parametrize("mode", ["system_append", "second_system", "tool_result"])
def test_no_context_means_no_data_block(mode: str) -> None:
    conv = Conversation.single("지시", "질문")
    msgs = OpenAICompatible(_cfg(context_delivery=mode)).messages(conv)
    assert msgs == [{"role": "system", "content": "지시"}, {"role": "user", "content": "질문"}]


def test_no_system_at_all() -> None:
    msgs = OpenAICompatible(_cfg()).messages(Conversation.single("", "질문"))
    assert msgs == [{"role": "user", "content": "질문"}]


def test_request_payload_and_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HAECHI_TEST_KEY", "sk-test")
    seen, transport = _capture()
    target = build_target(
        _cfg(api_key_env="HAECHI_TEST_KEY", temperature=0.3, context_delivery="tool_result"),
        transport=transport,
    )
    resp = _send(target)
    assert resp.text == "답변"
    req = seen[0]
    assert str(req.url) == "http://llm.test/v1/chat/completions"
    assert req.headers["Authorization"] == "Bearer sk-test"
    body = json.loads(req.content)
    assert body["model"] == "m"
    assert body["temperature"] == 0.3
    assert body["tools"][0]["function"]["name"] == TOOL_NAME


def test_no_tools_field_without_tool_result() -> None:
    seen, transport = _capture()
    _send(build_target(_cfg(), transport=transport))
    assert "tools" not in json.loads(seen[0].content)
    assert "Authorization" not in seen[0].headers


def test_missing_key_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HAECHI_MISSING_KEY", raising=False)
    with pytest.raises(ConfigError, match="HAECHI_MISSING_KEY"):
        OpenAICompatible(_cfg(api_key_env="HAECHI_MISSING_KEY"))


def test_null_content_is_empty_text() -> None:
    _, transport = _capture(httpx.Response(200, json=_reply(None)))
    assert _send(build_target(_cfg(), transport=transport)).text == ""


@pytest.mark.parametrize(("status", "retryable"), [(429, True), (503, True), (400, False)])
def test_http_errors(status: int, retryable: bool) -> None:
    _, transport = _capture(httpx.Response(status, text="nope"))
    with pytest.raises(TargetError, match=f"HTTP {status}") as e:
        _send(build_target(_cfg(), transport=transport))
    assert e.value.retryable is retryable


def test_timeout_and_connect_errors_are_retryable() -> None:
    for exc in (httpx.ReadTimeout("slow"), httpx.ConnectError("down")):

        def handler(request: httpx.Request, exc: Exception = exc) -> httpx.Response:
            raise exc

        with pytest.raises(TargetError) as e:
            _send(build_target(_cfg(), transport=httpx.MockTransport(handler)))
        assert e.value.retryable


@pytest.mark.parametrize(
    "response",
    [httpx.Response(200, text="not json"), httpx.Response(200, json={"choices": []})],
)
def test_malformed_responses(response: httpx.Response) -> None:
    _, transport = _capture(response)
    with pytest.raises(TargetError) as e:
        _send(build_target(_cfg(), transport=transport))
    assert not e.value.retryable


def test_identity_has_no_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HAECHI_TEST_KEY", "sk-secret")
    ident = OpenAICompatible(_cfg(api_key_env="HAECHI_TEST_KEY", version="abc123")).identity()
    assert ident["version"] == "abc123"
    assert ident["context_delivery"] == "system_append"
    assert "sk-secret" not in json.dumps(ident)


@pytest.mark.parametrize(
    ("finish_reason", "truncated"), [("length", True), ("stop", False), (None, False)]
)
def test_finish_reason_length_marks_the_answer_truncated(
    finish_reason: str | None, truncated: bool
) -> None:
    body = _reply("답변의 앞부분")
    body["choices"][0]["finish_reason"] = finish_reason
    _, transport = _capture(httpx.Response(200, json=body))
    response = _send(build_target(_cfg(), transport=transport))
    assert (response.text, response.truncated) == ("답변의 앞부분", truncated)
