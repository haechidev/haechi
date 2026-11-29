"""``python -m haechi.evaluation`` prints precision/recall for the kr_pii detectors."""

from __future__ import annotations

from haechi.evaluation.kr_pii_set import SET_VERSION, build_cases
from haechi.evaluation.metrics import evaluate, to_markdown


def main() -> None:
    cases = build_cases()
    reports = [
        evaluate(cases, mode="loose", normalise_text=True),
        evaluate(cases, mode="strict", normalise_text=True),
        evaluate(cases, mode="loose", normalise_text=False),
    ]
    print(f"## kr_pii evaluation (set v{SET_VERSION}, {len(cases)} cases)\n")
    print(to_markdown(reports))


if __name__ == "__main__":
    main()
