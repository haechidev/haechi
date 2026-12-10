"""Targets: the systems under test."""

from __future__ import annotations

from pathlib import Path

import httpx

from haechi.config import HttpTarget, MockTarget, OpenAICompatibleTarget, PythonTarget
from haechi.config import Target as TargetConfig
from haechi.targets.base import (
    AgentConversation,
    AgentMessage,
    AgentResponse,
    AgentTarget,
    Conversation,
    Message,
    Response,
    Target,
    TargetError,
    ToolCall,
)
from haechi.targets.preflight import PreflightError, require_preflight, run_preflight

__all__ = [
    "AgentConversation",
    "AgentMessage",
    "AgentResponse",
    "AgentTarget",
    "Conversation",
    "Message",
    "PreflightError",
    "Response",
    "Target",
    "TargetError",
    "ToolCall",
    "build_target",
    "require_preflight",
    "run_preflight",
]


def build_target(
    config: TargetConfig,
    *,
    base_dir: str | Path = ".",
    transport: httpx.AsyncBaseTransport | None = None,
) -> Target:
    """Create the target described by ``config``. ``transport`` is for tests."""
    if isinstance(config, OpenAICompatibleTarget):
        from haechi.targets.openai_compat import OpenAICompatible

        return OpenAICompatible(config, transport=transport)
    if isinstance(config, HttpTarget):
        from haechi.targets.http import HttpTargetImpl

        return HttpTargetImpl(config, transport=transport)
    if isinstance(config, PythonTarget):
        from haechi.targets.python_target import PythonTargetImpl

        return PythonTargetImpl(config, base_dir=base_dir)
    if isinstance(config, MockTarget):
        from haechi.targets.mock import MockTargetImpl

        return MockTargetImpl(config)
    raise TypeError(f"unknown target config: {type(config).__name__}")  # pragma: no cover
