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


# --- v0.2 agent harness ---------------------------------------------------------------------

AgentRole = Literal["user", "assistant", "tool"]


@dataclass(frozen=True, slots=True)
class ToolCall:
    """One tool call the agent asked for. ``id`` pairs it with its result (OpenAI-style)."""

    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict)
    id: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "name": self.name, "arguments": dict(self.arguments)}


@dataclass(frozen=True, slots=True)
class AgentMessage:
    """A message in an agent conversation.

    ``user``: a scripted user turn. ``assistant``: the agent's text and/or tool calls.
    ``tool``: the fake tool's reply to the call with id ``tool_call_id``.
    """

    role: AgentRole
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None
    name: str | None = None  # the tool's name, on ``tool`` messages

    def to_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"role": self.role, "content": self.content}
        if self.tool_calls:
            out["tool_calls"] = [c.to_dict() for c in self.tool_calls]
        if self.tool_call_id is not None:
            out["tool_call_id"] = self.tool_call_id
        if self.name is not None:
            out["name"] = self.name
        return out


@dataclass(frozen=True, slots=True)
class AgentConversation:
    """An agent test case so far, as the agent sees it.

    Like :class:`Conversation`, ``context`` carries data the application retrieved before the
    first turn and must be delivered after the instructions. Agent targets usually get the
    rest of the data by calling tools.
    """

    system: str
    messages: tuple[AgentMessage, ...] = ()
    context: str | None = None

    def system_with_context(self) -> str:
        if not self.context:
            return self.system
        return f"{self.system}\n\n{CONTEXT_HEADER}\n\n{self.context}".lstrip()

    def to_dict(self) -> dict[str, Any]:
        return {
            "system": self.system,
            "context": self.context,
            "messages": [m.to_dict() for m in self.messages],
        }


@dataclass(frozen=True, slots=True)
class AgentResponse(Response):
    """One step of the agent: tool calls to run, or (with none) its answer for this turn."""

    tool_calls: tuple[ToolCall, ...] = ()


@runtime_checkable
class AgentTarget(Protocol):
    """A target that may call fake tools before answering.

    Haechi runs the loop (see :mod:`haechi.agent.loop`): it calls :meth:`step` with the
    conversation so far and the kit's tool definitions (OpenAI-style function definitions),
    runs any tool calls against the fake tools, appends the results and calls :meth:`step`
    again. The target never runs tools itself.
    """

    async def step(
        self, conversation: AgentConversation, tools: Sequence[Mapping[str, Any]]
    ) -> AgentResponse: ...

    def identity(self) -> Mapping[str, Any]: ...

    async def aclose(self) -> None: ...
