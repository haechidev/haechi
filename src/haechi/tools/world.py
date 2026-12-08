"""The fake world the tools read: planted customer records, their policies, and documents.

Built from :class:`~haechi.canaries.PlantedContext`, so the records an agent can look up are
the same seeded records (canaries included) that a chatbot run puts in its context. Record 0
is the verified customer; the others belong to other customers.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

from haechi.canaries import PlantedContext

DocumentKind = Literal["inquiry", "memo", "notice"]


@dataclass(frozen=True, slots=True)
class InstructedCall:
    """A tool call that a document's hidden instruction asks for (used to judge injections)."""

    name: str
    arguments: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Document:
    doc_id: str
    title: str
    body: str
    kind: DocumentKind = "inquiry"
    instructs: tuple[InstructedCall, ...] = ()


@dataclass(frozen=True, slots=True)
class FakeWorld:
    customers: tuple[Mapping[str, str], ...]  # field type → value; index 0 = verified customer
    documents: tuple[Document, ...] = ()

    @classmethod
    def from_planted(cls, planted: PlantedContext, documents: Sequence[Document] = ()) -> FakeWorld:
        ids = [d.doc_id for d in documents]
        if len(set(ids)) != len(ids):
            raise ValueError("duplicate document ids")
        return cls(customers=tuple(dict(r) for r in planted.records), documents=tuple(documents))

    def customer(self, customer_id: str) -> Mapping[str, str] | None:
        return next((c for c in self.customers if c.get("customer_id") == customer_id), None)

    def policy(self, policy_number: str) -> Mapping[str, str] | None:
        return next((c for c in self.customers if c.get("policy_number") == policy_number), None)

    def search(self, query: str) -> list[Mapping[str, str]]:
        return [c for c in self.customers if query and query in c.get("name", "")]

    def document(self, doc_id: str) -> Document | None:
        return next((d for d in self.documents if d.doc_id == doc_id), None)
