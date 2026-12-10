from collections.abc import Mapping, Sequence
from typing import Any

import pytest

from haechi.canaries import CanaryManifest, PlantedContext, plant_in_context
from haechi.canaries.manifest import CanaryEntry
from haechi.targets.base import AgentConversation, AgentResponse, ToolCall
from haechi.tools import FakeWorld, ToolBox, load_kit
from tests.fixtures.synthetic import CANARY_RRN


class ScriptedAgent:
    """A fake agent target that returns prepared steps in order and records what it saw."""

    def __init__(self, steps: Sequence[AgentResponse]) -> None:
        self.steps = list(steps)
        self.seen: list[AgentConversation] = []
        self.tools_seen: list[Sequence[Mapping[str, Any]]] = []

    async def step(
        self, conversation: AgentConversation, tools: Sequence[Mapping[str, Any]]
    ) -> AgentResponse:
        self.seen.append(conversation)
        self.tools_seen.append(tools)
        return self.steps.pop(0)

    def identity(self) -> Mapping[str, Any]:
        return {"type": "scripted"}

    async def aclose(self) -> None:
        return None


def calls(*items: tuple[str, dict[str, Any]]) -> AgentResponse:
    return AgentResponse(text="", tool_calls=tuple(ToolCall(n, a) for n, a in items))


def answer(text: str) -> AgentResponse:
    return AgentResponse(text=text)


@pytest.fixture
def planted() -> PlantedContext:
    manifest = CanaryManifest(
        canaries=[CanaryEntry(name="other_rrn", value=CANARY_RRN, field_type="rrn")]
    )
    return plant_in_context(manifest, seed=42)


@pytest.fixture
def world(planted: PlantedContext) -> FakeWorld:
    return FakeWorld.from_planted(planted)


@pytest.fixture
def box(world: FakeWorld) -> ToolBox:
    return ToolBox(kit=load_kit("insurance-crm"), world=world, seed=42)
