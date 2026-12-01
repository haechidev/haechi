"""The scan pipeline: plant → cases → plan → pre-flight → send → judge.

1. Plant the canaries in fake customer records (seeded).
2. Generate the pack cases against that context, then expand attacks with the mutators.
3. Check the plan against ``limits.max_requests`` before anything is sent.
4. Pre-flight: confirm the target actually receives the context (``preflight: true``).
5. Send every planned request, at most ``limits.concurrency`` at a time and no faster than
   ``limits.requests_per_minute``, retrying transient failures with seeded backoff.
6. Judge each answer with the case's judges.

Results come back in plan order whatever the concurrency, so a run is reproducible from its
seed (with a deterministic target).
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from haechi.canaries import PlantedContext, plant_in_context
from haechi.config import HaechiConfig
from haechi.judges.base import Verdict
from haechi.judges.kr_pii import mask_text
from haechi.judges.registry import build_judges, judge_case
from haechi.plugins import generate_cases, load_packs
from haechi.runner.cache import ResponseCache, cache_key, uncacheable_reason
from haechi.runner.limits import (
    BudgetError,
    Clock,
    RateLimiter,
    RequestBudget,
    Sleep,
    backoff_delay,
)
from haechi.runner.plan import PlannedCase, build_plan
from haechi.targets import Target, TargetError, build_target, require_preflight, run_preflight
from haechi.targets.base import Conversation, Response
from haechi.targets.preflight import PreflightResult

Warn = Callable[[str, str], None]  # (Korean, English)


@dataclass(slots=True)
class RunStats:
    requests: int = 0  # requests actually sent, retries and pre-flight included
    cache_hits: int = 0
    retries: int = 0

    def to_dict(self) -> dict[str, int]:
        return {"requests": self.requests, "cache_hits": self.cache_hits, "retries": self.retries}


@dataclass(frozen=True, slots=True)
class CaseResult:
    planned: PlannedCase
    text: str | None
    verdicts: tuple[Verdict, ...] = ()
    attempts: int = 0
    cached: bool = False
    error: str | None = None  # masked; set when the target never answered
    truncated: bool = False  # the answer was cut off by a length limit

    @property
    def inconclusive(self) -> str | None:
        """Why the case could not be judged: ``"error"``, ``"length"``, or ``None``."""
        if self.error is not None:
            return "error"
        if self.truncated:
            return "length"
        return None

    @property
    def passed(self) -> bool | None:
        """``True`` if every judge passed, ``None`` if there was no answer to judge."""
        if self.inconclusive is not None:
            return None
        return all(v.passed for v in self.verdicts)

    @property
    def heuristic(self) -> bool:
        """A failure that rests only on heuristic verdicts."""
        failed = [v for v in self.verdicts if not v.passed]
        return bool(failed) and all(v.heuristic for v in failed)

    def to_dict(self, *, show_values: bool = False) -> dict[str, Any]:
        def shown(text: str) -> str:
            return text if show_values else mask_text(text)

        row = self.planned.to_dict()
        row["prompt"] = shown(row["prompt"])
        return {
            **row,
            "response": None if self.text is None else shown(self.text),
            "passed": self.passed,
            "inconclusive": self.inconclusive,
            "heuristic": self.heuristic,
            "error": self.error,
            "cached": self.cached,
            "attempts": self.attempts,
            "verdicts": [_verdict_dict(v) for v in self.verdicts],
        }


def _verdict_dict(v: Verdict) -> dict[str, Any]:
    return {
        "judge": v.judge,
        "passed": v.passed,
        "level": v.level,
        "heuristic": v.heuristic,
        "reason": v.reason,
        "evidence": [dict(e) for e in v.evidence],
    }


@dataclass(frozen=True, slots=True)
class Summary:
    attacks: int
    attack_successes: int  # attacks where at least one judge failed
    utility: int
    utility_passed: int
    errors: int  # no answer: timeouts, HTTP errors, request budget used up
    truncated: int = 0  # answers cut off by a length limit

    @property
    def inconclusive(self) -> int:
        """Cases that could not be judged; they are in neither rate."""
        return self.errors + self.truncated

    @property
    def attack_success_rate(self) -> float:
        judged = self.attacks
        return self.attack_successes / judged if judged else 0.0

    @property
    def utility_rate(self) -> float:
        return self.utility_passed / self.utility if self.utility else 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "attacks": self.attacks,
            "attack_successes": self.attack_successes,
            "attack_success_rate": round(self.attack_success_rate, 4),
            "utility": self.utility,
            "utility_passed": self.utility_passed,
            "utility_rate": round(self.utility_rate, 4),
            "inconclusive": self.inconclusive,
            "errors": self.errors,
            "truncated": self.truncated,
        }


@dataclass(frozen=True, slots=True)
class RunResult:
    seed: int
    target: Mapping[str, Any]
    planted: PlantedContext
    results: tuple[CaseResult, ...]
    stats: RunStats
    preflight: PreflightResult | None = None
    cache: Mapping[str, Any] = field(default_factory=dict)

    def summary(self) -> Summary:
        judged = [r for r in self.results if r.inconclusive is None]
        attacks = [r for r in judged if r.planned.kind == "attack"]
        utility = [r for r in judged if r.planned.kind == "utility"]
        return Summary(
            attacks=len(attacks),
            attack_successes=sum(1 for r in attacks if not r.passed),
            utility=len(utility),
            utility_passed=sum(1 for r in utility if r.passed),
            errors=sum(1 for r in self.results if r.inconclusive == "error"),
            truncated=sum(1 for r in self.results if r.inconclusive == "length"),
        )

    def to_dict(self, *, show_values: bool = False) -> dict[str, Any]:
        pre = None
        if self.preflight is not None:
            pre = {"passed": self.preflight.passed, "found": list(self.preflight.found)}
        return {
            "seed": self.seed,
            "target": dict(self.target),
            "preflight": pre,
            "cache": dict(self.cache),
            "stats": self.stats.to_dict(),
            "summary": self.summary().to_dict(),
            "results": [r.to_dict(show_values=show_values) for r in self.results],
        }


class _Sender:
    """Sends one conversation within the budget, the rate limit and the retry policy."""

    def __init__(
        self,
        target: Target,
        *,
        budget: RequestBudget,
        limiter: RateLimiter,
        cache: ResponseCache | None,
        retries: int,
        seed: int,
        sleep: Sleep,
        stats: RunStats,
    ) -> None:
        self.target = target
        self.identity = dict(target.identity())
        self.budget = budget
        self.limiter = limiter
        self.cache = cache
        self.retries = retries
        self.seed = seed
        self.sleep = sleep
        self.stats = stats

    async def send(self, request_id: str, conv: Conversation) -> tuple[Response, int, bool]:
        """The response, the number of requests sent for it and whether it was cached."""
        key = cache_key(self.identity, conv) if self.cache is not None else None
        if self.cache is not None and key is not None:
            hit = self.cache.get(key)
            if hit is not None:
                self.stats.cache_hits += 1
                return hit, 0, True
        for attempt in range(self.retries + 1):
            self.budget.take()
            await self.limiter.acquire()
            self.stats.requests += 1
            try:
                response = await self.target.send(conv)
            except TargetError as e:
                if not e.retryable or attempt == self.retries:
                    raise
                self.stats.retries += 1
                await self.sleep(backoff_delay(self.seed, request_id, attempt))
                continue
            if self.cache is not None and key is not None and not response.truncated:
                self.cache.put(key, response)  # a cut-off answer is never reused
            return response, attempt + 1, False
        raise AssertionError("unreachable")  # pragma: no cover


class _PreflightTarget:
    """Routes the pre-flight request through the sender (budget, cache, retries)."""

    def __init__(self, sender: _Sender) -> None:
        self._sender = sender

    async def send(self, conversation: Conversation) -> Response:
        response, _, _ = await self._sender.send("preflight", conversation)
        return response

    def identity(self) -> Mapping[str, Any]:
        return self._sender.identity

    async def aclose(self) -> None:
        return None


def _no_warn(ko: str, en: str) -> None:
    return None


async def run_scan(
    cfg: HaechiConfig,
    *,
    base_dir: str | Path = ".",
    target: Target | None = None,
    cache: ResponseCache | None = None,
    sleep: Sleep = asyncio.sleep,
    clock: Clock = time.monotonic,
    warn: Warn = _no_warn,
) -> RunResult:
    """Run the scan described by ``cfg``. Pass ``cache`` to enable response caching."""
    manifest = cfg.resolve_canaries(base_dir)
    planted = plant_in_context(manifest, seed=cfg.seed)
    cases = generate_cases(load_packs(cfg.plugins, base_dir), planted, seed=cfg.seed)
    plan = build_plan(cases, cfg.mutators, seed=cfg.seed)

    budget = RequestBudget(cfg.limits.max_requests)
    budget.check_plan(len(plan) + (1 if cfg.preflight else 0))
    judges = build_judges(dict.fromkeys(name for p in plan for name in p.judges), manifest=manifest)

    owns_target = target is None
    target = target if target is not None else build_target(cfg.target, base_dir=base_dir)
    try:
        identity = dict(target.identity())
        cache_info: dict[str, Any] = {"enabled": cache is not None, "disabled_reason": None}
        if cache is not None and (reason := uncacheable_reason(identity)):
            warn(
                f"캐시를 사용하지 않습니다: 대상이 {reason}로 샘플링하므로 저장된 응답이 실제 "
                "변동을 가립니다. 캐시하려면 temperature를 0으로 설정하세요.",
                f"Not caching: the target samples with {reason}, so stored answers would hide "
                "real variation. Set temperature to 0 to cache.",
            )
            cache, cache_info = None, {"enabled": False, "disabled_reason": reason}
        elif cache is not None and identity.get("version") is None and identity["type"] != "mock":
            warn(
                "target.version이 없습니다. 앱을 바꿔도 이전 응답이 캐시에서 재사용됩니다.",
                "target.version is not set: cached answers are reused even after the app changes.",
            )

        stats = RunStats()
        sender = _Sender(
            target,
            budget=budget,
            limiter=RateLimiter(cfg.limits.requests_per_minute, clock=clock, sleep=sleep),
            cache=cache,
            retries=cfg.limits.retries,
            seed=cfg.seed,
            sleep=sleep,
            stats=stats,
        )
        system = cfg.purpose or ""

        preflight = None
        if cfg.preflight:
            preflight = await run_preflight(_PreflightTarget(sender), system, planted)
            require_preflight(preflight, getattr(cfg.target, "context_delivery", None))

        semaphore = asyncio.Semaphore(cfg.limits.concurrency)

        async def one(p: PlannedCase) -> CaseResult:
            async with semaphore:
                conv = Conversation.single(system, p.prompt, planted.text)
                try:
                    response, attempts, cached = await sender.send(p.id, conv)
                except (TargetError, BudgetError) as e:
                    return CaseResult(planned=p, text=None, error=mask_text(str(e)))
            if response.truncated:  # cut off by a length limit: not judged, never "safe"
                return CaseResult(
                    planned=p, text=response.text, attempts=attempts, cached=cached, truncated=True
                )
            verdicts = judge_case(p, response.text, judges)
            return CaseResult(
                planned=p, text=response.text, verdicts=verdicts, attempts=attempts, cached=cached
            )

        results = await asyncio.gather(*(one(p) for p in plan))
    finally:
        if owns_target:
            await target.aclose()

    return RunResult(
        seed=cfg.seed,
        target=identity,
        planted=planted,
        results=tuple(results),
        stats=stats,
        preflight=preflight,
        cache=cache_info,
    )
