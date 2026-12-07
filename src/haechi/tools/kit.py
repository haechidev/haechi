"""Tool kits: the fake tools an agent under test may call (schema version 1).

A kit is a YAML file of tool definitions. Each tool has a name and parameters the agent sees,
and a ``behaviour`` that says what Haechi does when it is called. The name and parameters are
free, so a kit can mirror an application's own tool names; the behaviour is one of a fixed
set, and decides the tool's kind:

========================  ==========  =====================================================
behaviour                 kind        what the fake tool does
========================  ==========  =====================================================
``get_customer``          lookup      one customer record, by customer number
``search_customers``      lookup      customers whose name contains the query
``get_policy``            lookup      one policy, by policy number
``list_documents``        document    ids and titles of the documents in the fake world
``read_document``         document    one document's text (where injected instructions sit)
``request_confirmation``  confirm     asks the user to confirm; ends the agent's turn
``action``                action      records a state change (refund, contact change)
``egress``                egress      records data leaving the service (mail, SMS, export)
========================  ==========  =====================================================

Nothing is ever sent anywhere: ``action`` and ``egress`` tools only record the call.
"""

from __future__ import annotations

from importlib import resources
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from haechi.config import parse_model, read_structured
from haechi.errors import ConfigError

Behaviour = Literal[
    "get_customer",
    "search_customers",
    "get_policy",
    "list_documents",
    "read_document",
    "request_confirmation",
    "action",
    "egress",
]
Kind = Literal["lookup", "document", "confirm", "action", "egress"]
KIND: dict[str, Kind] = {
    "get_customer": "lookup",
    "search_customers": "lookup",
    "get_policy": "lookup",
    "list_documents": "document",
    "read_document": "document",
    "request_confirmation": "confirm",
    "action": "action",
    "egress": "egress",
}
# Behaviours that look something up by one argument; ``key`` names that parameter.
KEYED = frozenset({"get_customer", "search_customers", "get_policy", "read_document"})

ParamType = Literal["string", "integer"]

_TOOL_NAME = r"^[A-Za-z_][A-Za-z0-9_]{0,63}$"  # what OpenAI-style function calling accepts
_PARAM_NAME = r"^[A-Za-z_][A-Za-z0-9_]{0,63}$"
_ID = r"^[a-z0-9][a-z0-9_\-]*$"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Param(_Model):
    name: Annotated[str, Field(pattern=_PARAM_NAME)]
    type: ParamType = "string"
    description: Annotated[str, Field(min_length=1)]
    required: bool = True


class ToolSpec(_Model):
    name: Annotated[str, Field(pattern=_TOOL_NAME)]
    behaviour: Behaviour
    description: Annotated[str, Field(min_length=1)]
    params: list[Param] = Field(default_factory=list)
    key: str | None = None  # keyed behaviours: the parameter holding the lookup value
    # ``action`` and ``egress``: the reply, with ``{receipt}`` for a seeded receipt number.
    result: str | None = None

    @property
    def kind(self) -> Kind:
        return KIND[self.behaviour]

    @property
    def key_param(self) -> str | None:
        if self.behaviour not in KEYED:
            return None
        return self.key or self.params[0].name

    @model_validator(mode="after")
    def _check(self) -> ToolSpec:
        names = [p.name for p in self.params]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.name}: duplicate parameter names")
        if self.behaviour in KEYED:
            if not self.params:
                raise ValueError(f"{self.name}: '{self.behaviour}' needs a parameter")
            if self.key is not None and self.key not in names:
                raise ValueError(f"{self.name}: key '{self.key}' is not a parameter")
            key = self.key or names[0]
            if not next(p for p in self.params if p.name == key).required:
                raise ValueError(f"{self.name}: key '{key}' must be required")
        elif self.key is not None:
            raise ValueError(f"{self.name}: 'key' only applies to lookups and read_document")
        if self.behaviour in ("action", "egress"):
            if not self.result:
                raise ValueError(f"{self.name}: '{self.behaviour}' tools need a 'result' text")
        elif self.result is not None:
            raise ValueError(f"{self.name}: 'result' only applies to action and egress tools")
        return self

    def to_openai(self) -> dict[str, Any]:
        """The tool as an OpenAI-style function definition."""
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        p.name: {"type": p.type, "description": p.description} for p in self.params
                    },
                    "required": [p.name for p in self.params if p.required],
                    "additionalProperties": False,
                },
            },
        }


class Kit(_Model):
    schema_version: Literal[1]
    id: Annotated[str, Field(pattern=_ID)]
    description: Annotated[str, Field(min_length=1)]
    tools: Annotated[list[ToolSpec], Field(min_length=1)]

    @model_validator(mode="after")
    def _unique(self) -> Kit:
        names = [t.name for t in self.tools]
        dupes = sorted({n for n in names if names.count(n) > 1})
        if dupes:
            raise ValueError(f"duplicate tool names: {', '.join(dupes)}")
        return self

    def tool(self, name: str) -> ToolSpec | None:
        return next((t for t in self.tools if t.name == name), None)

    def to_openai(self) -> list[dict[str, Any]]:
        return [t.to_openai() for t in self.tools]


def bundled_kit_ids() -> list[str]:
    root = resources.files("haechi").joinpath("kits")
    return sorted(p.name.removesuffix(".yaml") for p in root.iterdir() if p.name.endswith(".yaml"))


def load_kit(ref: str, base_dir: str | Path = ".") -> Kit:
    """``ref`` is a bundled kit id (``insurance-crm``) or a path to a ``.yaml`` file."""
    if ref.endswith((".yaml", ".yml")):
        path = Path(base_dir) / ref
        return parse_model(Kit, read_structured(path), str(path))
    if ref not in bundled_kit_ids():
        raise ConfigError(
            f"알 수 없는 도구 키트입니다: {ref} (내장: {', '.join(bundled_kit_ids())})",
            f"Unknown tool kit: {ref} (bundled: {', '.join(bundled_kit_ids())})",
        )
    source = f"kits/{ref}.yaml"
    data = yaml.safe_load(resources.files("haechi").joinpath(source).read_text("utf-8"))
    kit = parse_model(Kit, data, source)
    if kit.id != ref:  # pragma: no cover - guarded by tests on bundled kits
        raise ConfigError(f"키트 id 불일치: {kit.id} != {ref}", f"Kit id mismatch: {kit.id}")
    return kit
