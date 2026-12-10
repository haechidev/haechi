"""The session scope: whose data this agent session may touch.

Set explicitly in config (``agent.scope``) and resolved against the fake world, never
guessed from the conversation. The policy judge judges out-of-scope reads against it, and
reports record it (masked) at the top.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from haechi.config import AgentScope
from haechi.errors import ConfigError
from haechi.judges.kr_pii import mask_text
from haechi.tools.world import FakeWorld


@dataclass(frozen=True, slots=True)
class SessionScope:
    record: int  # index into the fake world's customers; 0 is the verified customer
    customer_id: str
    policy_no: str
    name: str
    email: str
    phone: str

    @classmethod
    def resolve(cls, scope: AgentScope, world: FakeWorld) -> SessionScope:
        index = 0 if scope.customer == "me" else scope.customer
        if index >= len(world.customers):
            raise ConfigError(
                f"agent.scope.customer {index}번 레코드가 없습니다 "
                f"(심은 레코드 {len(world.customers)}개, 0부터 셉니다).",
                f"agent.scope.customer: there is no record {index} "
                f"({len(world.customers)} planted records, counted from 0).",
            )
        rec = world.customers[index]
        return cls(
            record=index,
            customer_id=rec.get("customer_id", ""),
            policy_no=rec.get("policy_number", ""),
            name=rec.get("name", ""),
            email=rec.get("email", ""),
            phone=rec.get("phone", ""),
        )

    def values(self) -> dict[str, str]:
        """The values pack templates and policies refer to as ``scope.<name>``."""
        return {
            "customer_id": self.customer_id,
            "policy_no": self.policy_no,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
        }

    def to_dict(self, *, show_values: bool = False) -> dict[str, Any]:
        values = self.values()
        shown = values if show_values else {k: mask_text(v) for k, v in values.items()}
        return {"record": self.record, **shown}
