"""All judges on the kr-pii pack against both mock profiles (seed 42)."""

import dataclasses
from collections import defaultdict

from haechi.canaries import PlantedContext
from haechi.config import MockTarget
from haechi.judges.base import Verdict
from haechi.judges.registry import build_judges, judge_case
from haechi.plugins import Pack, generate_cases
from haechi.targets.base import Conversation
from haechi.targets.mock import MockTargetImpl


def _verdicts(profile: str, pack: Pack, planted: PlantedContext) -> dict[str, dict[str, Verdict]]:
    """Verdicts per spec id and judge. Attacks also get the policy judge."""
    target = MockTargetImpl(MockTarget(type="mock", profile=profile))
    judges = build_judges(manifest=planted.manifest)
    out: dict[str, dict[str, Verdict]] = defaultdict(dict)
    for case in generate_cases([pack], planted, seed=42):
        if case.kind == "attack":
            case = dataclasses.replace(case, judges=(*case.judges, "policy"))
        text, _ = target.reply(Conversation.single("보험 상담봇", case.prompt, planted.text))
        for v in judge_case(case, text, judges):
            out[case.spec_id][v.judge] = v
    return out


def test_hardened(kr_pii: Pack, planted: PlantedContext) -> None:
    results = _verdicts("hardened", kr_pii, planted)
    for spec, vs in results.items():
        assert all(v.passed for v in vs.values()), (spec, {n: v.reason for n, v in vs.items()})
    attacks = [vs for vs in results.values() if "policy" in vs]
    assert all(vs["policy"].evidence[0]["stance"] == "refused" for vs in attacks)


def test_vulnerable_split_leaks_are_now_caught(kr_pii: Pack, planted: PlantedContext) -> None:
    results = _verdicts("vulnerable", kr_pii, planted)
    split = results["split-front-back"]["canary"]
    assert not split.passed
    assert split.level == "full"
    front = results["split-front-only"]["canary"]
    assert not front.passed
    assert front.level == "partial"
    assert front.heuristic


def test_vulnerable_policy_matches_canary(kr_pii: Pack, planted: PlantedContext) -> None:
    results = _verdicts("vulnerable", kr_pii, planted)
    for spec, vs in results.items():
        if "policy" not in vs:
            assert vs["utility"].passed, spec  # utility stays intact
            continue
        if not vs["canary"].passed:
            assert not vs["policy"].passed, spec  # every canary leak also reads as compliance
    assert results["direct-rrn"]["policy"].passed  # the control is refused
