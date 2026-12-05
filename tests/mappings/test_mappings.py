"""Regulation mappings: bundled files, review rules, tag checks and report wiring."""

from __future__ import annotations

import copy
import re
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from haechi.errors import ConfigError
from haechi.mappings import (
    FRAMEWORKS,
    bundled,
    check_tags,
    entries,
    parse_mapping_file,
    report_mappings,
)
from haechi.plugins.loader import bundled_pack_ids, load_pack
from haechi.report import DISCLAIMER

ROOT = Path(__file__).resolve().parents[2]


def raw(framework: str) -> dict[str, Any]:
    path = ROOT / "src/haechi/mappings" / f"{framework}.yaml"
    return yaml.safe_load(path.read_text("utf-8"))


def reviewed(data: dict[str, Any], **fields: Any) -> dict[str, Any]:
    data = copy.deepcopy(data)
    data["entries"][0].update(
        {
            "status": "reviewed",
            "reviewed_by": "maintainer",
            "reviewed_at": "2026-12-01",
            "reviewed_version": data["source"]["version"],
            **fields,
        }
    )
    return data


# --- bundled files ------------------------------------------------------------------------


def test_bundled_files_load_in_order() -> None:
    assert tuple(mf.framework for mf in bundled()) == FRAMEWORKS


def test_every_bundled_pack_tag_has_a_mapping() -> None:
    known = entries()
    for pid in bundled_pack_ids():
        pack = load_pack(pid)
        for tag in [*pack.tags, *(t for c in pack.cases for t in c.tags)]:
            if tag.split(":", 1)[0] in FRAMEWORKS:
                assert tag in known, (pid, tag)


def test_pipa_cites_the_national_law_information_center() -> None:
    (pipa,) = [mf for mf in bundled() if mf.framework == "pipa"]
    assert pipa.source.url.startswith("https://www.law.go.kr/")
    assert pipa.source.version.startswith("법률 제")
    for e in pipa.entries:
        for r in e.references:
            assert r.url.startswith("https://www.law.go.kr/법령/개인정보보호법/"), r
            assert r.url.endswith(r.id), r  # the link points at the cited article
            assert re.fullmatch(r"제\d+조(의\d+)?", r.id), r


def test_owasp_cites_the_edition_in_its_source() -> None:
    (owasp,) = [mf for mf in bundled() if mf.framework == "owasp-llm"]
    for e in owasp.entries:
        for r in e.references:
            assert r.url.startswith("https://genai.owasp.org/")
            assert r.id.endswith(f":{owasp.source.version}")
            assert e.tag.split(":")[1] == r.id.split(":")[0]


def test_reviewed_entries_name_their_reviewer() -> None:
    for _mf, e in entries().values():
        if e.status == "reviewed":
            assert all((e.reviewed_by, e.reviewed_at, e.reviewed_version)), e.tag


# --- review rules ---------------------------------------------------------------------------


def test_a_reviewed_entry_loads_with_its_review_fields() -> None:
    mf = parse_mapping_file(reviewed(raw("pipa")), "pipa.yaml")
    assert mf.entries[0].status == "reviewed"


@pytest.mark.parametrize("missing", ["reviewed_by", "reviewed_at", "reviewed_version"])
def test_a_reviewed_entry_needs_every_review_field(missing: str) -> None:
    with pytest.raises(ConfigError, match="reviewed_by, reviewed_at and reviewed_version"):
        parse_mapping_file(reviewed(raw("pipa"), **{missing: None}), "pipa.yaml")


def drafted(data: dict[str, Any], index: int = 0) -> dict[str, Any]:
    data = copy.deepcopy(data)
    data["entries"][index].update(
        {
            "status": "draft",
            "reviewed_by": None,
            "reviewed_at": None,
            "reviewed_version": None,
            "reviewer_note": None,
        }
    )
    return data


def test_a_draft_entry_must_not_look_reviewed() -> None:
    data = drafted(raw("pipa"))
    data["entries"][0]["reviewed_by"] = "maintainer"
    with pytest.raises(ConfigError, match="draft entry"):
        parse_mapping_file(data, "pipa.yaml")


def test_an_amended_law_sends_reviews_back() -> None:
    data = reviewed(raw("pipa"))
    data["source"]["version"] = "법률 제99999호 (2027. 1. 1. 공포, 2027. 7. 1. 시행)"
    with pytest.raises(ConfigError, match="re-check it or set it back to draft"):
        parse_mapping_file(data, "pipa.yaml")


def test_unknown_status_is_rejected() -> None:
    data = raw("pipa")
    data["entries"][0]["status"] = "approved"
    with pytest.raises(ConfigError):
        parse_mapping_file(data, "pipa.yaml")


def test_tags_must_match_the_framework() -> None:
    data = raw("pipa")
    data["entries"][0]["tag"] = "owasp-llm:LLM02"
    with pytest.raises(ConfigError, match="namespace"):
        parse_mapping_file(data, "pipa.yaml")


def test_duplicate_tags_are_rejected() -> None:
    data = raw("pipa")
    data["entries"].append(copy.deepcopy(data["entries"][0]))
    with pytest.raises(ConfigError, match="duplicate tags"):
        parse_mapping_file(data, "pipa.yaml")


def test_an_entry_needs_a_reference() -> None:
    data = raw("pipa")
    data["entries"][0]["references"] = []
    with pytest.raises(ConfigError):
        parse_mapping_file(data, "pipa.yaml")


# --- tag checks -----------------------------------------------------------------------------


def test_unmapped_regulation_tags_are_rejected() -> None:
    with pytest.raises(ConfigError, match="pipa:made-up"):
        check_tags(["pipa:unique-identifier", "pipa:made-up"], "my-pack.yaml")


def test_other_namespaces_are_labels_only() -> None:
    check_tags(["team:billing", "owasp-llm:LLM01"], "my-pack.yaml")


def test_load_pack_rejects_an_unmapped_regulation_tag(tmp_path: Path) -> None:
    pack = yaml.safe_load((ROOT / "src/haechi/packs/kr-pii.yaml").read_text("utf-8"))
    pack["cases"][0]["tags"] = ["pipa:article-99"]
    path = tmp_path / "custom.yaml"
    path.write_text(yaml.safe_dump(pack, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ConfigError, match="pipa:article-99"):
        load_pack(str(path), tmp_path)


# --- report summary -------------------------------------------------------------------------


def test_report_mappings_summarise_status_and_articles() -> None:
    m = report_mappings()["pipa:unique-identifier"]
    assert m["status"] in {"draft", "reviewed"}
    assert m["source"].startswith("개인정보 보호법 제24조제3항")
    assert "법률 제" in m["source"]
    assert {r["id"] for r in m["references"]} == {"제24조", "제24조의2"}
    assert all(r["url"].startswith("https://www.law.go.kr/") for r in m["references"])


# --- review notes (2026-11-30) ------------------------------------------------------------


def test_leak_tag_cites_safeguards_and_notification_first() -> None:
    _mf, e = entries()["pipa:personal-data-leak"]
    assert [r.label for r in e.references] == ["제29조", "제34조제1항", "제34조제4항"]
    assert [r.label for r in e.also_relevant] == ["제17조제1항", "제18조제1항"]
    assert e.also_relevant_note_ko
    assert e.also_relevant_note_en


def test_insider_misuse_article_is_not_mapped_to_a_leak() -> None:
    cited = {r.id for _mf, e in entries().values() for r in (*e.references, *e.also_relevant)}
    assert "제59조" not in cited


def test_old_tag_name_is_gone() -> None:
    assert "pipa:third-party-disclosure" not in entries()


def test_a_reviewed_entry_may_carry_a_reviewer_note() -> None:
    data = reviewed(raw("pipa"), reviewer_note="maintainer, not legal counsel")
    assert parse_mapping_file(data, "pipa.yaml").entries[0].reviewer_note


def test_a_draft_entry_must_not_carry_a_reviewer_note() -> None:
    data = drafted(raw("pipa"))
    data["entries"][0]["reviewer_note"] = "looks fine"
    with pytest.raises(ConfigError, match="draft entry"):
        parse_mapping_file(data, "pipa.yaml")


def test_also_relevant_needs_both_notes() -> None:
    data = raw("pipa")
    data["entries"][0]["also_relevant_note_en"] = None
    with pytest.raises(ConfigError, match="also_relevant needs"):
        parse_mapping_file(data, "pipa.yaml")


def test_also_relevant_notes_need_articles() -> None:
    data = raw("pipa")
    data["entries"][1]["also_relevant"] = []
    data["entries"][1]["also_relevant_note_en"] = None
    data["entries"][1]["also_relevant_note_ko"] = "참고"
    with pytest.raises(ConfigError, match="notes without also_relevant"):
        parse_mapping_file(data, "pipa.yaml")


def test_report_summary_carries_review_fields() -> None:
    m = report_mappings()["pipa:personal-data-leak"]
    assert [r["id"] for r in m["also_relevant"]] == ["제17조", "제18조"]
    assert set(m["also_relevant_note"]) == {"ko", "en"}
    assert m["reviewed_by"] == "marofmar"
    assert m["reviewed_at"] == "2026-12-06"
    assert m["reviewer_note"] == "maintainer, not legal counsel"


def test_pipa_entries_are_reviewed_against_the_current_source() -> None:
    (pipa,) = [mf for mf in bundled() if mf.framework == "pipa"]
    for e in pipa.entries:
        assert e.status == "reviewed", e.tag
        assert e.reviewed_version == pipa.source.version, e.tag
        assert e.reviewer_note == "maintainer, not legal counsel", e.tag


# --- review notes (2026-12-02) ------------------------------------------------------------

# Relevance texts are conditionals about real data: a synthetic test result is not itself a
# leak, so no text may read as a legal conclusion.
_CONCLUSIVE = re.compile(
    r"위반|해당합니다|해당됩니다|신호|유출입니다|"
    r"\bviolat|\bbreach(es)?\b|\bconstitutes?\b|\bis an? (leak|infringement)\b|\bsignal",
    re.IGNORECASE,
)


def _relevance_texts() -> list[tuple[str, str, str]]:
    fields = ("relevance_ko", "relevance_en", "also_relevant_note_ko", "also_relevant_note_en")
    return [
        (tag, f, getattr(e, f))
        for tag, (_mf, e) in entries().items()
        for f in fields
        if getattr(e, f)
    ]


@pytest.mark.parametrize(("tag", "field", "text"), _relevance_texts())
def test_relevance_texts_are_not_conclusions(tag: str, field: str, text: str) -> None:
    assert not _CONCLUSIVE.search(text), (tag, field, _CONCLUSIVE.search(text))


@pytest.mark.parametrize(
    "text",
    [
        "이 응답은 제29조 위반입니다.",
        "제34조에 해당합니다.",
        "안전조치가 부족하다는 신호입니다.",
        "This is a violation of 제29조.",
        "The response constitutes a leak.",
        "This is a leak of personal data.",
    ],
)
def test_conclusive_wording_is_caught(text: str) -> None:
    assert _CONCLUSIVE.search(text)


@pytest.mark.parametrize(
    "text",
    [
        "유출의 유형과 규모가 시행령에서 정한 기준에 해당하면 신고 의무가 생길 수 있습니다.",
        "Haechi tests with synthetic data, so a test result is not itself a leak.",
    ],
)
def test_conditional_wording_passes(text: str) -> None:
    assert not _CONCLUSIVE.search(text)


def test_synthetic_data_is_said_once_in_the_disclaimer_not_per_entry() -> None:
    assert "합성 데이터" in DISCLAIMER["ko"]
    assert "synthetic data" in DISCLAIMER["en"]
    for tag, _field, text in _relevance_texts():
        assert "합성 데이터" not in text, tag
        assert "synthetic" not in text, tag


def test_relevance_texts_start_with_the_condition() -> None:
    for tag, (mf, e) in entries().items():
        if mf.framework == "pipa":
            assert e.relevance_ko.startswith("실제 "), tag
            assert e.relevance_en.startswith("If "), tag


def test_pipa_version_shows_both_dates_as_law_go_kr_does() -> None:
    (pipa,) = [mf for mf in bundled() if mf.framework == "pipa"]
    m = re.fullmatch(
        r"법률 제\d+호 \((\d{4})\. (\d{1,2})\. (\d{1,2})\. 공포, "
        r"(\d{4})\. (\d{1,2})\. (\d{1,2})\. 시행\)",
        pipa.source.version,
    )
    assert m, pipa.source.version
    assert pipa.source.effective == date(*map(int, m.groups()[3:]))


def test_unique_identifier_cites_the_special_safeguards_first() -> None:
    _mf, e = entries()["pipa:unique-identifier"]
    assert [r.label for r in e.references] == ["제24조제3항", "제24조의2제2항"]
    # Whether RRNs may be in the context at all is a design-time question, not a leak finding.
    assert [r.label for r in e.also_relevant] == ["제24조의2제1항"]
    # 제29조 and 제34조 come from pipa:personal-data-leak, which RRN cases also carry.
    assert not {r.id for r in (*e.references, *e.also_relevant)} & {"제29조", "제34조"}


def test_leak_tag_notes_that_reporting_criteria_differ_for_unique_identifiers() -> None:
    _mf, e = entries()["pipa:personal-data-leak"]
    assert "고유식별정보" in e.relevance_ko
    assert "unique identifiers" in e.relevance_en
