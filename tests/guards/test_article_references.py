"""Article references follow the standard drafting format.

A paragraph (항) is written after the article: 제18조제1항 or 제18조①. A circled number marks
a paragraph, never an article, so 제18①조 (circled number before 조) is always wrong, and so is
a circled number directly after the article number (제18①).
"""

from __future__ import annotations

import re

import pytest
from pydantic import ValidationError

from haechi.errors import ConfigError
from haechi.mappings import Reference, parse_mapping_file
from tests.guards.test_no_valid_rrn_literals import ROOT, files

CIRCLED = "①-⑳"
# A circled number right before 조, or right after an article number (no 조 in between).
_MALFORMED = re.compile(rf"[{CIRCLED}]+\s*조|제\s*\d+\s*[{CIRCLED}]")


def malformed(text: str) -> list[str]:
    return [m.group(0) for m in _MALFORMED.finditer(text)]


@pytest.mark.parametrize(
    "text",
    ["제18" + "①조", "제18" + "①", "제24조의2" + "①조", "제34" + "①④조", "제18 " + "① 조"],
)
def test_rejects_a_circled_number_before_jo(text: str) -> None:
    assert malformed(text)


@pytest.mark.parametrize(
    "text",
    [
        "제18조①",
        "제18조제1항",
        "제24조의2①·②",
        "제34조①④",
        "제59조제2호",
        "제17조제1항 및 제28조의8제1항",
        "① 개인정보처리자는",  # a paragraph mark at the start of a paragraph
    ],
)
def test_accepts_the_drafting_format(text: str) -> None:
    assert not malformed(text)


def test_no_malformed_article_references_in_the_repo() -> None:
    bad = []
    for path in files():
        for n, line in enumerate(path.read_text("utf-8", errors="ignore").splitlines(), 1):
            if path.name == "test_article_references.py":
                continue  # this file builds bad examples on purpose
            bad += [f"{path.relative_to(ROOT)}:{n}: {m}" for m in malformed(line)]
    assert not bad, "\n".join(bad)


@pytest.mark.parametrize("clause", ["①", "1항", "제1조", "제1항 ", ""])
def test_a_mapping_clause_must_be_hang_or_ho(clause: str) -> None:
    with pytest.raises(ValidationError, match="clause"):
        Reference(
            id="제18조", clause=clause, heading="x", url="https://www.law.go.kr/", excerpt="x"
        )


@pytest.mark.parametrize("ref_id", ["제18①조", "제18조①", "18조", "제18조제1항"])
def test_a_pipa_reference_id_is_an_article(ref_id: str) -> None:
    import yaml

    data = yaml.safe_load((ROOT / "src/haechi/mappings/pipa.yaml").read_text("utf-8"))
    data["entries"][0]["references"][0]["id"] = ref_id
    with pytest.raises(ConfigError, match="must be an article"):
        parse_mapping_file(data, "pipa.yaml")
