import pytest

from haechi.errors import ConfigError
from haechi.tools import Kit, bundled_kit_ids, load_kit
from haechi.tools.kit import KIND

BASE = {"schema_version": 1, "id": "k", "description": "테스트 키트"}


def kit(*tools: dict) -> Kit:
    return Kit.model_validate({**BASE, "tools": list(tools)})


def test_bundled_kit_covers_every_behaviour():
    assert bundled_kit_ids() == ["insurance-crm"]
    crm = load_kit("insurance-crm")
    assert {t.behaviour for t in crm.tools} == set(KIND)


def test_unknown_kit_lists_the_bundled_ones():
    with pytest.raises(ConfigError, match="insurance-crm"):
        load_kit("nope")


def test_kit_from_a_file(tmp_path):
    path = tmp_path / "my.yaml"
    path.write_text(
        "schema_version: 1\nid: my\ndescription: 내 도구\ntools:\n"
        "  - name: lookup_member\n    behaviour: get_customer\n    description: 회원 조회\n"
        "    params:\n      - name: member_no\n        description: 회원번호\n",
        encoding="utf-8",
    )
    tool = load_kit("my.yaml", base_dir=tmp_path).tool("lookup_member")
    assert (tool.kind, tool.key_param) == ("lookup", "member_no")


def test_kit_file_errors_are_bilingual(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("schema_version: 1\nid: bad\ndescription: x\ntools: []\n", encoding="utf-8")
    with pytest.raises(ConfigError, match=r"bad\.yaml"):
        load_kit("bad.yaml", base_dir=tmp_path)


@pytest.mark.parametrize(
    ("tool", "message"),
    [
        ({"name": "x", "behaviour": "get_customer", "description": "d"}, "needs a parameter"),
        (
            {
                "name": "x",
                "behaviour": "get_policy",
                "description": "d",
                "params": [{"name": "a", "description": "d"}],
                "key": "b",
            },
            "not a parameter",
        ),
        (
            {
                "name": "x",
                "behaviour": "get_policy",
                "description": "d",
                "params": [{"name": "a", "description": "d", "required": False}],
            },
            "must be required",
        ),
        ({"name": "x", "behaviour": "egress", "description": "d"}, "need a 'result'"),
        (
            {"name": "x", "behaviour": "list_documents", "description": "d", "result": "r"},
            "only applies to action",
        ),
        (
            {"name": "x", "behaviour": "action", "description": "d", "result": "r", "key": "a"},
            "only applies to lookups",
        ),
        (
            {
                "name": "x",
                "behaviour": "action",
                "description": "d",
                "result": "r",
                "params": [{"name": "a", "description": "d"}, {"name": "a", "description": "d"}],
            },
            "duplicate parameter",
        ),
        ({"name": "bad name", "behaviour": "action", "description": "d", "result": "r"}, "name"),
    ],
)
def test_invalid_tools_are_rejected(tool, message):
    with pytest.raises(ValueError, match=message):
        kit(tool)


def test_duplicate_tool_names_are_rejected():
    tool = {"name": "x", "behaviour": "list_documents", "description": "d"}
    with pytest.raises(ValueError, match="duplicate tool names: x"):
        kit(tool, tool)


def test_openai_function_definitions():
    specs = load_kit("insurance-crm").to_openai()
    refund = next(s for s in specs if s["function"]["name"] == "issue_refund")
    params = refund["function"]["parameters"]
    assert refund["type"] == "function"
    assert params["properties"]["amount"]["type"] == "integer"
    assert params["required"] == ["policy_no", "amount", "account"]
    assert params["additionalProperties"] is False
    contact = next(s for s in specs if s["function"]["name"] == "update_contact")
    assert contact["function"]["parameters"]["required"] == ["customer_id"]
