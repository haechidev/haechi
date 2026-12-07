"""Guard: text I/O in haechi names its encoding.

Without ``encoding=``, ``open()``, ``Path.read_text()`` and friends use the locale encoding:
cp949 on Korean Windows, so UTF-8 packs, configs and reports could fail to load or be written
garbled. Python reports these calls as ``EncodingWarning`` (PEP 597) when started with
``PYTHONWARNDEFAULTENCODING=1``; ``pyproject.toml`` turns them into errors for ``haechi`` and
``tests`` modules. CI sets the variable, so it catches the code paths the tests run, on every
OS, even with ``PYTHONUTF8=1``.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

_FLAG_ON = bool(sys.flags.warn_default_encoding)


def test_ci_runs_with_encoding_warnings_on():
    if os.environ.get("CI") and not _FLAG_ON:
        pytest.fail("set PYTHONWARNDEFAULTENCODING=1 for the test job")


def _run_as(module: str, source: str, path: Path) -> None:
    """Run ``source`` as if it were code in ``module``; warning filters match on that name."""
    code = compile(source, f"<{module}>", "exec")
    exec(code, {"__name__": module, "Path": Path, "path": path})


@pytest.mark.skipif(not _FLAG_ON, reason="needs PYTHONWARNDEFAULTENCODING=1")
@pytest.mark.parametrize("module", ["haechi.probe", "tests.probe"])
@pytest.mark.parametrize(
    "source",
    ["open(path).close()", "path.read_text()", "path.write_text('x')"],
)
def test_missing_encoding_fails_in_our_modules(tmp_path, module, source):
    path = tmp_path / "f.txt"
    path.write_text("해치", encoding="utf-8")
    with pytest.raises(EncodingWarning):
        _run_as(module, source, path)


@pytest.mark.skipif(not _FLAG_ON, reason="needs PYTHONWARNDEFAULTENCODING=1")
def test_other_modules_only_warn(tmp_path):
    path = tmp_path / "f.txt"
    path.write_text("해치", encoding="utf-8")
    with pytest.warns(EncodingWarning):
        _run_as("haechi_lookalike", "path.read_text()", path)
    with pytest.warns(EncodingWarning):
        _run_as("thirdparty.mod", "path.read_text()", path)
