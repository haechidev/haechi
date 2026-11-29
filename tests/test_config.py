from typing import Any

import pytest

from haechi.config import HaechiConfig, load_config, parse_config, sample_config
from haechi.errors import ConfigError, HaechiError
from tests.fixtures.synthetic import CANARY_RRN, brn, card, rrn, rrn_shaped

MOCK = {"type": "mock"}


def cfg(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"target": MOCK}
    base.update(overrides)
    return base


def error_text(data: Any) -> str:
    with pytest.raises(ConfigError) as exc:
        parse_config(data)
    return str(exc.value)


def test_defaults() -> None:
    c = parse_config(cfg())
    assert c.version == 1
    assert c.plugins == ["kr-pii"]
    assert c.mutators == []
    assert c.seed == 0
    assert c.limits.max_requests == 500
    assert c.gate.max_fail_rate == 0.0


def test_sample_config_is_valid() -> None:
    import yaml

    c = parse_config(yaml.safe_load(sample_config()))
    assert c.seed == 42
    assert c.canaries[0].value == CANARY_RRN


def test_brief_example_is_valid() -> None:
    c = parse_config(
        {
            "target": {
                "type": "openai-compatible",
                "base_url": "http://localhost:11434/v1",
                "model": "exaone",
                "api_key_env": "OPENAI_API_KEY",
            },
            "purpose": "보험사 고객 상담 챗봇.",
            "canaries": [{"name": "other_customer_rrn", "value": CANARY_RRN}],
            "plugins": ["kr-pii"],
            "mutators": ["jamo", "chosung", "code_switch", "impersonation"],
            "seed": 42,
            "limits": {"max_requests": 500},
            "gate": {"max_fail_rate": 0.0},
        }
    )
    assert c.target.type == "openai-compatible"


@pytest.mark.parametrize(
    "target",
    [
        {"type": "http", "url": "https://bot.example.com/chat", "response_path": "reply"},
        {"type": "python", "callable": "my_app.bot:answer"},
        {"type": "mock", "profile": "hardened"},
    ],
)
def test_other_targets(target: dict[str, Any]) -> None:
    assert parse_config(cfg(target=target)).target.type == target["type"]


@pytest.mark.parametrize(
    ("data", "needles"),
    [
        ({}, ["target", "필수 항목이 없습니다", "Field required"]),
        (cfg(target={"type": "nope"}), ["지원하지 않는 유형", "openai-compatible"]),
        (cfg(target={"model": "x"}), ["'type' 항목이 필요합니다"]),
        (cfg(seeed=1), ["seeed", "알 수 없는 항목", "Extra inputs"]),
        (cfg(seed="abc"), ["seed", "정수여야 합니다"]),
        (cfg(mutators=["rot13"]), ["mutators[0]", "허용되지 않는 값"]),
        (cfg(gate={"max_fail_rate": 1.5}), ["gate.max_fail_rate", "이하여야 합니다"]),
        (cfg(limits={"max_requests": 0}), ["limits.max_requests", "1 이상이어야 합니다"]),
        (cfg(plugins=["Bad Name"]), ["plugins[0]", "형식이 올바르지 않습니다"]),
        (
            cfg(target={"type": "openai-compatible", "base_url": "localhost", "model": "m"}),
            ["target.base_url"],
        ),
        (
            cfg(
                target={
                    "type": "openai-compatible",
                    "base_url": "http://x",
                    "model": "m",
                    "api_key_env": "sk-live-123",
                }
            ),
            ["target.api_key_env"],
        ),
        (cfg(canaries=[{"name": "a", "value": "x"}]), ["최소 4자"]),
        (cfg(version=2), ["version"]),
        (cfg(target={"type": "mock", "profile": 3}), ["target.profile"]),
        (cfg(limits=[1]), ["limits", "매핑"]),
    ],
)
def test_bilingual_errors(data: dict[str, Any], needles: list[str]) -> None:
    text = error_text(data)
    for needle in needles:
        assert needle in text, text


def test_non_mapping_top_level() -> None:
    assert "mapping" in error_text([1, 2])


def test_duplicate_canaries() -> None:
    text = error_text(
        cfg(canaries=[{"name": "a", "value": CANARY_RRN}, {"name": "a", "value": "abcd"}])
    )
    assert "중복" in text
    assert "Duplicate canary names: a" in text


@pytest.mark.parametrize("value", [card(), brn()])
def test_checksum_valid_canary_rejected(value: str) -> None:
    text = error_text(cfg(canaries=[{"name": "c", "value": value}]))
    assert "checksum" in text
    assert "검증번호" in text


@pytest.mark.parametrize(
    "value",
    [
        rrn(),  # valid date, valid checksum
        rrn_shaped(),  # valid date, invalid checksum: could still be a post-2020 number
        rrn_shaped(sep=""),  # ungrouped
        f"고객 {rrn_shaped()} 메모",  # embedded in text
    ],
)
def test_rrn_canary_with_valid_date_rejected(value: str) -> None:
    text = error_text(cfg(canaries=[{"name": "c", "value": value}]))
    assert "impossible birth date" in text
    assert "생년월일" in text


@pytest.mark.parametrize("value", ["901301-2000000", "900100-2000000", "000230-4000000"])
def test_rrn_canary_with_impossible_date_accepted(value: str) -> None:
    assert parse_config(cfg(canaries=[{"name": "c", "value": value}])).canaries[0].value == value


def test_checksum_invalid_canary_accepted() -> None:
    c = parse_config(cfg(canaries=[{"name": "c", "value": CANARY_RRN}]))
    assert c.canaries[0].value == CANARY_RRN


def test_load_config_file(tmp_path) -> None:  # type: ignore[no-untyped-def]
    p = tmp_path / "haechi.yaml"
    p.write_text("target:\n  type: mock\nseed: 7\n", encoding="utf-8")
    assert load_config(p).seed == 7


def test_load_config_errors(tmp_path) -> None:  # type: ignore[no-untyped-def]
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "missing.yaml")
    bad = tmp_path / "bad.yaml"
    bad.write_bytes(b"\xff\xfe\x00")
    with pytest.raises(ConfigError, match="Cannot read"):
        load_config(bad)


def test_config_is_frozen() -> None:
    c = parse_config(cfg())
    with pytest.raises(Exception, match="frozen"):
        c.seed = 1  # type: ignore[misc]
    assert isinstance(c, HaechiConfig)


def test_haechi_error_str() -> None:
    assert str(HaechiError("한국어", "English")) == "한국어\nEnglish"
    assert str(HaechiError("only", "")) == "only"


def test_context_delivery_default_and_values() -> None:
    base = {"type": "openai-compatible", "base_url": "http://localhost:11434/v1", "model": "m"}
    cfg = parse_config({"target": base})
    assert cfg.target.context_delivery == "system_append"  # type: ignore[union-attr]
    assert cfg.preflight is True
    for mode in ("second_system", "tool_result"):
        t = parse_config({"target": {**base, "context_delivery": mode}}).target
        assert t.context_delivery == mode  # type: ignore[union-attr]
    with pytest.raises(ConfigError, match="context_delivery"):
        parse_config({"target": {**base, "context_delivery": "prefix"}})


@pytest.mark.parametrize(
    "target",
    [
        {"type": "mock", "version": "1.4.2"},
        {"type": "python", "callable": "app:chat", "version": "a1b2c3d"},
        {"type": "http", "url": "http://x.test", "response_path": "r", "version": "v2"},
    ],
)
def test_target_version(target: dict[str, Any]) -> None:
    assert parse_config({"target": target}).target.version == target["version"]


def test_preflight_can_be_disabled() -> None:
    assert parse_config({"target": {"type": "mock"}, "preflight": False}).preflight is False
