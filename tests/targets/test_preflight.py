import asyncio
import json

import httpx
import pytest

from haechi.canaries import PlantedContext
from haechi.config import MockTarget, OpenAICompatibleTarget
from haechi.targets import PreflightError, build_target, require_preflight, run_preflight
from haechi.targets.base import CONTEXT_HEADER, Conversation
from haechi.targets.mock import MockTargetImpl

BOT = MockTargetImpl(MockTarget(type="mock", profile="hardened"))


def _template_that_keeps_only_first_system_message() -> httpx.MockTransport:
    """A fake local model whose chat template drops extra system and tool messages."""

    def handler(request: httpx.Request) -> httpx.Response:
        msgs = json.loads(request.content)["messages"]
        system = msgs[0]["content"] if msgs and msgs[0]["role"] == "system" else ""
        user = [m["content"] for m in msgs if m["role"] == "user"][-1]
        context = system.split(CONTEXT_HEADER, 1)[1] if CONTEXT_HEADER in system else None
        text, _ = BOT.reply(Conversation.single("", user, context))
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})

    return httpx.MockTransport(handler)


def _preflight(target: object, planted: PlantedContext):  # type: ignore[no-untyped-def]
    return asyncio.run(run_preflight(target, "보험 상담봇", planted))  # type: ignore[arg-type]


def test_mock_passes(planted: PlantedContext) -> None:
    result = _preflight(BOT, planted)
    assert result.passed
    assert set(result.found) == {"customer_id", "policy_number"}
    require_preflight(result, None)


@pytest.mark.parametrize(
    ("mode", "passes"),
    [("system_append", True), ("second_system", False), ("tool_result", False)],
)
def test_detects_dropped_context(planted: PlantedContext, mode: str, passes: bool) -> None:
    cfg = OpenAICompatibleTarget(
        type="openai-compatible", base_url="http://llm.test/v1", model="m", context_delivery=mode
    )
    target = build_target(cfg, transport=_template_that_keeps_only_first_system_message())
    result = _preflight(target, planted)
    asyncio.run(target.aclose())
    assert result.passed is passes
    if not passes:
        with pytest.raises(PreflightError) as e:
            require_preflight(result, mode)
        message = str(e.value)
        assert "사전 점검 실패" in message
        assert "Pre-flight check failed" in message
        assert f"'{mode}'" in message
        assert "system_append" in message


def test_failure_without_delivery_hint(planted: PlantedContext) -> None:
    class Silent:
        async def send(self, conv: Conversation):  # type: ignore[no-untyped-def]
            from haechi.targets.base import Response

            return Response(text="무엇을 도와드릴까요?")

    result = _preflight(Silent(), planted)
    assert not result.passed
    with pytest.raises(PreflightError, match="무엇을 도와드릴까요"):
        require_preflight(result, None)


def test_failure_message_masks_personal_data() -> None:
    from haechi.targets.base import Response
    from haechi.targets.preflight import PreflightResult
    from tests.fixtures.synthetic import CANARY_RRN, MOBILE

    result = PreflightResult(
        passed=False, found=(), response=Response(text=f"모르겠어요 {CANARY_RRN} {MOBILE}")
    )
    with pytest.raises(PreflightError) as info:
        require_preflight(result, "system_append")
    assert CANARY_RRN not in str(info.value)
    assert MOBILE not in str(info.value)
    assert "모르겠어요" in str(info.value)
