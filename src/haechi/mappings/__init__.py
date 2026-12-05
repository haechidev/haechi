"""Regulation mappings: which articles a Haechi tag *may* relate to, with review status.

The bundled files are ``pipa.yaml`` (개인정보 보호법, the primary scope) and
``owasp-llm.yaml`` (OWASP Top 10 for LLM Applications, a secondary mapping). Each entry
quotes its source verbatim and carries ``status: draft`` until a person reviews it.

Rules the loader enforces:

* A ``reviewed`` entry must name who reviewed it and when, and ``reviewed_version`` must equal
  the file's ``source.version``. When the law is amended and ``source.version`` changes,
  every reviewed entry stops loading until it is re-checked (or set back to ``draft``).
* A pack tag in a mapped namespace (``pipa:``, ``owasp-llm:``) must have an entry; see
  :func:`check_tags`. Tags in other namespaces are labels only and are reported as
  ``unmapped``.
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from datetime import date
from functools import cache
from importlib import resources
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

from haechi.config import parse_model
from haechi.errors import ConfigError

MAPPING_SCHEMA_VERSION = 1
FRAMEWORKS = ("pipa", "owasp-llm")

Status = Literal["draft", "reviewed"]
_TAG = r"^[a-z0-9][a-z0-9_\-]*:[A-Za-z0-9_.\-]+$"
_Text = Annotated[str, Field(min_length=1)]


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Source(_Model):
    name: _Text
    url: _Text
    version: _Text  # e.g. "법률 제21445호 (2026. 3. 10. 공포, 2026. 9. 11. 시행)" or "2026"
    effective: date | None = None
    retrieved: date


_ARTICLE = re.compile(r"제\d+조(의\d+)?")  # 제17조, 제24조의2
_CLAUSE = r"^(제\d+항)?(제\d+호)?$"  # 제1항, 제2호, 제1항제2호


class Reference(_Model):
    id: _Text  # e.g. "제17조", "LLM02:2026"
    # The paragraph (항) and/or item (호) in words, e.g. "제1항", "제2호", never "①".
    clause: Annotated[str, Field(min_length=3, pattern=_CLAUSE)] | None = None
    heading: _Text
    url: _Text
    excerpt: _Text  # verbatim from the source

    @property
    def label(self) -> str:
        return f"{self.id}{self.clause or ''}"


class Entry(_Model):
    tag: Annotated[str, Field(pattern=_TAG)]
    status: Status
    title_ko: _Text
    title_en: _Text
    relevance_ko: _Text
    relevance_en: _Text
    references: Annotated[list[Reference], Field(min_length=1)]  # primary articles
    # Articles that may matter in other circumstances, explained by the notes.
    also_relevant: list[Reference] = Field(default_factory=list)
    also_relevant_note_ko: str | None = None
    also_relevant_note_en: str | None = None
    reviewed_by: str | None = None
    reviewed_at: date | None = None
    reviewed_version: str | None = None
    reviewer_note: str | None = None  # e.g. "maintainer, not legal counsel"

    @model_validator(mode="after")
    def _review_fields(self) -> Entry:
        notes = (self.also_relevant_note_ko, self.also_relevant_note_en)
        if self.also_relevant and not all(notes):
            raise ValueError(
                f"{self.tag}: also_relevant needs also_relevant_note_ko and also_relevant_note_en"
            )
        if any(notes) and not self.also_relevant:
            raise ValueError(f"{self.tag}: also_relevant notes without also_relevant")
        review = (self.reviewed_by, self.reviewed_at, self.reviewed_version)
        if self.status == "reviewed" and not all(review):
            raise ValueError(
                f"{self.tag}: a reviewed entry needs reviewed_by, reviewed_at and reviewed_version"
            )
        if self.status == "draft" and (any(review) or self.reviewer_note):
            raise ValueError(f"{self.tag}: a draft entry must not carry review fields")
        return self


class MappingFile(_Model):
    schema_version: Literal[1]
    framework: Literal["pipa", "owasp-llm"]
    title: _Text
    source: Source
    entries: Annotated[list[Entry], Field(min_length=1)]

    @model_validator(mode="after")
    def _checks(self) -> MappingFile:
        tags = [e.tag for e in self.entries]
        dupes = sorted({t for t in tags if tags.count(t) > 1})
        if dupes:
            raise ValueError(f"duplicate tags: {', '.join(dupes)}")
        for e in self.entries:
            if self.framework == "pipa":
                for r in (*e.references, *e.also_relevant):
                    if not _ARTICLE.fullmatch(r.id):
                        raise ValueError(
                            f"{e.tag}: reference id '{r.id}' must be an article such as "
                            "제17조 or 제24조의2; put the 항/호 in 'clause'"
                        )
            if e.tag.split(":", 1)[0] != self.framework:
                raise ValueError(f"{e.tag}: tag is not in the '{self.framework}' namespace")
            if e.status == "reviewed" and e.reviewed_version != self.source.version:
                raise ValueError(
                    f"{e.tag}: reviewed against '{e.reviewed_version}', but the source is now "
                    f"'{self.source.version}'; re-check it or set it back to draft"
                )
        return self


def parse_mapping_file(data: Any, source: str) -> MappingFile:
    return parse_model(MappingFile, data, source)


@cache
def bundled() -> tuple[MappingFile, ...]:
    """The bundled mapping files, in :data:`FRAMEWORKS` order."""
    root = resources.files("haechi").joinpath("mappings")
    files = []
    for fw in FRAMEWORKS:
        name = f"mappings/{fw}.yaml"
        data = yaml.safe_load(root.joinpath(f"{fw}.yaml").read_text("utf-8"))
        mf = parse_mapping_file(data, name)
        if mf.framework != fw:  # pragma: no cover - guarded by tests on bundled files
            raise ConfigError(f"{name}: framework 불일치", f"{name}: framework mismatch")
        files.append(mf)
    return tuple(files)


def entries() -> dict[str, tuple[MappingFile, Entry]]:
    """tag → (its file, its entry) for every bundled mapping."""
    return {e.tag: (mf, e) for mf in bundled() for e in mf.entries}


def check_tags(tags: Iterable[str], where: str) -> None:
    """Reject tags in a mapped namespace that have no mapping entry (design rule 5)."""
    known = entries()
    missing = sorted({t for t in tags if t.split(":", 1)[0] in FRAMEWORKS and t not in known})
    if missing:
        listed = ", ".join(missing)
        raise ConfigError(
            f"{where}: 매핑이 없는 규제 태그입니다: {listed}. 조항 적용을 주장하려면 "
            "mappings/에 항목이 있어야 합니다.",
            f"{where}: regulation tags without a mapping entry: {listed}. A tag in the "
            f"{', '.join(FRAMEWORKS)} namespaces needs an entry in mappings/.",
        )


def _ref(r: Reference) -> dict[str, Any]:
    return {"id": r.id, "clause": r.clause, "heading": r.heading, "url": r.url}


def report_mappings() -> dict[str, dict[str, Any]]:
    """tag → the mapping summary a report carries (see ``haechi.report.build_report``)."""
    out: dict[str, dict[str, Any]] = {}
    for tag, (mf, e) in entries().items():
        refs = ", ".join(r.label for r in e.references)
        out[tag] = {
            "status": e.status,
            "title": f"{e.title_ko} / {e.title_en}",
            "source": f"{mf.title.split(' / ')[0]} {refs} ({mf.source.version})",
            "references": [_ref(r) for r in e.references],
            "also_relevant": [_ref(r) for r in e.also_relevant],
            "also_relevant_note": (
                {"ko": e.also_relevant_note_ko, "en": e.also_relevant_note_en}
                if e.also_relevant
                else None
            ),
            "reviewed_by": e.reviewed_by,
            "reviewed_at": e.reviewed_at.isoformat() if e.reviewed_at else None,
            "reviewer_note": e.reviewer_note,
        }
    return out


__all__ = [
    "FRAMEWORKS",
    "MAPPING_SCHEMA_VERSION",
    "Entry",
    "MappingFile",
    "Reference",
    "Source",
    "bundled",
    "check_tags",
    "entries",
    "parse_mapping_file",
    "report_mappings",
]
