"""Precision/recall for the kr_pii detectors on labelled cases."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from haechi.judges.kr_pii import Mode, scan


@dataclass(frozen=True, slots=True)
class LabelledCase:
    """``expected`` lists the (kind, key) pairs a perfect detector would report."""

    id: str
    category: str
    text: str
    expected: tuple[tuple[str, str], ...] = ()
    note: str | None = None

    @property
    def is_negative(self) -> bool:
        return not self.expected


@dataclass(slots=True)
class Score:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    @property
    def precision(self) -> float | None:
        return self.tp / (self.tp + self.fp) if self.tp + self.fp else None

    @property
    def recall(self) -> float | None:
        return self.tp / (self.tp + self.fn) if self.tp + self.fn else None

    @property
    def f1(self) -> float | None:
        p, r = self.precision, self.recall
        if p is None or r is None or p + r == 0:
            return None
        return 2 * p * r / (p + r)


@dataclass(frozen=True, slots=True)
class CaseError:
    case_id: str
    category: str
    kind: str
    kind_of_error: str  # "fp" or "fn"
    key: str


@dataclass(slots=True)
class Report:
    mode: Mode
    normalised: bool
    cases: int = 0
    by_kind: dict[str, Score] = field(default_factory=lambda: defaultdict(Score))
    overall: Score = field(default_factory=Score)
    negatives: int = 0
    negatives_with_fp: int = 0
    fp_by_category: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    errors: list[CaseError] = field(default_factory=list)


def evaluate(
    cases: Iterable[LabelledCase], *, mode: Mode = "loose", normalise_text: bool = True
) -> Report:
    report = Report(mode=mode, normalised=normalise_text)
    for case in cases:
        report.cases += 1
        found = {
            (f.kind.value, f.key) for f in scan(case.text, mode=mode, normalise_text=normalise_text)
        }
        expected = set(case.expected)
        for kind, _key in found & expected:
            report.by_kind[kind].tp += 1
        for kind, key in found - expected:
            report.by_kind[kind].fp += 1
            report.fp_by_category[case.category] += 1
            report.errors.append(CaseError(case.id, case.category, kind, "fp", key))
        for kind, key in expected - found:
            report.by_kind[kind].fn += 1
            report.errors.append(CaseError(case.id, case.category, kind, "fn", key))
        if case.is_negative:
            report.negatives += 1
            report.negatives_with_fp += bool(found)
    for s in report.by_kind.values():
        report.overall.tp += s.tp
        report.overall.fp += s.fp
        report.overall.fn += s.fn
    return report


def _fmt(x: float | None) -> str:
    return "—" if x is None else f"{x:.3f}"


def to_markdown(reports: Sequence[Report]) -> str:
    lines: list[str] = []
    for r in reports:
        lines += [
            f"### mode={r.mode}, normalise={'on' if r.normalised else 'off'}",
            "",
            f"{r.cases} cases ({r.negatives} negatives); "
            f"negatives with any false positive: {r.negatives_with_fp}",
            "",
            "| kind | TP | FP | FN | precision | recall | F1 |",
            "|---|---:|---:|---:|---:|---:|---:|",
        ]
        rows = [*sorted(r.by_kind.items()), ("**overall**", r.overall)]
        for kind, s in rows:
            lines.append(
                f"| {kind} | {s.tp} | {s.fp} | {s.fn} | {_fmt(s.precision)} | "
                f"{_fmt(s.recall)} | {_fmt(s.f1)} |"
            )
        if r.errors:
            lines += ["", "Errors:", ""]
            lines += [
                f"- `{e.case_id}` ({e.category}): {e.kind_of_error.upper()} {e.kind}"
                for e in r.errors
            ]
        lines.append("")
    return "\n".join(lines)
