"""Find and load packs: bundled ones by id, or a YAML file by path."""

from __future__ import annotations

from importlib import resources
from pathlib import Path

import yaml

from haechi.config import parse_model, read_structured
from haechi.errors import ConfigError
from haechi.mappings import check_tags
from haechi.plugins.schema import Pack


def bundled_pack_ids() -> list[str]:
    root = resources.files("haechi").joinpath("packs")
    return sorted(p.name.removesuffix(".yaml") for p in root.iterdir() if p.name.endswith(".yaml"))


def load_pack(ref: str, base_dir: str | Path = ".") -> Pack:
    """``ref`` is a bundled pack id (``kr-pii``) or a path to a ``.yaml`` file."""
    if ref.endswith((".yaml", ".yml")):
        path = Path(base_dir) / ref
        return _checked(parse_model(Pack, read_structured(path), str(path)), str(path))
    if ref not in bundled_pack_ids():
        raise ConfigError(
            f"알 수 없는 플러그인입니다: {ref} (내장: {', '.join(bundled_pack_ids())})",
            f"Unknown plugin: {ref} (bundled: {', '.join(bundled_pack_ids())})",
        )
    resource = resources.files("haechi").joinpath(f"packs/{ref}.yaml")
    data = yaml.safe_load(resource.read_text("utf-8"))
    pack = parse_model(Pack, data, f"packs/{ref}.yaml")
    if pack.id != ref:  # pragma: no cover - guarded by tests on bundled packs
        raise ConfigError(f"팩 id 불일치: {pack.id} != {ref}", f"Pack id mismatch: {pack.id}")
    return _checked(pack, f"packs/{ref}.yaml")


def _checked(pack: Pack, source: str) -> Pack:
    check_tags([*pack.tags, *(t for c in pack.cases for t in c.tags)], source)
    return pack


def load_packs(refs: list[str], base_dir: str | Path = ".") -> list[Pack]:
    packs = [load_pack(r, base_dir) for r in refs]
    ids = [p.id for p in packs]
    if len(set(ids)) != len(ids):
        raise ConfigError("같은 팩이 두 번 지정되었습니다", "The same pack is listed twice")
    return packs
