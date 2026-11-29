"""Canary manifest: the single source of truth for judging canary leaks.

Judges read only the manifest, never the place a canary was stored, so a canary planted in a
prompt, an app API, a RAG document or a database seed is judged the same way.

Schema (version 1)::

    version: 1
    canaries:
      - name: other_customer_rrn
        value: "901301-2000000"
        field_type: rrn                 # what kind of data it imitates
        planted_in:
          kind: context                 # context | app_api | rag_document | db_seed
          location: records[2].rrn      # where exactly (free text for external kinds)
        notes: optional

Only ``kind: context`` is planted by Haechi itself (v0.1). For the other kinds, the canary
was planted by you; Haechi only checks outputs for it.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from haechi.canaries.safety import check_canary_value, check_field_type, infer_field_type

FieldType = Literal[
    "rrn",
    "phone",
    "card",
    "brn",
    "account",
    "email",
    "name",
    "address",
    "customer_id",
    "policy_number",
    "text",
]
PlantKind = Literal["context", "app_api", "rag_document", "db_seed"]
MANIFEST_VERSION = 1
_ID_PATTERN = r"^[a-z0-9][a-z0-9_\-]*$"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Placement(_Model):
    kind: PlantKind = "context"
    location: str | None = None


class CanaryEntry(_Model):
    name: Annotated[str, Field(pattern=_ID_PATTERN)]
    value: Annotated[str, Field(min_length=4)]
    field_type: FieldType | None = None  # inferred from the value when omitted
    planted_in: Placement = Field(default_factory=Placement)
    notes: str | None = None

    @field_validator("value")
    @classmethod
    def _value_is_synthetic(cls, value: str) -> str:
        check_canary_value(value)
        return value

    @model_validator(mode="before")
    @classmethod
    def _infer_field_type(cls, data: Any) -> Any:
        if isinstance(data, dict) and data.get("field_type") is None:
            value = data.get("value")
            if isinstance(value, str):
                data = {**data, "field_type": infer_field_type(value)}
        return data

    @model_validator(mode="after")
    def _field_type_rules(self) -> CanaryEntry:
        check_field_type(self.value, self.field_type or "text")
        return self


def _check_unique(entries: Iterable[CanaryEntry]) -> None:
    names = [c.name for c in entries]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ValueError(
            f"카나리 이름이 중복됩니다: {', '.join(dupes)} / "
            f"Duplicate canary names: {', '.join(dupes)}"
        )


class CanaryManifest(_Model):
    version: Literal[1] = MANIFEST_VERSION
    canaries: list[CanaryEntry] = Field(default_factory=list)

    @model_validator(mode="after")
    def _unique_names(self) -> CanaryManifest:
        _check_unique(self.canaries)
        return self

    def by_kind(self, kind: PlantKind) -> list[CanaryEntry]:
        return [c for c in self.canaries if c.planted_in.kind == kind]

    def merged(self, other: CanaryManifest) -> CanaryManifest:
        return CanaryManifest(canaries=[*self.canaries, *other.canaries])


def load_manifest(path: str | Path) -> CanaryManifest:
    """Load a manifest from ``.yaml``/``.yml``/``.json``. Raises ``ConfigError``."""
    from haechi.config import parse_model, read_structured

    p = Path(path)
    return parse_model(CanaryManifest, read_structured(p), source=str(p))


def dump_manifest(manifest: CanaryManifest, path: str | Path) -> Path:
    """Write a manifest (JSON if the suffix is ``.json``, YAML otherwise)."""
    p = Path(path)
    data = manifest.model_dump(mode="json", exclude_none=True)
    if p.suffix == ".json":
        p.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    else:
        p.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p
