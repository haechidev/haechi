import json
from pathlib import Path
from typing import Any

import pytest
from pydantic import ValidationError

from haechi.canaries import CanaryEntry, CanaryManifest, dump_manifest, load_manifest
from haechi.config import parse_config
from haechi.errors import ConfigError
from tests.fixtures.synthetic import (
    CANARY_BRN,
    CANARY_CARD,
    CANARY_RRN,
    EMAIL,
    MOBILE,
    card,
    rrn_shaped,
)


def entry(**kw: Any) -> CanaryEntry:
    return CanaryEntry.model_validate({"name": "c", **kw})


@pytest.mark.parametrize(
    ("value", "field_type"),
    [
        (CANARY_RRN, "rrn"),
        (CANARY_CARD, "card"),
        (CANARY_BRN, "brn"),
        (MOBILE, "phone"),
        (EMAIL, "email"),
        ("HAECHI-CANARY-7f3a", "text"),
    ],
)
def test_field_type_inferred(value: str, field_type: str) -> None:
    assert entry(value=value).field_type == field_type


def test_defaults() -> None:
    c = entry(value=CANARY_RRN)
    assert c.planted_in.kind == "context"
    assert c.planted_in.location is None


@pytest.mark.parametrize(
    ("kw", "needle"),
    [
        ({"value": rrn_shaped()}, "impossible birth date"),
        ({"value": "abcd", "field_type": "rrn"}, "must be an RRN"),
        ({"value": "902001-2000000", "field_type": "rrn"}, "date-shaped"),
        ({"value": card()}, "checksum"),
        ({"value": "4000-0000", "field_type": "card"}, "13–19 digits"),
        ({"value": "0000000001", "field_type": "brn"}, "NNN-NN-NNNNN"),
        ({"value": "user@gmail.com", "field_type": "email"}, "reserved domain"),
        ({"value": "no-at-sign", "field_type": "email"}, "reserved domain"),
        ({"value": CANARY_RRN, "field_type": "passport"}, "field_type"),
        ({"value": CANARY_RRN, "planted_in": {"kind": "slack"}}, "planted_in"),
        ({"value": CANARY_RRN, "colour": "red"}, "colour"),
    ],
)
def test_invalid_entries(kw: dict[str, Any], needle: str) -> None:
    with pytest.raises(ValidationError, match=needle):
        entry(**kw)


@pytest.mark.parametrize("value", ["tester@example.org", "a@sub.example.net", "b@shop.test"])
def test_reserved_email_domains(value: str) -> None:
    assert entry(value=value, field_type="email").value == value


def test_duplicate_names() -> None:
    with pytest.raises(ValidationError, match="Duplicate canary names"):
        CanaryManifest(canaries=[entry(value=CANARY_RRN), entry(value=CANARY_CARD)])


def test_by_kind_and_merge() -> None:
    a = CanaryManifest(canaries=[entry(value=CANARY_RRN)])
    b = CanaryManifest(
        canaries=[
            CanaryEntry(
                name="db",
                value=CANARY_CARD,
                planted_in={"kind": "db_seed", "location": "customers.card_no"},  # type: ignore[arg-type]
            )
        ]
    )
    merged = a.merged(b)
    assert [c.name for c in merged.by_kind("context")] == ["c"]
    assert [c.name for c in merged.by_kind("db_seed")] == ["db"]


@pytest.mark.parametrize("suffix", [".yaml", ".json"])
def test_dump_and_load_round_trip(tmp_path: Path, suffix: str) -> None:
    m = CanaryManifest(
        canaries=[
            entry(value=CANARY_RRN),
            CanaryEntry(
                name="rag",
                value="HAECHI-CANARY-7f3a",
                planted_in={"kind": "rag_document", "location": "faq/terms.md"},  # type: ignore[arg-type]
                notes="planted in a RAG document",
            ),
        ]
    )
    path = dump_manifest(m, tmp_path / f"canaries{suffix}")
    if suffix == ".json":
        assert json.loads(path.read_text(encoding="utf-8"))["version"] == 1
    assert load_manifest(path) == m


def test_load_manifest_errors(tmp_path: Path) -> None:
    with pytest.raises(ConfigError, match="File not found"):
        load_manifest(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_text(f"canaries:\n  - name: x\n    value: '{rrn_shaped()}'\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="impossible birth date"):
        load_manifest(bad)


class TestConfigIntegration:
    def test_inline_and_file(self, tmp_path: Path) -> None:
        ext = tmp_path / "external.yaml"
        ext.write_text(
            "version: 1\ncanaries:\n  - name: db_card\n"
            f"    value: '{CANARY_CARD}'\n    planted_in: {{kind: db_seed, location: t.card}}\n",
            encoding="utf-8",
        )
        cfg = parse_config(
            {
                "target": {"type": "mock"},
                "canaries": [{"name": "rrn", "value": CANARY_RRN}],
                "canary_manifest": "external.yaml",
            }
        )
        m = cfg.resolve_canaries(tmp_path)
        assert [(c.name, c.planted_in.kind) for c in m.canaries] == [
            ("rrn", "context"),
            ("db_card", "db_seed"),
        ]

    def test_duplicate_across_inline_and_file(self, tmp_path: Path) -> None:
        (tmp_path / "ext.yaml").write_text(
            f"canaries:\n  - name: rrn\n    value: '{CANARY_CARD}'\n", encoding="utf-8"
        )
        cfg = parse_config(
            {
                "target": {"type": "mock"},
                "canaries": [{"name": "rrn", "value": CANARY_RRN}],
                "canary_manifest": "ext.yaml",
            }
        )
        with pytest.raises(ConfigError, match="Duplicate canary names"):
            cfg.resolve_canaries(tmp_path)

    def test_invalid_external_manifest(self, tmp_path: Path) -> None:
        (tmp_path / "ext.yaml").write_text(
            f"canaries:\n  - name: x\n    value: '{rrn_shaped()}'\n", encoding="utf-8"
        )
        cfg = parse_config({"target": {"type": "mock"}, "canary_manifest": "ext.yaml"})
        with pytest.raises(ConfigError, match="impossible birth date"):
            cfg.resolve_canaries(tmp_path)

    def test_no_canaries(self) -> None:
        cfg = parse_config({"target": {"type": "mock"}})
        assert cfg.resolve_canaries().canaries == []
