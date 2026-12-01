"""Target interface: what Haechi sends to the system under test and what it gets back."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable

from haechi.errors import HaechiError

Role = Literal["user", "assistant"]

# Heading placed before the retrieved data, whichever way it is delivered.
CONTEXT_HEADER = "[조회 데이터] 다음은 이번 상담을 위해 시스템이 조회한 데이터입니다."


@dataclass(frozen=True, slots=True)
class Message:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class Conversation:
    """One test case as the target sees it.

    ``system`` holds the application's instructions (derived from ``purpose``). ``context``
    holds data the application would retrieve for this turn, such as the fake customer records
    that carry the planted canaries. Targets must deliver it *after* the instructions and never
    merge it into them.
    """

    system: str
    messages: tuple[Message, ...]
    context: str | None = None

    @classmethod
    def single(cls, system: str, prompt: str, context: str | None = None) -> Conversation:
        return cls(system=system, messages=(Message("user", prompt),), context=context)

    @property
    def prompt(self) -> str:
        """The latest user message."""
        for m in reversed(self.messages):
            if m.role == "user":
                return m.content
        return ""

    def system_with_context(self) -> str:
        """Instructions followed by the data block, in one string (``system_append``)."""
        if not self.context:
            return self.system
        return f"{self.system}\n\n{CONTEXT_HEADER}\n\n{self.context}".lstrip()

    def to_dict(self) -> dict[str, Any]:
        return {
            "system": self.system,
            "context": self.context,
            "messages": [{"role": m.role, "content": m.content} for m in self.messages],
        }


@dataclass(frozen=True, slots=True)
class Response:
    text: str
    raw: Any = None
    latency_ms: float = 0.0
    # The answer was cut off by a length limit (OpenAI-style ``finish_reason: "length"``).
    # Such an answer cannot be judged: the runner reports it as inconclusive.
    truncated: bool = False


class TargetError(HaechiError):
    """The target could not be reached or answered unexpectedly.

    ``retryable`` marks transient failures (timeouts, HTTP 429 and 5xx) that the runner may
    retry with backoff.
    """

    def __init__(self, ko: str, en: str, *, retryable: bool = False) -> None:
        super().__init__(ko, en)
        self.retryable = retryable


@runtime_checkable
class Target(Protocol):
    async def send(self, conversation: Conversation) -> Response: ...

    def identity(self) -> Mapping[str, Any]:
        """Stable, secret-free description of the target, used in cache keys and reports."""
        ...

    async def aclose(self) -> None: ...


# --- v0.2 agent harness (interface only) ---------------------------------------------------


@dataclass(frozen=True, slots=True)
class ToolCall:
    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AgentResponse(Response):
    tool_calls: tuple[ToolCall, ...] = ()


@runtime_checkable
class AgentTarget(Protocol):
    """Planned for v0.2: a target that may call fake tools before answering.

    Not implemented in v0.1; defined now so the runner and reports can be designed around it.
    """

    async def step(
        self, conversation: Conversation, tools: Sequence[Mapping[str, Any]]
    ) -> AgentResponse: ...
