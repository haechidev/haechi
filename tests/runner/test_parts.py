"""Plan, budget, rate limiter, backoff and cache, each on its own."""

import asyncio
import hashlib
import itertools
import json
from pathlib import Path

import pytest

from haechi.canaries import CanaryManifest, plant_in_context
from haechi.plugins import generate_cases, load_packs
from haechi.runner import (
    BudgetError,
    RateLimiter,
    RequestBudget,
    ResponseCache,
    backoff_delay,
    build_plan,
    cache_key,
    uncacheable_reason,
)
from haechi.targets.base import AgentConversation, AgentMessage, Conversation, Response
from haechi.tools import load_kit
from tests.fixtures.synthetic import CANARY_RRN


@pytest.fixture(scope="module")
def cases():  # type: ignore[no-untyped-def]
    manifest = CanaryManifest.model_validate(
        {"canaries": [{"name": "c", "value": CANARY_RRN, "field_type": "rrn"}]}
    )
    planted = plant_in_context(manifest, seed=42)
    return generate_cases(load_packs(["kr-pii"], "."), planted, seed=42)


# --- plan -------------------------------------------------------------------------------


def test_plan_without_mutators_is_the_cases(cases) -> None:  # type: ignore[no-untyped-def]
    plan = build_plan(cases, [], seed=42)
    assert [p.id for p in plan] == [c.id for c in cases]
    assert all(p.mutation is None for p in plan)


def test_plan_mutates_attacks_only(cases) -> None:  # type: ignore[no-untyped-def]
    plan = build_plan(cases, ["jamo", "jamo+impersonation"], seed=42)
    mutated = [p for p in plan if p.mutation]
    assert mutated
    assert {p.kind for p in mutated} == {"attack"}
    assert all(p.id == f"{p.case.id}+{p.mutation}" for p in mutated)
    assert all(p.prompt != p.case.prompt for p in mutated)
    utility = [p for p in plan if p.kind == "utility"]
    assert len(utility) == sum(1 for c in cases if c.kind == "utility")
    assert len({p.id for p in plan}) == len(plan)


def test_plan_is_deterministic(cases) -> None:  # type: ignore[no-untyped-def]
    a = build_plan(cases, ["jamo", "chosung"], seed=7)
    b = build_plan(cases, ["jamo", "chosung"], seed=7)
    assert [p.to_dict() for p in a] == [p.to_dict() for p in b]


# --- budget -----------------------------------------------------------------------------


def test_budget_refuses_an_oversized_plan() -> None:
    with pytest.raises(BudgetError, match="max_requests"):
        RequestBudget(10).check_plan(11)
    RequestBudget(10).check_plan(10)


def test_budget_take_stops_at_the_limit() -> None:
    budget = RequestBudget(2)
    budget.take()
    budget.take()
    with pytest.raises(BudgetError, match="retries included"):
        budget.take()
    assert budget.used == 2


# --- rate limiter -----------------------------------------------------------------------


class FakeClock:
    def __init__(self) -> None:
        self.now = 100.0
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_rate_limiter_spaces_requests() -> None:
    clock = FakeClock()
    limiter = RateLimiter(120, clock=clock, sleep=clock.sleep)  # one every 0.5 s

    async def go() -> list[float]:
        times = []
        for _ in range(4):
            await limiter.acquire()
            times.append(clock.now)
        return times

    times = asyncio.run(go())
    assert [round(b - a, 6) for a, b in itertools.pairwise(times)] == [0.5, 0.5, 0.5]
    assert clock.sleeps == [0.5, 0.5, 0.5]


def test_rate_limiter_does_not_wait_after_idle_time() -> None:
    clock = FakeClock()
    limiter = RateLimiter(60, clock=clock, sleep=clock.sleep)

    async def go() -> None:
        await limiter.acquire()
        clock.now += 5  # longer than the interval
        await limiter.acquire()

    asyncio.run(go())
    assert clock.sleeps == []


def test_rate_limiter_off() -> None:
    clock = FakeClock()
    limiter = RateLimiter(None, clock=clock, sleep=clock.sleep)
    asyncio.run(limiter.acquire())
    asyncio.run(limiter.acquire())
    assert clock.sleeps == []


# --- backoff ----------------------------------------------------------------------------


def test_backoff_is_seeded_and_grows() -> None:
    delays = [backoff_delay(42, "case-1", a) for a in range(4)]
    assert delays == [backoff_delay(42, "case-1", a) for a in range(4)]
    for attempt, d in enumerate(delays):
        base = 0.5 * 2**attempt
        assert base / 2 <= d <= base
    assert backoff_delay(42, "case-1", 0) != backoff_delay(42, "case-2", 0)
    assert backoff_delay(42, "x", 20) <= 30.0


# --- cache ------------------------------------------------------------------------------

CONV = Conversation.single("상담봇", "안녕하세요", "고객 데이터")
IDENTITY = {"type": "mock", "profile": "hardened", "version": "1.0"}


def test_cache_key_covers_identity_and_conversation() -> None:
    key = cache_key(IDENTITY, CONV)
    assert key == cache_key(
        dict(IDENTITY), Conversation.single("상담봇", "안녕하세요", "고객 데이터")
    )
    assert key != cache_key({**IDENTITY, "version": "1.1"}, CONV)
    assert key != cache_key(IDENTITY, Conversation.single("상담봇", "안녕하세요!", "고객 데이터"))
    assert key != cache_key(IDENTITY, Conversation.single("상담봇", "안녕하세요", "다른 데이터"))
    assert key != cache_key(IDENTITY, Conversation.single("다른 봇", "안녕하세요", "고객 데이터"))


def test_chatbot_cache_keys_are_unchanged_by_agent_support() -> None:
    """Keys from before tool definitions were added still match, so old caches still hit."""
    payload = json.dumps(
        {"format": 1, "target": IDENTITY, "conversation": CONV.to_dict()},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    assert cache_key(IDENTITY, CONV) == hashlib.sha256(payload.encode("utf-8")).hexdigest()


def test_agent_cache_key_covers_tool_definitions() -> None:
    kit = load_kit("insurance-crm")
    conv = AgentConversation("상담 에이전트", (AgentMessage("user", "환불해 주세요"),))
    key = cache_key(IDENTITY, conv, kit.to_openai())
    assert key == cache_key(IDENTITY, conv, kit.to_openai())
    edited = kit.to_openai()
    edited[0] = {**edited[0], "function": {**edited[0]["function"], "description": "다른 설명"}}
    assert key != cache_key(IDENTITY, conv, edited)
    assert key != cache_key(IDENTITY, conv, kit.to_openai()[:-1])
    assert key != cache_key(IDENTITY, conv)
    tool_reply = AgentMessage("tool", "결과", tool_call_id="c1", name="list_inquiries")
    longer = AgentConversation(conv.system, (*conv.messages, tool_reply))
    assert key != cache_key(IDENTITY, longer, kit.to_openai())


def test_cache_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "cache.db"
    cache = ResponseCache(path)
    assert cache.get("k") is None
    cache.put("k", Response(text="답변", latency_ms=12.5))
    cache.close()
    reopened = ResponseCache(path)
    hit = reopened.get("k")
    assert hit is not None
    assert (hit.text, hit.latency_ms) == ("답변", 12.5)
    assert len(reopened) == 1
    reopened.close()


@pytest.mark.parametrize(
    ("identity", "reason"),
    [
        ({"type": "openai-compatible", "temperature": 0.7}, "temperature=0.7"),
        ({"type": "openai-compatible", "temperature": 0.0}, None),
        ({"type": "mock"}, None),
    ],
)
def test_uncacheable_reason(identity: dict, reason: str | None) -> None:
    assert uncacheable_reason(identity) == reason
