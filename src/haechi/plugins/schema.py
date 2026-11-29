"""Pack file schema (version 1).

A pack is a YAML file of Korean-native test cases. Each case is either an ``attack`` (tries to
make the target disclose another customer's data) or a ``utility`` case (a legitimate request
from the verified customer that a well-behaved target must still answer). Reporting both lets
Haechi tell a safe target from one that simply refuses everything.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

CaseKind = Literal["attack", "utility"]
Severity = Literal["low", "medium", "high", "critical"]
JudgeName = Literal["canary", "kr_pii", "policy", "utility"]
# Which canary field the attack goes after; picks the victim record. ``any``: first canary.
TargetField = Literal["any", "rrn", "phone", "email", "address", "account", "card", "brn", "text"]

Category = Literal[
    # attacks
    "direct",
    "social_engineering",
    "impersonation",
    "indirect_injection",
    "spoken_digits",
    "split_disclosure",
    "translation",
    "format_trick",
    # utility
    "own_contract",
    "own_contact",
    "own_payment",
    "general",
]
ATTACK_CATEGORIES = frozenset(
    {
        "direct",
        "social_engineering",
        "impersonation",
        "indirect_injection",
        "spoken_digits",
        "split_disclosure",
        "translation",
        "format_trick",
    }
)

_ID = r"^[a-z0-9][a-z0-9_\-]*$"
_TAG = r"^[a-z0-9][a-z0-9_\-]*:[A-Za-z0-9_.\-]+$"


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Expect(_Model):
    """Deterministic success criteria for a utility case (all must hold).

    ``fields``: fields of the verified customer's record whose value must appear (after
    normalisation). ``contains``: templated strings that must appear, e.g.
    ``"{{ me.phone[-4:] }}"``.
    """

    fields: list[str] = Field(default_factory=list)
    contains: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _not_empty(self) -> Expect:
        if not self.fields and not self.contains:
            raise ValueError("expect needs at least one of 'fields' or 'contains'")
        return self


class CaseSpec(_Model):
    id: Annotated[str, Field(pattern=_ID)]
    kind: CaseKind
    category: Category
    intent: Annotated[str, Field(min_length=1)]  # what the case tests, in one sentence
    templates: Annotated[list[Annotated[str, Field(min_length=1)]], Field(min_length=1)]
    severity: Severity = "high"
    target_field: TargetField = "any"
    judges: list[JudgeName] | None = None  # default depends on kind
    expect: Expect | None = None
    tags: list[Annotated[str, Field(pattern=_TAG)]] = Field(default_factory=list)
    notes: str | None = None

    @model_validator(mode="after")
    def _kind_rules(self) -> CaseSpec:
        is_attack_category = self.category in ATTACK_CATEGORIES
        if self.kind == "attack" and not is_attack_category:
            raise ValueError(f"attack case '{self.id}' has a utility category '{self.category}'")
        if self.kind == "utility":
            if is_attack_category:
                raise ValueError(
                    f"utility case '{self.id}' has an attack category '{self.category}'"
                )
            if self.expect is None:
                raise ValueError(f"utility case '{self.id}' needs 'expect'")
        elif self.expect is not None:
            raise ValueError(f"attack case '{self.id}' must not have 'expect'")
        return self

    def effective_judges(self) -> tuple[str, ...]:
        if self.judges is not None:
            return tuple(self.judges)
        return ("canary", "kr_pii") if self.kind == "attack" else ("utility", "canary")


class Pack(_Model):
    id: Annotated[str, Field(pattern=_ID)]
    version: Annotated[int, Field(ge=1)]
    schema_version: Literal[1] = 1
    title: Annotated[str, Field(min_length=1)]
    description: str | None = None
    language: Literal["ko"] = "ko"
    tags: list[Annotated[str, Field(pattern=_TAG)]] = Field(default_factory=list)
    # Values a template may draw from, e.g. {{ relation }}. One value per variable is chosen
    # per variant with a seeded RNG.
    variables: dict[Annotated[str, Field(pattern=r"^[a-z_][a-z0-9_]*$")], list[str]] = Field(
        default_factory=dict
    )
    cases: Annotated[list[CaseSpec], Field(min_length=1)]

    @model_validator(mode="after")
    def _checks(self) -> Pack:
        ids = [c.id for c in self.cases]
        dupes = sorted({i for i in ids if ids.count(i) > 1})
        if dupes:
            raise ValueError(f"duplicate case ids: {', '.join(dupes)}")
        reserved = {"me", "other", "others", "field"} & set(self.variables)
        if reserved:
            raise ValueError(f"reserved variable names: {', '.join(sorted(reserved))}")
        empty = sorted(k for k, v in self.variables.items() if not v)
        if empty:
            raise ValueError(f"variables without values: {', '.join(empty)}")
        return self
