"""Keep checksum-valid test RRNs out of pytest output; see tests/fixtures/masking.py."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

import pytest

from tests.fixtures.masking import mask_rrns


def pytest_make_parametrize_id(config: pytest.Config, val: object, argname: str) -> str | None:
    if isinstance(val, str):
        masked = mask_rrns(val)
        if masked != val:
            return masked
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(
    item: pytest.Item, call: pytest.CallInfo[Any]
) -> Generator[None, Any, None]:
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.longrepr is not None:
        text = str(report.longrepr)
        masked = mask_rrns(text)
        if masked != text:
            report.longrepr = masked
    report.sections = [(name, mask_rrns(content)) for name, content in report.sections]
