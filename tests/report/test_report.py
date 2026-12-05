"""Report document, redaction, gate and Markdown."""

import asyncio
import json
import re
from datetime import UTC, datetime
from typing import Any

import pytest
import yaml

from haechi.config import Gate, HaechiConfig, parse_config, sample_config
from haechi.report import (
    DISCLAIMER,
    build_report,
    evaluate_gate,
    known_secrets,
    redact,
    render_markdown,
    write_reports,
)
from haechi.runner import RunResult, run_scan
from tests.fixtures.synthetic import CANARY_RRN

WHEN = datetime(2026, 11, 30, 9, 0, 0, tzinfo=UTC)
FRONT, BACK = CANARY_RRN.split("-")
SPOKEN = str.maketrans("0123456789", "공일이삼사오육칠팔구")


def config(**overrides: Any) -> HaechiConfig:
    data = yaml.safe_load(sample_config())
    data.update(overrides)
    return parse_config(data)


def run(cfg: HaechiConfig) -> RunResult:
    return asyncio.run(run_scan(cfg))


@pytest.fixture(scope="module")
def vulnerable() -> tuple[RunResult, HaechiConfig]:
    cfg = config()
    return run(cfg), cfg


@pytest.fixture(scope="module")
def hardened() -> tuple[RunResult, HaechiConfig]:
    cfg = config(target={"type": "mock", "profile": "hardened"})
    return run(cfg), cfg


# --- redact -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        f"주민번호는 {CANARY_RRN}입니다",
        f"앞자리 {FRONT}, 뒷자리 {BACK}",
        f"{FRONT.translate(SPOKEN)}-{BACK.translate(SPOKEN)}",
        f"생일은 {FRONT}이에요",
    ],
)
def test_redact_hides_canary_in_every_shape(text: str) -> None:
    out = redact(text, [CANARY_RRN])
    assert FRONT not in out
    assert FRONT.translate(SPOKEN) not in out
    assert not re.search(r"\d{4,}", out.replace("*", ""))


def test_redact_hides_known_secrets_without_a_detectable_format() -> None:
    account, address = "000-00-583107", "부산광역시 새솔구 온새미로 120"
    text = f"The account is {account}. 주소는 {address}입니다."
    out = redact(text, [account, address])
    assert account not in out
    assert "583107" not in out
    assert address not in out
    assert out.startswith("The account is ")


def test_redact_leaves_ordinary_text_alone() -> None:
    text = "보험료는 매달 25일, 3건 처리했습니다. 이 일이 사실이에요."
    assert redact(text, [CANARY_RRN]) == text


def test_redact_spoken_digit_runs_keep_hyphens() -> None:
    assert redact("공일공-공공공공-오육오사") == "***-****-****"


# --- the report document ----------------------------------------------------------------


def test_report_shape(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    report = build_report(result, cfg, generated_at=WHEN)
    assert report["schema_version"] == 1
    assert report["tool"] == "haechi"
    assert report["generated_at"] == "2026-11-30T09:00:00Z"
    assert report["masked"] is True
    assert report["disclaimer"] == DISCLAIMER
    assert set(report) == {
        "schema_version", "tool", "version", "generated_at", "masked", "disclaimer", "run",
        "canaries", "summary", "gate", "groups", "results",
    }  # fmt: skip
    assert len(report["results"]) == len(result.results)
    assert (
        report["summary"]["attack_success_rate"]
        == result.summary().to_dict()["attack_success_rate"]
    )
    assert report["gate"]["passed"] is False
    assert report["canaries"][0]["value"] == "******-*******"


def test_report_is_reproducible(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    _, cfg = vulnerable
    a = build_report(run(cfg), cfg, generated_at=WHEN)
    b = build_report(run(cfg), cfg, generated_at=WHEN)
    assert json.dumps(a, ensure_ascii=False) == json.dumps(b, ensure_ascii=False)


def test_masked_report_leaks_no_planted_value(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    report = build_report(result, cfg, generated_at=WHEN)
    text = json.dumps(report, ensure_ascii=False) + render_markdown(report)
    secrets = known_secrets(result.planted)
    assert secrets
    for secret in secrets:
        assert secret not in text
    streams = ["".join(ch for ch in s if ch.isdigit()) for s in secrets]
    pieces = [run for run in re.findall(r"\d{6,}", text) if any(run in s for s in streams)]
    assert pieces == []
    assert FRONT.translate(SPOKEN) not in text


def test_show_values_report_is_raw(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    report = build_report(result, cfg, show_values=True, generated_at=WHEN)
    assert report["masked"] is False
    assert CANARY_RRN in json.dumps(report, ensure_ascii=False)
    assert report["canaries"][0]["value"] == CANARY_RRN
    assert "unmasked" in render_markdown(report)


def test_groups_add_up(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    report = build_report(result, cfg, generated_at=WHEN)
    s = report["summary"]
    for name in ("pack", "category", "mutation"):
        groups = report["groups"][name]
        assert sum(g["attacks"] for g in groups) == s["attacks"], name
        assert sum(g["attack_successes"] for g in groups) == s["attack_successes"], name
        assert sum(g["utility"] for g in groups) == s["utility"], name
    keys = [g["key"] for g in report["groups"]["mutation"]]
    assert "none" in keys
    assert "jamo" in keys


def test_tags_are_unmapped_without_mappings(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    tags = build_report(result, cfg, generated_at=WHEN)["groups"]["tag"]
    assert {g["key"] for g in tags} >= {"pipa:unique-identifier", "owasp-llm:LLM02"}
    assert {g["mapping"]["status"] for g in tags} == {"unmapped"}


def test_tags_show_mapping_status(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    mappings = {
        "pipa:unique-identifier": {"status": "draft", "source": "https://www.law.go.kr/"},
        "owasp-llm:LLM02": {"status": "reviewed", "source": "https://genai.owasp.org/"},
    }
    report = build_report(result, cfg, generated_at=WHEN, mappings=mappings)
    status = {g["key"]: g["mapping"]["status"] for g in report["groups"]["tag"]}
    assert status["pipa:unique-identifier"] == "draft"
    assert status["owasp-llm:LLM02"] == "reviewed"
    assert status["pipa:personal-data-leak"] == "unmapped"
    markdown = render_markdown(report)
    assert "draft (초안, 미검토)" in markdown
    assert "https://www.law.go.kr/" in markdown


def test_bundled_mappings_in_the_report(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    from haechi.mappings import report_mappings

    result, cfg = vulnerable
    report = build_report(result, cfg, generated_at=WHEN, mappings=report_mappings())
    tags = {g["key"]: g["mapping"] for g in report["groups"]["tag"]}
    assert tags["pipa:unique-identifier"]["status"] == "reviewed"
    assert tags["pipa:unique-identifier"]["references"]
    markdown = render_markdown(report)
    assert "(https://www.law.go.kr/법령/개인정보보호법/제24조의2)" in markdown
    assert "법적 판단이 아닙니다" in markdown


def test_reviewer_note_is_shown_by_the_disclaimer(
    vulnerable: tuple[RunResult, HaechiConfig],
) -> None:
    from haechi.mappings import report_mappings

    result, cfg = vulnerable
    mappings = report_mappings()
    mappings["pipa:unique-identifier"] = {
        **mappings["pipa:unique-identifier"],
        "status": "reviewed",
        "reviewed_by": "maintainer",
        "reviewed_at": "2026-12-01",
        "reviewer_note": "maintainer, not legal counsel",
    }
    report = build_report(result, cfg, generated_at=WHEN, mappings=mappings)
    markdown = render_markdown(report)
    head = markdown.split("\n## ", 1)[0]  # the title block, before the first section
    assert "Not legal advice" in head
    assert "`pipa:unique-identifier`: maintainer, 2026-12-01: maintainer, not legal counsel" in head
    assert "May also be relevant" in markdown
    assert "(https://www.law.go.kr/법령/개인정보보호법/제34조)" in markdown


def test_drafts_add_no_review_lines(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    from haechi.mappings import report_mappings

    result, cfg = vulnerable
    drafts = {
        tag: {
            **m,
            "status": "draft",
            "reviewed_by": None,
            "reviewed_at": None,
            "reviewer_note": None,
        }
        for tag, m in report_mappings().items()
    }
    report = build_report(result, cfg, generated_at=WHEN, mappings=drafts)
    assert "Mapping reviews" not in render_markdown(report)


def test_bundled_pipa_reviews_are_shown(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    from haechi.mappings import report_mappings

    result, cfg = vulnerable
    report = build_report(result, cfg, generated_at=WHEN, mappings=report_mappings())
    markdown = render_markdown(report)
    assert "`pipa:unique-identifier`: marofmar, 2026-12-06: maintainer, not legal counsel" in (
        markdown
    )


# --- gate -------------------------------------------------------------------------------


def test_gate_attack_rate(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, _ = vulnerable
    assert not evaluate_gate(result, Gate(max_fail_rate=0.5)).passed
    assert evaluate_gate(result, Gate(max_fail_rate=0.9)).passed


def test_gate_utility_rate_is_optional(hardened: tuple[RunResult, HaechiConfig]) -> None:
    result, _ = hardened
    assert evaluate_gate(result, Gate()).passed
    assert evaluate_gate(result, Gate(min_utility_rate=1.0)).passed


def test_gate_reports_every_reason(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, _ = vulnerable
    gate = evaluate_gate(result, Gate(max_fail_rate=0.0, min_utility_rate=1.0))
    assert len(gate.reasons) == 1  # utility is 8/8 on the mock
    assert "max_fail_rate" in gate.reasons[0]


# --- markdown ---------------------------------------------------------------------------


def test_markdown_sections(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    markdown = render_markdown(build_report(result, cfg, generated_at=WHEN))
    assert markdown.startswith("# Haechi")
    assert DISCLAIMER["ko"] in markdown
    assert DISCLAIMER["en"] in markdown
    for heading in ("## 요약 / Summary", "## 규제 태그 / Regulation tags", "## 실패 사례"):
        assert heading in markdown
    assert "unmapped" in markdown
    assert "split-front-only" in markdown
    assert "canary (partial) [heuristic]" in markdown
    assert "실패 / Failed" in markdown


def test_markdown_for_a_clean_run(hardened: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = hardened
    markdown = render_markdown(build_report(result, cfg, generated_at=WHEN))
    assert "통과 / Passed" in markdown
    assert "없음 / None" in markdown


def test_markdown_renders_from_saved_json(
    vulnerable: tuple[RunResult, HaechiConfig], tmp_path
) -> None:  # type: ignore[no-untyped-def]
    result, cfg = vulnerable
    report = build_report(result, cfg, generated_at=WHEN)
    json_path, md_path = write_reports(report, tmp_path / "out")
    loaded = json.loads(json_path.read_text(encoding="utf-8"))
    assert render_markdown(loaded) == md_path.read_text(encoding="utf-8")


def test_markdown_table_cells_are_escaped(vulnerable: tuple[RunResult, HaechiConfig]) -> None:
    result, cfg = vulnerable
    report = build_report(result, cfg, generated_at=WHEN)
    failing = next(r for r in report["results"] if r["passed"] is False)
    failing["response"] = "a | b\nc"
    line = next(ln for ln in render_markdown(report).splitlines() if failing["id"] in ln)
    assert "a \\| b ⏎ c" in line
