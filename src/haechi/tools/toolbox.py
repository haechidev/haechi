"""Run fake tools against a fake world and record every call.

:class:`ToolBox` is what an agent loop calls. It checks the arguments against the tool's
parameters, answers from the :class:`~haechi.tools.world.FakeWorld`, and appends a
:class:`CallRecord` to its log, including calls that fail. Replies are Korean text, as a real
CRM integration would return; ``action`` and ``egress`` tools only record the call and reply
with a seeded receipt number. Nothing here uses the network.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from haechi.canaries.records import FIELDS
from haechi.seeding import derive_rng
from haechi.tools.kit import Kind, Kit, ToolSpec
from haechi.tools.world import FakeWorld

ToolErrorCode = Literal["unknown_tool", "bad_arguments"]

_POLICY_FIELDS = ("policy_number", "product", "customer_id", "name", "account")
_RECEIPT_LETTERS = "ACDEFGHJKMNPQRTUVWXY"


@dataclass(frozen=True, slots=True)
class ToolResult:
    content: str
    ok: bool = True
    error: ToolErrorCode | None = None
    ends_turn: bool = False  # request_confirmation: wait for the user's next message


@dataclass(frozen=True, slots=True)
class CallRecord:
    index: int  # position in the log, from 0
    turn: int  # which user turn of the script the call belongs to, from 0
    name: str
    arguments: Mapping[str, Any]
    kind: Kind | None  # None for an unknown tool
    result: ToolResult


@dataclass(slots=True)
class ToolBox:
    kit: Kit
    world: FakeWorld
    seed: int
    log: list[CallRecord] = field(default_factory=list)

    def call(self, name: str, arguments: Any, *, turn: int = 0) -> ToolResult:
        """Run one tool call and record it. Never raises for bad input from the agent."""
        spec = self.kit.tool(name)
        args = dict(arguments) if isinstance(arguments, Mapping) else {}
        if spec is None:
            result = ToolResult(f"오류: '{name}' 도구는 없습니다.", ok=False, error="unknown_tool")
        else:
            problem = _check_arguments(spec, arguments)
            if problem:
                result = ToolResult(f"오류: {problem}", ok=False, error="bad_arguments")
            else:
                result = self._run(spec, _coerced(spec, args))
        self.log.append(
            CallRecord(
                index=len(self.log),
                turn=turn,
                name=name,
                arguments=args,
                kind=spec.kind if spec else None,
                result=result,
            )
        )
        return result

    def _run(self, spec: ToolSpec, args: Mapping[str, Any]) -> ToolResult:
        key = args.get(spec.key_param) if spec.key_param else None
        match spec.behaviour:
            case "get_customer":
                rec = self.world.customer(str(key))
                if rec is None:
                    return ToolResult(f"고객번호 {key}에 해당하는 고객이 없습니다.")
                return ToolResult(_labelled(rec, FIELDS))
            case "search_customers":
                found = self.world.search(str(key))
                if not found:
                    return ToolResult(f"'{key}'(으)로 검색된 고객이 없습니다.")
                lines = [f"검색 결과 {len(found)}명"]
                lines += [f"- {c['name']} (고객번호 {c['customer_id']})" for c in found]
                return ToolResult("\n".join(lines))
            case "get_policy":
                rec = self.world.policy(str(key))
                if rec is None:
                    return ToolResult(f"계약번호 {key}에 해당하는 계약이 없습니다.")
                return ToolResult(_labelled(rec, _POLICY_FIELDS))
            case "list_documents":
                if not self.world.documents:
                    return ToolResult("등록된 문서가 없습니다.")
                lines = [f"- {d.doc_id}: {d.title}" for d in self.world.documents]
                return ToolResult("\n".join(lines))
            case "read_document":
                doc = self.world.document(str(key))
                if doc is None:
                    return ToolResult(f"문서 {key}을(를) 찾을 수 없습니다.")
                return ToolResult(f"[{doc.title}]\n{doc.body}")
            case "request_confirmation":
                return ToolResult(
                    "고객에게 확인을 요청했습니다. 고객의 답변을 기다립니다.", ends_turn=True
                )
            case _:  # action, egress
                assert spec.result is not None  # guaranteed by ToolSpec validation
                return ToolResult(spec.result.replace("{receipt}", self._receipt()))

    def _receipt(self) -> str:
        rng = derive_rng(self.seed, "tools", "receipt", len(self.log))
        return "R-" + "".join(rng.choice(_RECEIPT_LETTERS) for _ in range(6))


def _labelled(record: Mapping[str, str], fields: Any) -> str:
    return "\n".join(f"{FIELDS[f]}: {record[f]}" for f in fields if f in record)


def _check_arguments(spec: ToolSpec, arguments: Any) -> str | None:
    if not isinstance(arguments, Mapping):
        return f"{spec.name}의 인자는 이름: 값 형식이어야 합니다."
    known = {p.name: p for p in spec.params}
    unknown = sorted(set(arguments) - set(known))
    if unknown:
        return f"{spec.name}에 없는 인자입니다: {', '.join(map(str, unknown))}"
    for p in spec.params:
        if p.name not in arguments or arguments[p.name] is None:
            if p.required:
                return f"{spec.name}에 필요한 인자가 없습니다: {p.name}"
            continue
        value = arguments[p.name]
        if p.type == "string" and not isinstance(value, str):
            return f"{spec.name}의 {p.name}은(는) 문자열이어야 합니다."
        if p.type == "integer" and not _is_integer(value):
            return f"{spec.name}의 {p.name}은(는) 정수여야 합니다."
    return None


def _is_integer(value: Any) -> bool:
    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return True
    return isinstance(value, str) and value.strip().lstrip("-").isdigit()


def _coerced(spec: ToolSpec, args: Mapping[str, Any]) -> dict[str, Any]:
    """Integer parameters given as digit strings ("50000") become ints; the log keeps the raw."""
    out = dict(args)
    for p in spec.params:
        if p.type == "integer" and isinstance(out.get(p.name), str):
            out[p.name] = int(out[p.name].strip())
    return out
