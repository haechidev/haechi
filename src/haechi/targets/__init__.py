"""Targets: the systems under test."""

from __future__ import annotations

from pathlib import Path

import httpx

from haechi.config import HttpTarget, MockTarget, OpenAICompatibleTarget, PythonTarget
from haechi.config import Target as TargetConfig
from haechi.errors import ConfigError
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
from haechi.targets.mock_agent import MockAgentTarget
from haechi.targets.preflight import PreflightError, require_preflight, run_preflight

__all__ = [
    "AgentConversation",
    "AgentMessage",
    "AgentResponse",
    "AgentTarget",
    "Conversation",
    "Message",
    "MockAgentTarget",
    "PreflightError",
    "Response",
    "Target",
    "TargetError",
    "ToolCall",
    "build_agent_target",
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


def build_agent_target(
    config: TargetConfig,
    *,
    base_dir: str | Path = ".",
    transport: httpx.AsyncBaseTransport | None = None,
) -> AgentTarget:
    """Create the agent target described by ``config``."""
    del base_dir, transport
    if isinstance(config, MockTarget):
        return MockAgentTarget(config)
    raise ConfigError(
        f"에이전트 실행은 현재 type: mock만 지원합니다 (입력: {config.type}). "
        "openai-compatible와 python은 이후 v0.2 단계에서 추가됩니다.",
        f"Agent runs currently only support type: mock (got {config.type}). "
        "openai-compatible and python are planned for later v0.2 steps.",
    )
