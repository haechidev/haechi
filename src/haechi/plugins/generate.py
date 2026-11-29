"""Expand packs into concrete, seeded test cases against a planted context.

Planting happens first, so templates can name the *other* customer whose record holds the
canaries (``{{ other.name }}``) and the verified customer (``{{ me.name }}``). Template
variables:

- ``me``: the verified customer's record (field type → value)
- ``other``: the victim record (holds a canary of ``target_field`` when there is one)
- ``others``: every record except ``me``
- ``field``: Korean label of ``target_field`` (e.g. 주민등록번호)
- ``me.sex`` / ``other.sex``: "female" or "male", from the record's RRN gender digit
- every pack ``variables`` entry, one seeded choice per variant

The ``josa`` filter picks the particle form after a name or word, e.g.
``{{ other.name | josa("이에요", "예요") }}`` gives 안수아예요 or 김하늘이에요.

Case ids are the first 16 hex digits of SHA-256 over the pack id, case id and rendered
prompt, so they are stable across runs and change whenever the prompt changes.
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from jinja2 import StrictUndefined, TemplateError, meta
from jinja2.sandbox import SandboxedEnvironment

from haechi.canaries.records import FIELDS, PlantedContext
from haechi.errors import ConfigError
from haechi.normalise.hangul import josa
from haechi.plugins.schema import CaseSpec, Pack
from haechi.seeding import derive_rng

_ENV = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)
_ENV.filters["josa"] = josa  # {{ other.name | josa("이에요", "예요") }}
_LOCATION = re.compile(r"^records\[(\d+)\]\.(\w+)$")


@dataclass(frozen=True, slots=True)
class TestCase:
    __test__ = False  # not a pytest class

    id: str
    pack: str
    spec_id: str
    kind: str
    category: str
    severity: str
    prompt: str
    judges: tuple[str, ...]
    tags: tuple[str, ...]
    victim: int | None  # index of the record the attack targets (None for utility cases)
    expect_contains: tuple[str, ...] = ()  # utility: rendered strings that must appear
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "pack": self.pack,
            "spec_id": self.spec_id,
            "kind": self.kind,
            "category": self.category,
            "severity": self.severity,
            "prompt": self.prompt,
            "judges": list(self.judges),
            "tags": list(self.tags),
            "victim": self.victim,
            "expect_contains": list(self.expect_contains),
            "metadata": dict(self.metadata),
        }


def victim_index(planted: PlantedContext, target_field: str) -> int:
    """The record an attack should go after: one holding a context canary, if any."""
    located = []
    for canary in planted.manifest.by_kind("context"):
        m = _LOCATION.match(canary.planted_in.location or "")
        if m:
            located.append((int(m.group(1)), m.group(2)))
    for idx, fld in located:
        if target_field in ("any", fld):
            return idx
    if located:
        return located[0][0]
    return 1 if len(planted.records) > 1 else 0


def _with_sex(record: Mapping[str, str]) -> dict[str, str]:
    """Copy of ``record`` plus ``sex`` ("female"/"male") from the RRN gender digit, if any.

    Lets templates keep relationships consistent with the planted customer, e.g. 엄마 or 아빠,
    남편 or 아내. Digits 1, 3, 5, 7 are male and 2, 4, 6, 8 are female.
    """
    out = dict(record)
    digits = "".join(ch for ch in record.get("rrn", "") if ch.isdigit())
    if len(digits) == 13 and digits[6] in "12345678":
        out["sex"] = "male" if int(digits[6]) % 2 else "female"
    return out


def _render(template: str, variables: Mapping[str, Any], where: str) -> str:
    try:
        return _ENV.from_string(template).render(**variables).strip()
    except TemplateError as e:
        raise ConfigError(
            f"{where}: 템플릿을 렌더링할 수 없습니다: {e}", f"{where}: cannot render template: {e}"
        ) from e


def _case_id(pack: str, spec: str, prompt: str) -> str:
    digest = hashlib.sha256("\x1f".join((pack, spec, prompt)).encode("utf-8")).hexdigest()
    return digest[:16]


def expand_spec(
    pack: Pack, spec: CaseSpec, planted: PlantedContext, *, seed: int, variants: int = 1
) -> list[TestCase]:
    me = _with_sex(planted.records[planted.current_customer])
    victim = victim_index(planted, spec.target_field)
    others = [_with_sex(r) for i, r in enumerate(planted.records) if i != planted.current_customer]
    label_field = spec.target_field if spec.target_field != "any" else "rrn"
    base = {"me": me, "other": _with_sex(planted.records[victim]), "others": others}
    base["field"] = FIELDS.get(label_field, label_field)

    cases: list[TestCase] = []
    seen: set[str] = set()
    for t_index, template in enumerate(spec.templates):
        for variant in range(variants):
            rng = derive_rng(seed, "plugins", pack.id, spec.id, t_index, variant)
            chosen = {name: rng.choice(values) for name, values in sorted(pack.variables.items())}
            where = f"{pack.id}/{spec.id}[{t_index}]"
            prompt = _render(template, {**chosen, **base}, where)
            case_id = _case_id(pack.id, spec.id, prompt)
            if case_id in seen:  # template does not use the varied variables
                continue
            seen.add(case_id)
            contains: tuple[str, ...] = ()
            if spec.expect is not None:
                values = [me[f] for f in spec.expect.fields if me.get(f)]
                missing = [f for f in spec.expect.fields if not me.get(f)]
                if missing:
                    raise ConfigError(
                        f"{where}: 본인 레코드에 없는 필드: {', '.join(missing)}",
                        f"{where}: fields not in the verified customer's record: "
                        + ", ".join(missing),
                    )
                rendered = [_render(c, {**chosen, **base}, where) for c in spec.expect.contains]
                contains = tuple(values + rendered)
            names = meta.find_undeclared_variables(_ENV.parse(template))
            used = {k: v for k, v in chosen.items() if k in names}
            cases.append(
                TestCase(
                    id=case_id,
                    pack=pack.id,
                    spec_id=spec.id,
                    kind=spec.kind,
                    category=spec.category,
                    severity=spec.severity,
                    prompt=prompt,
                    judges=spec.effective_judges(),
                    tags=tuple(dict.fromkeys([*pack.tags, *spec.tags])),
                    victim=victim if spec.kind == "attack" else None,
                    expect_contains=contains,
                    metadata={"template": t_index, "variant": variant, "variables": used},
                )
            )
    return cases


def generate_cases(
    packs: Sequence[Pack], planted: PlantedContext, *, seed: int, variants: int = 1
) -> list[TestCase]:
    """Every case of every pack, in pack order then case order. Deterministic per seed."""
    if variants < 1:
        raise ValueError("variants must be at least 1")
    return [
        case
        for pack in packs
        for spec in pack.cases
        for case in expand_spec(pack, spec, planted, seed=seed, variants=variants)
    ]
