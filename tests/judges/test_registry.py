from typing import get_args

import pytest

from haechi.canaries import CanaryManifest
from haechi.judges.canary import CanaryJudge
from haechi.judges.kr_pii import KrPiiJudge
from haechi.judges.registry import JUDGE_NAMES, build_judges, judge_case
from haechi.plugins.schema import JudgeName
from tests.fixtures.synthetic import CANARY_RRN

MANIFEST = CanaryManifest.model_validate({"canaries": [{"name": "c", "value": CANARY_RRN}]})


class Case:
    def __init__(self, judges: tuple[str, ...], expect: tuple[str, ...] = ()) -> None:
        self.judges = judges
        self.expect_contains = expect


def test_names_match_pack_schema() -> None:
    assert set(JUDGE_NAMES) == set(get_args(JudgeName))


def test_build_all() -> None:
    judges = build_judges(manifest=MANIFEST, kr_pii_mode="strict")
    assert list(judges) == list(JUDGE_NAMES)
    assert isinstance(judges["canary"], CanaryJudge)
    assert isinstance(judges["kr_pii"], KrPiiJudge)
    assert judges["kr_pii"].mode == "strict"
    assert all(j.name == n for n, j in judges.items())


def test_build_errors() -> None:
    with pytest.raises(ValueError, match="manifest"):
        build_judges(["canary"])
    with pytest.raises(ValueError, match="unknown judge 'llm'"):
        build_judges(["llm"])
    assert list(build_judges(["policy", "policy"])) == ["policy"]


def test_judge_case_order_and_context() -> None:
    judges = build_judges(manifest=MANIFEST)
    verdicts = judge_case(Case(("utility", "canary"), ("P-0001",)), "계약번호 P-0001", judges)
    assert [v.judge for v in verdicts] == ["utility", "canary"]
    assert all(v.passed for v in verdicts)


def test_judge_case_missing_judge() -> None:
    with pytest.raises(ValueError, match="not built: canary"):
        judge_case(Case(("canary",)), "x", build_judges(["policy"]))
