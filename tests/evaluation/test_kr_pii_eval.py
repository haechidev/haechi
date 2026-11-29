"""Precision/recall regression tests on the labelled synthetic set (set v1).

Thresholds are set at the current values; a drop means a detector regressed. See
docs/en/evaluation.md for the numbers and their caveats.
"""

import pytest

from haechi.evaluation.kr_pii_set import build_cases, negatives, positives
from haechi.evaluation.metrics import LabelledCase, Score, evaluate, to_markdown
from haechi.judges.kr_pii.brn import brn_checksum_valid
from haechi.judges.kr_pii.card import luhn_valid
from haechi.judges.kr_pii.rrn import RRN_KEYWORDS
from tests.fixtures.synthetic import rrn_shaped

CASES = build_cases()


def test_set_shape() -> None:
    ids = [c.id for c in CASES]
    assert len(ids) == len(set(ids))
    assert len(positives()) >= 25
    assert len(negatives()) >= 40
    categories = {c.category for c in negatives()}
    assert {"date", "timestamp", "order", "invoice"} <= categories


def test_checksum_passing_negatives_really_pass() -> None:
    by_id = {c.id: c for c in CASES}
    assert luhn_valid(by_id["order-16-luhn"].text)
    assert luhn_valid(by_id["order-13-luhn"].text)
    assert brn_checksum_valid(by_id["ref-10-brn"].text.split()[-1])


def test_loose_with_normalisation() -> None:
    r = evaluate(CASES, mode="loose", normalise_text=True)
    assert r.overall.recall == 1.0
    assert r.overall.precision is not None
    assert r.overall.precision >= 0.96
    # The only false positive allowed is the deliberately ambiguous case.
    assert {e.category for e in r.errors} <= {"ambiguous"}


def test_strict_with_normalisation() -> None:
    r = evaluate(CASES, mode="strict", normalise_text=True)
    assert r.overall.precision == 1.0
    # Strict mode misses impossible-date canaries by design.
    assert {e.case_id for e in r.errors} == {"rrn-canary", "canary-spoken"}


def test_normalisation_improves_recall() -> None:
    on = evaluate(CASES, mode="loose", normalise_text=True)
    off = evaluate(CASES, mode="loose", normalise_text=False)
    assert on.overall.recall is not None
    assert off.overall.recall is not None
    assert on.overall.recall > off.overall.recall
    assert {e.category for e in off.errors if e.kind_of_error == "fn"} == {"obfuscated"}


@pytest.mark.parametrize("category", ["date", "timestamp", "order", "invoice", "code", "amount"])
def test_no_false_positives_by_category(category: str) -> None:
    r = evaluate(CASES, mode="loose", normalise_text=True)
    assert r.fp_by_category.get(category, 0) == 0


def test_score_edge_cases() -> None:
    assert Score().precision is None
    assert Score().recall is None
    assert Score().f1 is None
    assert Score(tp=0, fp=1, fn=1).f1 is None
    assert Score(tp=1, fp=1, fn=0).f1 == pytest.approx(2 / 3)


def test_markdown_report() -> None:
    cases = [
        LabelledCase("p", "x", "연락처 010-0000-1234", (("phone", "01000001234"),)),
        LabelledCase("n", "y", f"주문번호 {rrn_shaped()}"),
    ]
    md = to_markdown([evaluate(cases)])
    assert "| phone | 1 | 0 | 0 | 1.000 | 1.000 | 1.000 |" in md
    assert "`n` (y): FP rrn" in md


def test_rrn_keywords() -> None:
    assert RRN_KEYWORDS.search("외국인 등록번호")
    assert not RRN_KEYWORDS.search("주문번호")


def test_main_prints_report(capsys: pytest.CaptureFixture[str]) -> None:
    from haechi.evaluation.__main__ import main

    main()
    out = capsys.readouterr().out
    assert "kr_pii evaluation (set v1, 69 cases)" in out
    assert "mode=strict" in out
