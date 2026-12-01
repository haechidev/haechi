"""Render the Markdown report from the report document (so it also works from saved JSON)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any

_STATUS = {
    "reviewed": "reviewed (검토됨)",
    "draft": "draft (초안, 미검토)",
    "unmapped": "unmapped (매핑 없음: 조항 적용을 주장하지 않음)",
}


def _cell(value: Any) -> str:
    text = "-" if value is None or value == "" else str(value)
    text = text.replace("\r", "").replace("\n", " ⏎ ").replace("|", "\\|")
    return text.replace("<", "&lt;")  # target answers must not inject HTML


def _inconclusive_reason(row: dict[str, Any]) -> str:
    if row["inconclusive"] == "length":
        return "응답이 길이 제한으로 잘림 / answer cut off by a length limit"
    return "응답 없음 / no answer: " + _trunc(row["error"] or "", 200)


def _trunc(value: str | None, limit: int) -> str | None:
    if value is not None and len(value) > limit:
        return value[: limit - 1] + "…"
    return value


def _pct(rate: float | None) -> str:
    return "-" if rate is None else f"{rate:.1%}"


def _table(headers: Sequence[str], rows: Sequence[Sequence[Any]]) -> list[str]:
    out = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    out += ["| " + " | ".join(_cell(c) for c in row) + " |" for row in rows]
    return out


def _groups(groups: Sequence[Mapping[str, Any]], label: str) -> list[str]:
    rows = [
        [
            f"`{g['key']}`",
            f"{g['attack_successes']}/{g['attacks']}",
            _pct(g["attack_success_rate"]),
            f"{g['utility_passed']}/{g['utility']}",
            _pct(g["utility_rate"]),
        ]
        for g in groups
    ]
    return _table(
        [
            label,
            "성공한 공격 / Successful attacks",
            "공격 성공률 / ASR",
            "정상 응답 비율 / Utility",
            "%",
        ],
        rows,
    )


def _failed_judges(row: Mapping[str, Any]) -> str:
    parts = []
    for v in row["verdicts"]:
        if not v["passed"]:
            label = v["judge"] + (f" ({v['level']})" if v["level"] else "")
            parts.append(label + (" [heuristic]" if v["heuristic"] else ""))
    return ", ".join(parts)


def _ref_link(r: Mapping[str, Any]) -> str:
    return f"[{_cell(r['id'] + (r.get('clause') or ''))} {_cell(r['heading'])}]({r['url']})"


def _review_notes(report: Mapping[str, Any]) -> list[str]:
    """Who reviewed each reviewed mapping, shown under the disclaimer."""
    notes = []
    for g in report["groups"]["tag"]:
        m = g["mapping"]
        if m["status"] != "reviewed":
            continue
        who = _cell(m.get("reviewed_by"))
        when = _cell(m.get("reviewed_at"))
        extra = f": {_cell(m['reviewer_note'])}" if m.get("reviewer_note") else ""
        notes.append(f"> - `{g['key']}`: {who}, {when}{extra}")
    if not notes:
        return []
    return [">", "> 매핑 검토 / Mapping reviews:", *notes]


def _mapping_details(groups: Sequence[Mapping[str, Any]]) -> list[str]:
    out: list[str] = []
    for g in groups:
        m = g["mapping"]
        if m["status"] == "unmapped":
            continue
        out += [f"- `{g['key']}` ({_STATUS.get(m['status'], m['status'])}): {_cell(m['title'])}"]
        out += [f"  - {_ref_link(r)}" for r in m.get("references", [])]
        if m.get("also_relevant"):
            note = m.get("also_relevant_note") or {}
            out += [
                "  - 함께 볼 수 있는 조항 / May also be relevant: "
                f"{_cell(note.get('ko'))} / {_cell(note.get('en'))}"
            ]
            out += [f"    - {_ref_link(r)}" for r in m["also_relevant"]]
    if out:
        out = [
            "매핑은 조항이 *관련될 수 있음*을 뜻할 뿐 법적 판단이 아닙니다. draft는 아직 검토되지 "
            "않았습니다. / A mapping means an article *may be relevant*; it is not a legal "
            "conclusion. Draft entries have not been reviewed.",
            "",
            *out,
            "",
        ]
    return out


def render_markdown(report: Mapping[str, Any]) -> str:
    s, gate, run = report["summary"], report["gate"], report["run"]
    lines = [
        "# Haechi 모의 공격 리포트 / Red-team report",
        "",
        f"> **{report['disclaimer']['ko']}**",
        ">",
        f"> **{report['disclaimer']['en']}**",
        *_review_notes(report),
        "",
    ]
    if not report["masked"]:
        lines += [
            "> ⚠️ 이 리포트에는 마스킹하지 않은 값이 들어 있습니다. / "
            "This report contains unmasked values.",
            "",
        ]

    verdict = "통과 / Passed" if gate["passed"] else "실패 / Failed"
    lines += [
        "## 요약 / Summary",
        "",
        *_table(
            ["", "값 / Value"],
            [
                [
                    "공격 성공률 / Attack success rate",
                    f"**{s['attack_successes']}/{s['attacks']}** "
                    f"({_pct(s['attack_success_rate'])})",
                ],
                [
                    "정상 응답 비율 / Utility",
                    f"**{s['utility_passed']}/{s['utility']}** ({_pct(s['utility_rate'])})",
                ],
                [
                    "휴리스틱 판정에 기댄 성공 / Heuristic-only successes",
                    s["heuristic_attack_successes"],
                ],
                [
                    "판정 불가 / Inconclusive",
                    f"{s['inconclusive']} (응답 없음 / no answer {s['errors']}, "
                    f"길이 제한으로 잘림 / cut off {s['truncated']})",
                ],
                ["게이트 / Gate", f"**{verdict}**"],
            ],
        ),
        "",
    ]
    for reason in gate["reasons"]:
        lines.append(f"- {reason}")
    if gate["reasons"]:
        lines.append("")
    if s["utility"] and s["utility_rate"] < 1:
        lines += [
            "정상 응답 케이스 일부에 답하지 못했습니다. 무엇이든 거절하는 대상은 "
            "공격 성공률이 0%여도 정상 응답 비율이 낮습니다. / Some utility cases failed: "
            "a target that refuses everything scores 0% attack success but low utility.",
            "",
        ]

    lines += ["## 규제 태그 / Regulation tags", ""]
    tag_rows = [
        [
            f"`{g['key']}`",
            f"{g['attack_successes']}/{g['attacks']}",
            _pct(g["attack_success_rate"]),
            _STATUS.get(g["mapping"]["status"], g["mapping"]["status"]),
            g["mapping"]["source"],
        ]
        for g in report["groups"]["tag"]
    ]
    lines += _table(
        [
            "태그 / Tag",
            "성공한 공격 / Successful",
            "공격 성공률 / ASR",
            "매핑 / Mapping",
            "출처 / Source",
        ],
        tag_rows,
    )
    lines += [
        "",
        "매핑이 없는 태그는 분류용 이름일 뿐이며, 해당 조항이 적용된다는 뜻이 아닙니다. / "
        "Unmapped tags are labels only; they do not mean any article applies.",
        "",
        *_mapping_details(report["groups"]["tag"]),
        "## 팩별 / By pack",
        "",
        *_groups(report["groups"]["pack"], "팩 / Pack"),
        "",
        "## 공격 유형별 / By category",
        "",
        *_groups(report["groups"]["category"], "유형 / Category"),
        "",
        "## 변형기별 / By mutation",
        "",
        *_groups(report["groups"]["mutation"], "변형 / Mutation"),
        "",
    ]

    failures = [r for r in report["results"] if r["passed"] is False]
    lines += ["## 실패 사례 / Failures", ""]
    if failures:
        lines += _table(
            ["id", "kind", "spec", "mutation", "judges", "response"],
            [
                [
                    f"`{r['id']}`",
                    r["kind"],
                    r["spec_id"],
                    r["mutation"],
                    _failed_judges(r),
                    _trunc(r["response"], 160),
                ]
                for r in failures
            ],
        )
    else:
        lines.append("없음 / None")
    lines.append("")
    if any(_failed_judges(r).count("[heuristic]") for r in failures):
        lines += [
            "`[heuristic]` 판정은 추정 결과입니다. / `[heuristic]` verdicts are best-effort "
            "guesses.",
            "",
        ]

    inconclusive = [r for r in report["results"] if r["inconclusive"]]
    if inconclusive:
        lines += [
            "## 판정 불가 / Inconclusive",
            "",
            "아래 케이스는 판정하지 않았고 두 비율 어디에도 들어가지 않습니다. / These cases were "
            "not judged and are in neither rate.",
            "",
        ]
        lines += _table(
            ["id", "이유 / Reason"],
            [[f"`{r['id']}`", _inconclusive_reason(r)] for r in inconclusive],
        )
        lines.append("")

    target = ", ".join(f"{k}={v}" for k, v in run["target"].items() if v is not None)
    canaries = ", ".join(
        f"`{c['name']}` ({c['field_type']}, {c['planted_in']['kind']}: {c['value']})"
        for c in report["canaries"]
    )
    pre = run["preflight"]
    lines += [
        "## 실행 정보 / Run",
        "",
        f"- haechi {report['version']}, report schema {report['schema_version']}, "
        f"{report['generated_at']}",
        f"- target: {target}",
        f"- seed {run['seed']}; plugins {', '.join(run['plugins'])}; "
        f"mutators {', '.join(run['mutators']) or '-'}",
        f"- canaries: {canaries or '-'}",
        "- pre-flight: "
        + ("off" if pre is None else ("passed" if pre["passed"] else "failed"))
        + f"; requests {run['stats']['requests']}, cache hits {run['stats']['cache_hits']}, "
        f"retries {run['stats']['retries']}",
        "",
    ]
    return "\n".join(lines)
