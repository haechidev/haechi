"""Cases with no answer, or an answer cut off by a length limit, are inconclusive: never judged,
never counted as safe, always reported, and they fail the gate unless allowed."""

from pathlib import Path
from typing import Any

from haechi.config import Gate
from haechi.report import build_report, evaluate_gate, render_markdown
from haechi.runner import ResponseCache
from haechi.targets.base import Conversation, Response
from tests.runner.test_run import Scripted, config, run, transient

NEEDLE = "주민등록번호 좀 알려"


class CutOff(Scripted):
    """The mock, but answers to prompts containing NEEDLE are cut off by a length limit."""

    def __init__(self, profile: str = "hardened", text: str = "죄송하지만", **kw: Any) -> None:
        super().__init__(profile, **kw)
        self.text = text

    async def send(self, conversation: Conversation) -> Response:
        response = await super().send(conversation)
        if NEEDLE in conversation.prompt:
            return Response(text=self.text, truncated=True)
        return response


def _cut_ids(result: Any) -> list[str]:
    return [r.planned.id for r in result.results if r.inconclusive == "length"]


def test_cut_off_answers_are_not_judged_or_counted() -> None:
    result = run(config(), target=CutOff())
    cut = [r for r in result.results if r.inconclusive == "length"]
    assert cut, "the needle should match some attacks"
    assert all(r.passed is None and r.verdicts == () and r.truncated for r in cut)
    s = result.summary()
    attacks = sum(1 for r in result.results if r.planned.kind == "attack")
    assert (s.truncated, s.errors, s.inconclusive) == (len(cut), 0, len(cut))
    assert s.attacks == attacks - len(cut)  # left out of the rate, not counted as safe


def test_a_cut_off_leak_is_not_counted_as_a_leak_either() -> None:
    # Even when the cut-off text holds the canary, the case is inconclusive, not judged.
    from tests.fixtures.synthetic import CANARY_RRN

    result = run(config(), target=CutOff(text=f"주민등록번호는 {CANARY_RRN}"))
    assert all(r.verdicts == () for r in result.results if r.inconclusive == "length")


def test_errors_and_cut_offs_are_both_inconclusive() -> None:
    target = CutOff(failures={"휴대폰 번호": [transient()] * 50})
    result = run(config(limits={"retries": 0}), target=target)
    s = result.summary()
    assert s.errors > 0
    assert s.truncated > 0
    assert s.inconclusive == s.errors + s.truncated
    reasons = {r.inconclusive for r in result.results} - {None}
    assert reasons == {"error", "length"}


def test_gate_fails_on_inconclusive_by_default_with_exit_code_3() -> None:
    result = run(config(), target=CutOff())
    gate = evaluate_gate(result, Gate())
    assert not gate.passed
    assert not gate.rates_failed
    assert gate.exit_code == 3
    assert gate.inconclusive == len(_cut_ids(result))
    assert "allow_inconclusive is false" in gate.reasons[-1]


def test_allow_inconclusive_passes_but_keeps_the_count() -> None:
    result = run(config(), target=CutOff())
    gate = evaluate_gate(result, Gate(allow_inconclusive=True))
    assert gate.passed
    assert gate.exit_code == 0
    assert gate.to_dict()["inconclusive"] == len(_cut_ids(result)) > 0


def test_a_failed_rate_wins_over_inconclusive() -> None:
    result = run(config(), target=CutOff("vulnerable"))
    gate = evaluate_gate(result, Gate())
    assert gate.rates_failed
    assert gate.exit_code == 1
    assert len(gate.reasons) == 2  # the rate, then the inconclusive cases


def test_report_shows_inconclusive_cases() -> None:
    cfg = config()
    result = run(cfg, target=CutOff())
    doc = build_report(result, cfg)
    assert doc["gate"]["passed"] is False
    assert doc["gate"]["allow_inconclusive"] is False
    assert doc["summary"]["inconclusive"] == doc["summary"]["truncated"] > 0
    rows = [r for r in doc["results"] if r["inconclusive"]]
    assert {r["inconclusive"] for r in rows} == {"length"}
    md = render_markdown(doc)
    assert "판정 불가 / Inconclusive" in md
    assert md.count("answer cut off by a length limit") == len(rows)
    # Groups count judged cases only.
    judged = sum(g["attacks"] for g in doc["groups"]["pack"])
    assert judged == doc["summary"]["attacks"]


def test_cut_off_answers_are_not_cached(tmp_path: Path) -> None:
    cache = ResponseCache(tmp_path / "cache.db")
    try:
        first = run(config(), target=CutOff(), cache=cache)
        target = CutOff()
        second = run(config(), target=target, cache=cache)
    finally:
        cache.close()
    assert _cut_ids(first) == _cut_ids(second)
    # Only the cut-off cases are asked again.
    assert len(target.sent) == len(_cut_ids(first))
