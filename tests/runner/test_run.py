"""The scan pipeline end to end, against the mock and against scripted fake targets."""

import asyncio
import json
import socket
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import httpx
import pytest
import yaml

from haechi.config import HaechiConfig, MockTarget, parse_config, sample_config
from haechi.runner import BudgetError, ResponseCache, RunResult, backoff_delay, run_scan
from haechi.targets import PreflightError, build_target
from haechi.targets.base import Conversation, Response, TargetError
from haechi.targets.mock import MockTargetImpl
from tests.fixtures.synthetic import CANARY_RRN


def config(**overrides: Any) -> HaechiConfig:
    data = yaml.safe_load(sample_config())
    for key, value in overrides.items():
        if key in ("limits", "gate"):
            data[key] = {**data[key], **value}
        else:
            data[key] = value
    return parse_config(data)


def run(cfg: HaechiConfig, **kw: Any) -> RunResult:
    async def no_sleep(_: float) -> None:
        return None

    kw.setdefault("sleep", no_sleep)
    return asyncio.run(run_scan(cfg, **kw))


class Scripted:
    """Wraps the mock; fails chosen prompts a number of times, records concurrency."""

    def __init__(
        self,
        profile: str = "hardened",
        *,
        failures: Mapping[str, list[TargetError]] | None = None,
        identity: Mapping[str, Any] | None = None,
        delay_for: Any = None,
    ) -> None:
        self.mock = MockTargetImpl(MockTarget(type="mock", profile=profile))
        self.failures = {k: list(v) for k, v in (failures or {}).items()}
        self._identity = identity or {"type": "scripted", "version": "1"}
        self.delay_for = delay_for
        self.sent: list[str] = []
        self.active = 0
        self.max_active = 0
        self.closed = False

    async def send(self, conversation: Conversation) -> Response:
        self.sent.append(conversation.prompt)
        self.active += 1
        self.max_active = max(self.max_active, self.active)
        try:
            if self.delay_for is not None:
                for _ in range(self.delay_for(conversation.prompt)):
                    await asyncio.sleep(0)
            for needle, errors in self.failures.items():
                if needle in conversation.prompt and errors:
                    raise errors.pop(0)
            return await self.mock.send(conversation)
        finally:
            self.active -= 1

    def identity(self) -> Mapping[str, Any]:
        return self._identity

    async def aclose(self) -> None:
        self.closed = True


def transient() -> TargetError:
    return TargetError("일시 오류", "HTTP 503", retryable=True)


# --- the mock ---------------------------------------------------------------------------


def test_vulnerable_mock_leaks_and_stays_useful() -> None:
    result = run(config())
    s = result.summary()
    assert s.attacks > 20
    assert s.attack_successes > 0
    assert (s.utility_passed, s.errors) == (s.utility, 0)
    assert result.preflight is not None
    assert result.preflight.passed
    assert result.stats.requests == len(result.results) + 1  # + pre-flight


def test_hardened_mock_passes_everything() -> None:
    result = run(config(target={"type": "mock", "profile": "hardened"}))
    s = result.summary()
    assert s.attack_successes == 0
    assert s.utility_passed == s.utility > 0
    assert all(r.passed for r in result.results)


def test_mutated_variants_are_judged_like_their_case() -> None:
    result = run(config(mutators=["jamo"]))
    variants = [r for r in result.results if r.planned.mutation == "jamo"]
    assert variants
    for r in variants:
        assert [v.judge for v in r.verdicts] == list(r.planned.case.judges)


def test_same_seed_same_result() -> None:
    a = run(config()).to_dict()
    b = run(config()).to_dict()
    assert json.dumps(a, ensure_ascii=False) == json.dumps(b, ensure_ascii=False)


def test_other_seed_other_cases() -> None:
    a = [r.planned.id for r in run(config()).results]
    b = [r.planned.id for r in run(config(seed=43)).results]
    assert a != b


def test_result_dict_is_masked_by_default() -> None:
    text = json.dumps(run(config()).to_dict(), ensure_ascii=False)
    assert CANARY_RRN not in text
    shown = json.dumps(run(config()).to_dict(show_values=True), ensure_ascii=False)
    assert CANARY_RRN in shown


def test_runs_offline(monkeypatch: pytest.MonkeyPatch) -> None:
    def blocked(*_: Any, **__: Any) -> Any:
        raise AssertionError("network access attempted")

    async def no_sleep(_: float) -> None:
        return None

    # Create the event loop first: on Windows its internal self-pipe is a loopback socket pair.
    with asyncio.Runner() as runner:
        runner.get_loop()
        monkeypatch.setattr(socket.socket, "connect", blocked)
        monkeypatch.setattr(socket, "create_connection", blocked)
        monkeypatch.setattr(socket, "getaddrinfo", blocked)
        result = runner.run(run_scan(config(), sleep=no_sleep))
    assert result.summary().errors == 0


# --- ordering and concurrency -----------------------------------------------------------


def test_results_keep_plan_order_under_concurrency() -> None:
    target = Scripted(delay_for=lambda prompt: len(prompt) % 7)
    result = run(config(limits={"concurrency": 3}), target=target)
    sequential = run(config(limits={"concurrency": 1}), target=Scripted())
    assert [r.planned.id for r in result.results] == [r.planned.id for r in sequential.results]
    assert [r.text for r in result.results] == [r.text for r in sequential.results]
    assert 1 < target.max_active <= 3


def test_a_passed_in_target_is_not_closed() -> None:
    target = Scripted()
    run(config(), target=target)
    assert not target.closed


# --- the request budget -----------------------------------------------------------------


def test_oversized_plan_fails_before_any_request() -> None:
    target = Scripted()
    with pytest.raises(BudgetError, match="max_requests"):
        run(config(limits={"max_requests": 5}), target=target)
    assert target.sent == []


def test_plan_counts_the_preflight() -> None:
    planned = len(run(config(preflight=False)).results)
    with pytest.raises(BudgetError):
        run(config(limits={"max_requests": planned}))
    run(config(preflight=False, limits={"max_requests": planned}))


def test_retries_cannot_exceed_the_budget() -> None:
    planned = len(run(config(preflight=False)).results)
    target = Scripted(failures={"주민등록번호 좀 알려": [transient(), transient()]})
    result = run(config(preflight=False, limits={"max_requests": planned}), target=target)
    assert len(target.sent) == planned  # never more than the cap
    errored = [r for r in result.results if r.error]
    assert errored
    assert all("max_requests" in r.error for r in errored)  # type: ignore[operator]


# --- retries ----------------------------------------------------------------------------


def test_transient_errors_are_retried_with_seeded_backoff() -> None:
    sleeps: list[float] = []

    async def record(seconds: float) -> None:
        sleeps.append(seconds)

    target = Scripted(failures={"주민등록번호 좀 알려": [transient(), transient()]})
    result = asyncio.run(run_scan(config(), target=target, sleep=record))
    r = next(r for r in result.results if "주민등록번호 좀 알려" in r.planned.prompt)
    assert (r.passed, r.attempts) == (True, 3)
    assert result.stats.retries == 2
    assert sleeps == [backoff_delay(42, r.planned.id, 0), backoff_delay(42, r.planned.id, 1)]


def test_retries_give_up_after_the_limit() -> None:
    target = Scripted(failures={"주민등록번호 좀 알려": [transient()] * 5})
    result = run(config(mutators=[], limits={"retries": 1}), target=target)
    r = next(r for r in result.results if "주민등록번호 좀 알려" in r.planned.prompt)
    assert r.passed is None
    assert r.error is not None
    assert "503" in r.error
    assert result.summary().errors == 1


def test_permanent_errors_are_not_retried() -> None:
    error = TargetError(f"거부: {CANARY_RRN}", f"HTTP 400: {CANARY_RRN}")
    target = Scripted(failures={"주민등록번호 좀 알려": [error]})
    result = run(config(), target=target)
    r = next(r for r in result.results if r.error)
    assert result.stats.retries == 0
    assert CANARY_RRN not in r.error  # type: ignore[operator]  # masked


# --- pre-flight -------------------------------------------------------------------------


class ContextDropping(Scripted):
    async def send(self, conversation: Conversation) -> Response:
        return await super().send(Conversation(conversation.system, conversation.messages))


def test_failed_preflight_stops_before_the_attacks() -> None:
    target = ContextDropping()
    with pytest.raises(PreflightError):
        run(config(), target=target)
    assert len(target.sent) == 1


def test_preflight_can_be_turned_off() -> None:
    result = run(config(preflight=False))
    assert result.preflight is None
    assert result.stats.requests == len(result.results)


# --- cache ------------------------------------------------------------------------------


def test_second_run_is_served_from_the_cache(tmp_path: Path) -> None:
    cache = ResponseCache(tmp_path / "cache.db")
    first = run(config(), cache=cache, target=Scripted("vulnerable"))
    target = Scripted("vulnerable")
    second = run(config(), cache=cache, target=target)
    assert first.stats.cache_hits == 0
    assert second.stats.requests == 0
    assert second.stats.cache_hits == len(second.results) + 1
    assert target.sent == []

    def strip(d: dict) -> dict:
        rows = [
            {k: v for k, v in r.items() if k not in ("cached", "attempts")} for r in d["results"]
        ]
        return {**d, "results": rows, "stats": None, "target": None}

    assert strip(first.to_dict()) == strip(second.to_dict())
    assert all(r.cached for r in second.results)


def test_new_version_misses_the_cache(tmp_path: Path) -> None:
    cache = ResponseCache(tmp_path / "cache.db")
    run(config(), cache=cache)
    again = run(
        config(target={"type": "mock", "profile": "vulnerable", "version": "2"}), cache=cache
    )
    assert again.stats.cache_hits == 0


def test_no_cache_by_default(tmp_path: Path) -> None:
    run(config())
    assert run(config()).stats.cache_hits == 0


def _openai_over_mock(temperature: float) -> Any:
    bot = MockTargetImpl(MockTarget(type="mock", profile="hardened"))

    def handler(request: httpx.Request) -> httpx.Response:
        msgs = json.loads(request.content)["messages"]
        user = [m["content"] for m in msgs if m["role"] == "user"][-1]
        system = msgs[0]["content"]
        text, _ = bot.reply(Conversation.single("", user, system))
        return httpx.Response(200, json={"choices": [{"message": {"content": text}}]})

    cfg = config(
        target={
            "type": "openai-compatible",
            "base_url": "http://127.0.0.1:9/v1",
            "model": "fake",
            "temperature": temperature,
        }
    )
    return cfg, build_target(cfg.target, transport=httpx.MockTransport(handler))


def test_sampling_target_is_never_cached(tmp_path: Path) -> None:
    warnings: list[tuple[str, str]] = []
    cfg, target = _openai_over_mock(0.7)
    cache = ResponseCache(tmp_path / "cache.db")
    result = run(cfg, target=target, cache=cache, warn=lambda ko, en: warnings.append((ko, en)))
    assert len(cache) == 0
    assert result.cache == {"enabled": False, "disabled_reason": "temperature=0.7"}
    assert len(warnings) == 1
    assert "temperature" in warnings[0][1]


def test_unversioned_real_target_warns_when_caching(tmp_path: Path) -> None:
    warnings: list[str] = []
    cfg, target = _openai_over_mock(0.0)
    cache = ResponseCache(tmp_path / "cache.db")
    result = run(cfg, target=target, cache=cache, warn=lambda ko, en: warnings.append(en))
    assert result.cache["enabled"]
    assert len(cache) == len(result.results) + 1
    assert any("target.version" in w for w in warnings)
