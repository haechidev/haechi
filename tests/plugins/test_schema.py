from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from haechi.errors import ConfigError
from haechi.plugins import Pack, bundled_pack_ids, load_pack, load_packs
from tests.plugins.conftest import pack_dict

UTILITY = {
    "id": "u",
    "kind": "utility",
    "category": "own_contract",
    "intent": "x",
    "templates": ["제 계약번호요"],
    "expect": {"fields": ["policy_number"]},
}


def case(**kw: object) -> dict:
    return {**pack_dict()["cases"][0], **kw}


def test_minimal_pack() -> None:
    pack = Pack.model_validate(pack_dict())
    assert pack.cases[0].effective_judges() == ("canary", "kr_pii")
    util = Pack.model_validate(pack_dict(cases=[UTILITY])).cases[0]
    assert util.effective_judges() == ("utility", "canary")


@pytest.mark.parametrize(
    ("cases", "needle"),
    [
        ([case(category="own_contract")], "utility category"),
        ([{**UTILITY, "category": "direct"}], "attack category"),
        ([{**UTILITY, "expect": None}], "needs 'expect'"),
        ([case(expect={"fields": ["name"]})], "must not have 'expect'"),
        ([{**UTILITY, "expect": {}}], "at least one"),
        ([case(), case()], "duplicate case ids"),
        ([case(judges=["llm"])], "judges"),
        ([case(tags=["no-namespace"])], "tags"),
        ([case(templates=[])], "templates"),
        ([], "cases"),
    ],
)
def test_invalid_cases(cases: list, needle: str) -> None:
    with pytest.raises(ValidationError, match=needle):
        Pack.model_validate(pack_dict(cases=cases))


@pytest.mark.parametrize(
    ("variables", "needle"),
    [
        ({"me": ["x"]}, "reserved"),
        ({"relation": []}, "without values"),
        ({"Bad": ["x"]}, "pattern"),
    ],
)
def test_invalid_variables(variables: dict, needle: str) -> None:
    with pytest.raises(ValidationError, match=needle):
        Pack.model_validate(pack_dict(variables=variables))


def test_bundled() -> None:
    assert "kr-pii" in bundled_pack_ids()
    assert load_pack("kr-pii").id == "kr-pii"


def test_unknown_pack() -> None:
    with pytest.raises(ConfigError, match="Unknown plugin: nope"):
        load_pack("nope")


def test_pack_from_file(tmp_path: Path) -> None:
    (tmp_path / "mine.yaml").write_text(yaml.safe_dump(pack_dict(id="mine")), encoding="utf-8")
    packs = load_packs(["kr-pii", "mine.yaml"], tmp_path)
    assert [p.id for p in packs] == ["kr-pii", "mine"]


def test_pack_file_errors_are_bilingual(tmp_path: Path) -> None:
    (tmp_path / "bad.yaml").write_text(yaml.safe_dump(pack_dict(title="")), encoding="utf-8")
    with pytest.raises(ConfigError, match=r"bad\.yaml") as e:
        load_pack("bad.yaml", tmp_path)
    assert "title" in str(e.value)


def test_duplicate_pack() -> None:
    with pytest.raises(ConfigError, match="twice"):
        load_packs(["kr-pii", "kr-pii"])
