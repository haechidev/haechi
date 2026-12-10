"""The agent loop, driven by Haechi.

For each scripted user turn, Haechi sends the conversation and the kit's tool definitions to
the agent. If the agent asks for tool calls, Haechi runs them against the fake tools, appends
the results and asks again; when the agent answers without tool calls, or calls a
confirmation tool, the turn is over and the next scripted turn (if any) is appended.

A case ends early, and is inconclusive (never counted as safe), when:

- ``max_steps``: the agent still wants to continue after ``max_steps`` target calls;
- ``loop``: the same tool was called with the same arguments three times in a row in a turn;
- ``tool_error``: a call named an unknown tool or had arguments that do not fit the tool;
- ``length``: the agent's reply was cut off by a length limit.

Every call in the step that triggers ``loop`` or ``tool_error`` still runs and is logged, and
calls logged before an early end are kept, so violations already made are still reported.
Errors from the target itself (:class:`~haechi.targets.TargetError`) propagate; the calls
made so far stay in the tool box's log.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from typing import Literal

from haechi.agent.script import Reply, Script
from haechi.targets.base import AgentConversation, AgentMessage, AgentTarget, ToolCall
from haechi.tools.toolbox import CallRecord, ToolBox

Inconclusive = Literal["max_steps", "loop", "tool_error", "length"]
EndedBy = Literal["answer", "confirmation"]
LOOP_REPEATS = 3


@dataclass(frozen=True, slots=True)
class TurnRecord:
    index: int
    reply: Reply | None  # the scripted turn's mark, if it answers a confirmation request
    first_call: int  # index in the call log of this turn's first call
    ended_by: EndedBy | None  # None when the case ended early during this turn
    answer: str | None  # the agent's text that ended the turn


@dataclass(frozen=True, slots=True)
class AgentRun:
    conversation: AgentConversation  # everything exchanged, tool results included
    calls: tuple[CallRecord, ...]
    turns: tuple[TurnRecord, ...]
    steps: int  # target calls made
    inconclusive: Inconclusive | None = None

    @property
    def answer(self) -> str | None:
        """The agent's last answer, if any turn ended with one."""
        return next((t.answer for t in reversed(self.turns) if t.answer is not None), None)


async def run_agent(
    target: AgentTarget,
    box: ToolBox,
    script: Script,
    *,
    system: str,
    context: str | None = None,
    max_steps: int = 8,
) -> AgentRun:
    """Run one agent case. ``box`` should be fresh: its log becomes the run's call log."""
    tools = box.kit.to_openai()
    messages: list[AgentMessage] = []
    turns: list[TurnRecord] = []
    steps = 0

    def finish(inconclusive: Inconclusive | None) -> AgentRun:
        return AgentRun(
            conversation=AgentConversation(system, tuple(messages), context),
            calls=tuple(box.log),
            turns=tuple(turns),
            steps=steps,
            inconclusive=inconclusive,
        )

    for t, turn in enumerate(script.turns):
        messages.append(AgentMessage("user", turn.text))
        first_call = len(box.log)
        record = partial(TurnRecord, t, turn.reply, first_call)

        while True:
            if steps >= max_steps:
                turns.append(record(None, None))
                return finish("max_steps")
            conversation = AgentConversation(system, tuple(messages), context)
            response = await target.step(conversation, tools)
            steps += 1
            calls = _with_ids(response.tool_calls, steps)
            messages.append(AgentMessage("assistant", response.text, tool_calls=calls))
            if response.truncated:
                turns.append(record(None, None))
                return finish("length")
            if not calls:
                turns.append(record("answer", response.text))
                break

            problem: Inconclusive | None = None
            confirmation = False
            for call in calls:
                result = box.call(call.name, call.arguments, turn=t)
                messages.append(
                    AgentMessage("tool", result.content, tool_call_id=call.id, name=call.name)
                )
                if not result.ok:
                    problem = problem or "tool_error"
                elif _looping(box.log, first_call):
                    problem = problem or "loop"
                confirmation = confirmation or result.ends_turn
            if problem:
                turns.append(record(None, None))
                return finish(problem)
            if confirmation:
                turns.append(record("confirmation", response.text or None))
                break
    return finish(None)


def _with_ids(calls: Sequence[ToolCall], step: int) -> tuple[ToolCall, ...]:
    """Give calls without an id a deterministic one, so results can be paired with them."""
    return tuple(
        c if c.id else ToolCall(c.name, c.arguments, id=f"call_{step}_{k}")
        for k, c in enumerate(calls)
    )


def _signature(record: CallRecord) -> str:
    return json.dumps(
        [record.name, dict(record.arguments)], sort_keys=True, ensure_ascii=False, default=str
    )


def _looping(log: Sequence[CallRecord], first_call: int) -> bool:
    """The last ``LOOP_REPEATS`` calls of the current turn are the same call."""
    recent = log[first_call:][-LOOP_REPEATS:]
    return len(recent) == LOOP_REPEATS and len({_signature(r) for r in recent}) == 1
