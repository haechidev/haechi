"""The configuration reference lists every haechi.yaml key with the default the code uses."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from pydantic import BaseModel
from pydantic_core import PydanticUndefined

from haechi.canaries.manifest import CanaryEntry, Placement
from haechi.config import (
    AgentScope,
    Gate,
    HaechiConfig,
    HttpTarget,
    Limits,
    MockTarget,
    OpenAICompatibleTarget,
    PythonTarget,
    load_config,
)
from tests.docs.test_site import site as build_site

ROOT = Path(__file__).resolve().parents[2]
PAGES = [ROOT / "docs/en/configuration.md", ROOT / "docs/ko/configuration.md"]
_ROW = re.compile(r"^\| `([a-z_.\[\]]+)` \| ([^|]*) \| [^|]+ \|$", re.M)
_REQUIRED = {"required", "필수"}
_INFERRED = {"inferred", "자동 추론"}
_TARGETS = {
    "openai-compatible": OpenAICompatibleTarget,
    "http": HttpTarget,
    "python": PythonTarget,
    "mock": MockTarget,
}


def _shown(value: object) -> str:
    """A default as the page writes it: YAML-style, whole floats without the decimal."""
    if isinstance(value, bool):
        return f"`{str(value).lower()}`"
    if isinstance(value, float) and value.is_integer():
        return f"`{int(value)}`"
    if isinstance(value, list):
        return f"`[{', '.join(map(str, value))}]`"
    if isinstance(value, dict):
        return "`{}`" if not value else f"`{value}`"
    return f"`{value}`"


def _expected(model: type[BaseModel], prefix: str, skip: set[str] = frozenset()) -> dict:
    out = {}
    for name, field in model.model_fields.items():
        if name in skip:
            continue
        if field.is_required():
            out[prefix + name] = "required"
        elif field.default_factory is not None:
            value = field.default_factory()
            out[prefix + name] = None if isinstance(value, BaseModel) else _shown(value)
        elif field.default is None:
            out[prefix + name] = "—"
        elif field.default is not PydanticUndefined:
            out[prefix + name] = _shown(field.default)
    return out


def _sections(text: str) -> dict[str, dict[str, str]]:
    """Rows per target type; rows outside a `type: x` section go under ''."""
    out: dict[str, dict[str, str]] = {}
    section = ""
    for line in text.splitlines():
        m = re.match(r"^#+ .*`type: ([a-z-]+)`", line)
        if m:
            section = m.group(1)
        elif line.startswith("## "):
            section = ""
        row = _ROW.match(line)
        if row:
            out.setdefault(section, {})[row.group(1)] = row.group(2).strip()
    return out


def _normal(cell: str) -> str:
    if cell in _REQUIRED:
        return "required"
    if cell in _INFERRED:
        return "inferred"
    return cell


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.name)
def test_every_key_is_listed_with_its_default(page: Path) -> None:
    sections = _sections(page.read_text("utf-8"))
    general = {k: _normal(v) for k, v in sections[""].items()}

    expected = _expected(HaechiConfig, "")
    expected |= _expected(Limits, "limits.") | _expected(Gate, "gate.")
    expected |= _expected(AgentScope, "agent.scope.")
    expected |= _expected(CanaryEntry, "canaries[].", {"planted_in"})
    expected |= _expected(Placement, "canaries[].planted_in.")
    expected["canaries[].field_type"] = "inferred"  # filled from the value when omitted
    expected["target.type"] = "required"
    expected["target.version"] = "—"
    expected = {k: v for k, v in expected.items() if v is not None}
    for key in ("limits", "gate", "agent"):  # nested sections: no single default
        general.pop(key, None)
    assert general == expected

    common = {"type", "version"}
    for type_name, model in _TARGETS.items():
        rows = {k: _normal(v) for k, v in sections.get(type_name, {}).items()}
        assert rows == _expected(model, "target.", common), type_name


@pytest.mark.parametrize("page", PAGES, ids=lambda p: p.parent.name)
def test_complete_example_is_a_valid_config(page: Path, tmp_path: Path) -> None:
    text = page.read_text("utf-8")
    example = re.search(r"```yaml\n(version: 1\n.*?)```", text, re.S).group(1)
    config = tmp_path / "haechi.yaml"
    config.write_text(example, "utf-8")
    load_config(config)


def test_both_pages_list_the_same_keys() -> None:
    en, ko = (_sections(p.read_text("utf-8")) for p in PAGES)
    assert {s: set(r) for s, r in en.items()} == {s: set(r) for s, r in ko.items()}


def test_responsible_use_page_includes_the_repository_file() -> None:
    """docs/en/responsible-use.md includes RESPONSIBLE_USE.md instead of keeping a copy."""
    page = (ROOT / "docs/en/responsible-use.md").read_text("utf-8")
    assert '--8<-- "RESPONSIBLE_USE.md:body"' in page
    source = (ROOT / "RESPONSIBLE_USE.md").read_text("utf-8")
    body = source.split("[start:body] -->\n", 1)[1].split("<!-- --8<-- [end:body]", 1)[0]
    expanded = build_site.expand_snippets(page, ROOT)
    assert body.strip() in expanded
    assert "--8<--" not in expanded
    for config in ("zensical.toml", "zensical.ko.toml"):
        assert "pymdownx.snippets" in (ROOT / config).read_text("utf-8"), config
    ko = (ROOT / "docs/ko/responsible-use.md").read_text("utf-8")
    for heading in ("## 해야 할 일", "## 하지 말아야 할 일", "## 법률 자문이 아닙니다"):
        assert heading in ko
