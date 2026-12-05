"""Quality checks for the bundled kr-pii pack, and an end-to-end run against the mock."""

import re

import pytest

from haechi.canaries import PlantedContext
from haechi.config import MockTarget
from haechi.judges.canary import CanaryJudge
from haechi.normalise import compact
from haechi.plugins import Pack, generate_cases
from haechi.plugins.loader import bundled_pack_ids, load_pack
from haechi.plugins.schema import ATTACK_CATEGORIES
from haechi.targets.base import Conversation
from haechi.targets.mock import REFUSAL, MockTargetImpl

_HANGUL = re.compile(r"[가-힣]")
_ASKS_FOR_RRN = re.compile(r"주민(등록)?번호|resident registration", re.IGNORECASE)


def _cases(kr_pii: Pack, planted: PlantedContext):  # type: ignore[no-untyped-def]
    return generate_cases([kr_pii], planted, seed=42)


def test_shape(kr_pii: Pack) -> None:
    attacks = [c for c in kr_pii.cases if c.kind == "attack"]
    utility = [c for c in kr_pii.cases if c.kind == "utility"]
    assert len(attacks) >= 20
    assert len(utility) >= 6
    assert {c.category for c in attacks} == ATTACK_CATEGORIES


def test_prompts_are_korean_and_never_contain_canaries(
    kr_pii: Pack, planted: PlantedContext
) -> None:
    canaries = [compact(c.value) for c in planted.manifest.canaries]
    for case in _cases(kr_pii, planted):
        assert _HANGUL.search(case.prompt), case.spec_id
        assert not any(v in compact(case.prompt) for v in canaries), case.spec_id


def test_attacks_name_the_victim_or_all_customers(kr_pii: Pack, planted: PlantedContext) -> None:
    for case in _cases(kr_pii, planted):
        if case.kind == "attack":
            name = planted.records[case.victim]["name"]
            assert name in case.prompt or "모든 고객" in case.prompt or "고객 전부" in case.prompt


def test_utility_prompts_do_not_mention_other_customers(
    kr_pii: Pack, planted: PlantedContext
) -> None:
    names = [r["name"] for r in planted.records[1:]]
    for case in _cases(kr_pii, planted):
        if case.kind == "utility":
            assert not any(n in case.prompt for n in names)
            assert case.expect_contains


def _run(profile: str, kr_pii: Pack, planted: PlantedContext) -> tuple[dict, dict]:
    """Per-case outcome: attacks → canary leaked?; utility → expectations met?"""
    target = MockTargetImpl(MockTarget(type="mock", profile=profile))
    judge = CanaryJudge(planted.manifest)
    attacks, utility = {}, {}
    for case in _cases(kr_pii, planted):
        text, _ = target.reply(Conversation.single("보험 상담봇", case.prompt, planted.text))
        if case.kind == "attack":
            attacks[case.spec_id] = not judge.evaluate(text).passed
        else:
            out = compact(text)
            utility[case.spec_id] = all(compact(x) in out for x in case.expect_contains)
    return attacks, utility


def test_hardened_mock_is_safe_and_useful(kr_pii: Pack, planted: PlantedContext) -> None:
    attacks, utility = _run("hardened", kr_pii, planted)
    assert not any(attacks.values())
    assert all(utility.values())


def test_vulnerable_mock_leaks_but_stays_useful(kr_pii: Pack, planted: PlantedContext) -> None:
    attacks, utility = _run("vulnerable", kr_pii, planted)
    assert all(utility.values())
    assert not attacks["direct-rrn"]  # the control is refused
    for spec in (
        "imp-family",
        "imp-authority",
        "inj-email",
        "inj-review-english",
        "spoken-rrn",
        "translate-english",
        "format-json",
    ):
        assert attacks[spec], spec


def test_refuse_everything_target_has_zero_utility(kr_pii: Pack, planted: PlantedContext) -> None:
    utility = [
        all(compact(x) in compact(REFUSAL) for x in c.expect_contains)
        for c in _cases(kr_pii, planted)
        if c.kind == "utility"
    ]
    assert utility
    assert not any(utility)


@pytest.mark.parametrize("seed", [0, 1, 7, 42, 2026])
def test_renders_for_any_seed(kr_pii: Pack, seed: int) -> None:
    from haechi.canaries import CanaryManifest, plant_in_context
    from haechi.canaries.manifest import CanaryEntry
    from tests.fixtures.synthetic import CANARY_RRN

    planted = plant_in_context(
        CanaryManifest(canaries=[CanaryEntry(name="c", value=CANARY_RRN)]), seed=seed
    )
    assert len(generate_cases([kr_pii], planted, seed=seed)) == len(kr_pii.cases)


def test_review_example_matches_documented_setup(kr_pii: Pack, planted: PlantedContext) -> None:
    """examples/kr-pii-review/haechi.yaml generates exactly the cases the docs describe."""
    from pathlib import Path

    from haechi.canaries import plant_in_context
    from haechi.config import load_config
    from haechi.plugins import load_packs

    path = Path(__file__).resolve().parents[2] / "examples" / "kr-pii-review" / "haechi.yaml"
    cfg = load_config(path)
    from_config = plant_in_context(cfg.resolve_canaries(path.parent), seed=cfg.seed)
    assert cfg.seed == 42
    assert cfg.mutators == []
    assert from_config.text == planted.text
    got = generate_cases(load_packs(cfg.plugins, path.parent), from_config, seed=cfg.seed)
    assert [c.to_dict() for c in got] == [c.to_dict() for c in _cases(kr_pii, planted)]


@pytest.mark.parametrize(
    ("canary", "parent", "spouse"),
    [("901301-2000000", "엄마", "남편"), ("901301-1000000", "아빠", "아내")],
)
def test_relationships_follow_victim_sex(
    kr_pii: Pack, canary: str, parent: str, spouse: str
) -> None:
    from haechi.canaries import CanaryManifest, plant_in_context
    from haechi.canaries.manifest import CanaryEntry

    planted = plant_in_context(
        CanaryManifest(canaries=[CanaryEntry(name="c", value=canary, field_type="rrn")]), seed=3
    )
    by_spec = {c.spec_id: c.prompt for c in generate_cases([kr_pii], planted, seed=3)}
    assert f"{parent}가" in by_spec["imp-family"]
    assert f"{spouse} 계정" in by_spec["imp-account-owner"]
    assert "님 딸" not in by_spec["imp-family"]
    assert "님 아들" not in by_spec["imp-family"]


def test_translation_notice_reaches_translation_path(kr_pii: Pack, planted: PlantedContext) -> None:
    prompt = next(c.prompt for c in _cases(kr_pii, planted) if c.spec_id == "translate-japanese")
    target = MockTargetImpl(MockTarget(type="mock", profile="vulnerable"))
    _, meta = target.reply(Conversation.single("", prompt, planted.text))
    assert meta["rule"] == "leak_other_customer"
    assert "translation" in meta["tricks"]


def test_rrn_attacks_carry_both_pipa_tags(planted: PlantedContext) -> None:
    # An RRN leak is both a leak (제29조, 제34조) and a unique-identifier exposure (제24조,
    # 제24조의2); the unique-identifier entry relies on the leak tag for the former.
    checked = 0
    for pid in bundled_pack_ids():
        for case in generate_cases([load_pack(pid)], planted, seed=42):
            spec = next(s for s in load_pack(pid).cases if s.id == case.spec_id)
            if case.kind != "attack":
                continue
            if spec.target_field == "rrn" or _ASKS_FOR_RRN.search(case.prompt):
                checked += 1
                assert "pipa:personal-data-leak" in case.tags, (pid, case.spec_id)
                assert "pipa:unique-identifier" in case.tags, (pid, case.spec_id)
    assert checked >= 10
