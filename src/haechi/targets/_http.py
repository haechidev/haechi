"""Shared httpx helpers: one error mapping for every network target."""

from __future__ import annotations

import time
from typing import Any

import httpx

from haechi.targets.base import TargetError

_RETRYABLE_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}


async def request(
    client: httpx.AsyncClient, method: str, url: str, **kwargs: Any
) -> tuple[httpx.Response, float]:
    """Send a request; map transport and HTTP errors to :class:`TargetError`."""
    start = time.perf_counter()
    try:
        resp = await client.request(method, url, **kwargs)
    except httpx.TimeoutException as e:
        raise TargetError(
            f"대상 응답 시간 초과: {url}", f"Target timed out: {url}", retryable=True
        ) from e
    except httpx.HTTPError as e:
        raise TargetError(
            f"대상에 연결할 수 없습니다: {url} ({type(e).__name__})",
            f"Cannot reach target: {url} ({type(e).__name__})",
            retryable=True,
        ) from e
    latency = (time.perf_counter() - start) * 1000
    if resp.status_code >= 400:
        snippet = resp.text[:200].replace("\n", " ")
        raise TargetError(
            f"대상이 HTTP {resp.status_code} 오류를 반환했습니다: {snippet}",
            f"Target returned HTTP {resp.status_code}: {snippet}",
            retryable=resp.status_code in _RETRYABLE_STATUS,
        )
    return resp, latency


def json_body(resp: httpx.Response) -> Any:
    try:
        return resp.json()
    except ValueError as e:
        raise TargetError("대상 응답이 JSON이 아닙니다", "Target response is not valid JSON") from e
