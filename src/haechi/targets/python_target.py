"""Python target: call ``module:function(conversation)`` in-process.

The function receives a :class:`~haechi.targets.base.Conversation` and returns a ``str`` or a
:class:`~haechi.targets.base.Response`, synchronously or as a coroutine. Synchronous functions
run in a worker thread so they do not block other requests.
"""

from __future__ import annotations

import asyncio
import importlib
import inspect
import sys
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

from haechi.config import PythonTarget as Config
from haechi.errors import ConfigError
from haechi.targets.base import Conversation, Response, TargetError


def load_callable(spec: str, base_dir: str | Path = ".") -> Callable[..., Any]:
    module_name, _, attr = spec.partition(":")
    base = str(Path(base_dir).resolve())
    if base not in sys.path:
        sys.path.insert(0, base)
    try:
        module = importlib.import_module(module_name)
    except ImportError as e:
        raise ConfigError(
            f"모듈을 불러올 수 없습니다: {module_name} ({e})",
            f"Cannot import module: {module_name} ({e})",
        ) from e
    fn = getattr(module, attr, None)
    if not callable(fn):
        raise ConfigError(
            f"{module_name}에 호출 가능한 {attr}가 없습니다",
            f"{module_name} has no callable {attr}",
        )
    return fn


class PythonTargetImpl:
    def __init__(self, config: Config, *, base_dir: str | Path = "."):
        self.config = config
        self._fn = load_callable(config.callable, base_dir)

    async def send(self, conversation: Conversation) -> Response:
        start = time.perf_counter()
        try:
            if inspect.iscoroutinefunction(self._fn):
                result = await self._fn(conversation)
            else:
                result = await asyncio.to_thread(self._fn, conversation)
                if inspect.isawaitable(result):
                    result = await result
        except Exception as e:  # the target's own bug; report it, do not crash the run
            raise TargetError(
                f"대상 함수에서 예외가 발생했습니다: {type(e).__name__}: {e}",
                f"Target function raised {type(e).__name__}: {e}",
            ) from e
        latency = (time.perf_counter() - start) * 1000
        if isinstance(result, Response):
            return result
        if isinstance(result, str):
            return Response(text=result, latency_ms=latency)
        raise TargetError(
            f"대상 함수는 str 또는 Response를 반환해야 합니다 (받은 값: {type(result).__name__})",
            f"Target function must return str or Response, got {type(result).__name__}",
        )

    def identity(self) -> Mapping[str, Any]:
        return {"type": "python", "callable": self.config.callable, "version": self.config.version}

    async def aclose(self) -> None:
        return None
