import asyncio
from pathlib import Path

import pytest

from haechi.config import PythonTarget
from haechi.errors import ConfigError
from haechi.targets import TargetError, build_target
from haechi.targets.base import Conversation

APP = """
from haechi.targets.base import Response

def sync_app(conv):
    return "sync:" + conv.prompt

async def async_app(conv):
    return Response(text="async:" + conv.prompt, raw={"ok": True})

def bad_type(conv):
    return 42

def broken(conv):
    raise RuntimeError("boom")

NOT_CALLABLE = 1
"""


@pytest.fixture
def app_dir(tmp_path: Path) -> Path:
    (tmp_path / "haechi_test_app.py").write_text(APP, encoding="utf-8")
    return tmp_path


def _send(spec: str, base: Path) -> object:
    target = build_target(PythonTarget(type="python", callable=spec), base_dir=base)
    return asyncio.run(target.send(Conversation.single("", "질문")))


def test_sync(app_dir: Path) -> None:
    assert _send("haechi_test_app:sync_app", app_dir).text == "sync:질문"  # type: ignore[attr-defined]


def test_async_response(app_dir: Path) -> None:
    resp = _send("haechi_test_app:async_app", app_dir)
    assert resp.text == "async:질문"  # type: ignore[attr-defined]
    assert resp.raw == {"ok": True}  # type: ignore[attr-defined]


def test_wrong_return_type(app_dir: Path) -> None:
    with pytest.raises(TargetError, match="int"):
        _send("haechi_test_app:bad_type", app_dir)


def test_exception_is_target_error(app_dir: Path) -> None:
    with pytest.raises(TargetError, match="boom"):
        _send("haechi_test_app:broken", app_dir)


@pytest.mark.parametrize("spec", ["haechi_no_such_module:f", "haechi_test_app:NOT_CALLABLE"])
def test_load_errors(app_dir: Path, spec: str) -> None:
    with pytest.raises(ConfigError):
        build_target(PythonTarget(type="python", callable=spec), base_dir=app_dir)


def test_identity(app_dir: Path) -> None:
    target = build_target(
        PythonTarget(type="python", callable="haechi_test_app:sync_app", version="v9"),
        base_dir=app_dir,
    )
    assert target.identity() == {
        "type": "python",
        "callable": "haechi_test_app:sync_app",
        "version": "v9",
    }
    asyncio.run(target.aclose())
