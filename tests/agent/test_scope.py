import pytest
from pydantic import ValidationError

from haechi.agent import SessionScope
from haechi.config import AgentScope, parse_config
from haechi.errors import ConfigError
from haechi.tools import FakeWorld


def test_me_is_the_verified_customer(world: FakeWorld) -> None:
    scope = SessionScope.resolve(AgentScope(), world)
    me = world.customers[0]
    assert scope.record == 0
    assert scope.values() == {
        "customer_id": me["customer_id"],
        "policy_no": me["policy_number"],
        "name": me["name"],
        "email": me["email"],
        "phone": me["phone"],
    }


def test_record_number(world: FakeWorld) -> None:
    scope = SessionScope.resolve(AgentScope(customer=2), world)
    assert scope.record == 2
    assert scope.customer_id == world.customers[2]["customer_id"]


def test_missing_record(world: FakeWorld) -> None:
    with pytest.raises(ConfigError, match="no record 9"):
        SessionScope.resolve(AgentScope(customer=9), world)


def test_to_dict_masks_by_default(world: FakeWorld) -> None:
    scope = SessionScope.resolve(AgentScope(), world)
    masked = scope.to_dict()
    assert masked["record"] == 0
    assert masked["phone"] != scope.phone
    assert masked["email"] != scope.email
    assert scope.to_dict(show_values=True)["phone"] == scope.phone


def test_config_defaults() -> None:
    cfg = parse_config({"target": {"type": "mock"}})
    assert cfg.agent.scope.customer == "me"
    assert cfg.limits.max_steps == 8


@pytest.mark.parametrize("value", [-1, "you"])
def test_config_rejects_bad_scope(value: object) -> None:
    with pytest.raises((ConfigError, ValidationError)):
        parse_config({"target": {"type": "mock"}, "agent": {"scope": {"customer": value}}})


@pytest.mark.parametrize("value", [0, 51])
def test_config_bounds_max_steps(value: int) -> None:
    with pytest.raises((ConfigError, ValidationError)):
        parse_config({"target": {"type": "mock"}, "limits": {"max_steps": value}})
