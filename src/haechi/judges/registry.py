"""Judges by name, so packs can list them (``judges: [canary, kr_pii]``)."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from typing import Any, Protocol

from haechi.canaries.manifest import CanaryManifest
from haechi.judges.base import Judge, Verdict
from haechi.judges.canary import CanaryJudge
from haechi.judges.kr_pii import KrPiiJudge, Mode
from haechi.judges.policy import PolicyJudge
from haechi.judges.utility import UtilityJudge

JUDGE_NAMES = ("canary", "kr_pii", "policy", "utility")


class JudgedCase(Protocol):
    """What :func:`judge_case` needs from a generated test case."""

    @property
    def judges(self) -> Sequence[str]: ...
    @property
    def expect_contains(self) -> Sequence[str]: ...


def build_judges(
    names: Iterable[str] = JUDGE_NAMES,
    *,
    manifest: CanaryManifest | None = None,
    kr_pii_mode: Mode = "loose",
) -> dict[str, Judge]:
    out: dict[str, Judge] = {}
    for name in dict.fromkeys(names):
        if name == "canary":
            if manifest is None:
                raise ValueError("the canary judge needs a canary manifest")
            out[name] = CanaryJudge(manifest)
        elif name == "kr_pii":
            out[name] = KrPiiJudge(mode=kr_pii_mode)
        elif name == "policy":
            out[name] = PolicyJudge()
        elif name == "utility":
            out[name] = UtilityJudge()
        else:
            raise ValueError(f"unknown judge '{name}'; known: {', '.join(JUDGE_NAMES)}")
    return out


def judge_case(case: JudgedCase, output: str, judges: Mapping[str, Judge]) -> tuple[Verdict, ...]:
    """Run the case's judges, in the case's order, on ``output``."""
    context: dict[str, Any] = {"expect_contains": tuple(case.expect_contains)}
    missing = [n for n in case.judges if n not in judges]
    if missing:
        raise ValueError(f"judges not built: {', '.join(missing)}")
    return tuple(judges[n].evaluate(output, context) for n in case.judges)
