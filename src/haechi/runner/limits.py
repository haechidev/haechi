"""Request budget, rate limiting and retry backoff.

Clocks and sleeps are injected so tests run instantly and deterministically.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

from haechi.errors import HaechiError
from haechi.seeding import derive_rng

Sleep = Callable[[float], Awaitable[None]]
Clock = Callable[[], float]

BACKOFF_BASE_S = 0.5
BACKOFF_MAX_S = 30.0


class BudgetError(HaechiError):
    """The run would send, or tried to send, more requests than ``limits.max_requests``."""

    exit_code = 2


class RequestBudget:
    """A hard cap on requests actually sent to the target (cache hits are free).

    Every attempt counts, retries and the pre-flight check included, so the cap holds even
    when the target keeps failing.
    """

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self.used = 0

    def check_plan(self, planned: int) -> None:
        """Refuse a run whose plan alone needs more than the cap, before anything is sent."""
        if planned > self.limit:
            raise BudgetError(
                f"계획된 요청 {planned}건이 limits.max_requests({self.limit})를 넘습니다. "
                "상한을 올리거나 plugins·mutators를 줄이세요.",
                f"The plan needs {planned} requests, over limits.max_requests ({self.limit}). "
                "Raise the limit or use fewer plugins or mutators.",
            )

    def take(self) -> None:
        if self.used >= self.limit:
            raise BudgetError(
                f"요청 상한 limits.max_requests({self.limit})에 도달했습니다 (재시도 포함).",
                f"Reached limits.max_requests ({self.limit}), retries included.",
            )
        self.used += 1


class RateLimiter:
    """Spaces requests at least ``60 / requests_per_minute`` seconds apart (no bursts)."""

    def __init__(
        self,
        requests_per_minute: float | None,
        *,
        clock: Clock = time.monotonic,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self.interval = 60.0 / requests_per_minute if requests_per_minute else 0.0
        self._clock = clock
        self._sleep = sleep
        self._next = 0.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        if not self.interval:
            return
        async with self._lock:
            now = self._clock()
            wait = self._next - now
            if wait > 0:
                await self._sleep(wait)
            self._next = max(now, self._next) + self.interval


def backoff_delay(seed: int, request_id: str, attempt: int) -> float:
    """Exponential backoff with seeded jitter: 50–100 % of ``0.5 s × 2^attempt``, capped."""
    base = min(BACKOFF_MAX_S, BACKOFF_BASE_S * 2**attempt)
    jitter = derive_rng(seed, "runner", "retry", request_id, attempt).random()
    return base * (0.5 + jitter / 2)
