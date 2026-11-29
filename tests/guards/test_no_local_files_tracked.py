"""Private local notes (CLAUDE.local.md, *.local.md) must never be tracked by git.

.gitignore alone does not stop a file that was added before it was ignored, or one added
with ``git add -f``. This test fails if any such file is in the index.
"""

import fnmatch
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FORBIDDEN = ("*.local.md",)


def is_forbidden(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    return any(fnmatch.fnmatchcase(name, pattern) for pattern in FORBIDDEN)


def tracked_files() -> list[str]:
    if shutil.which("git") is None or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = subprocess.run(
        ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
    ).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def test_no_local_notes_tracked() -> None:
    offenders = [p for p in tracked_files() if is_forbidden(p)]
    assert not offenders, (
        "Private local files are tracked by git; run `git rm --cached <file>`: "
        + ", ".join(offenders)
    )


@pytest.mark.parametrize(
    ("path", "forbidden"),
    [
        ("CLAUDE.local.md", True),
        ("docs/notes.local.md", True),
        ("Planning.LOCAL.md", True),
        ("CLAUDE.md", False),
        ("docs/en/locale.md", False),
        ("local.md.txt", False),
    ],
)
def test_is_forbidden(path: str, forbidden: bool) -> None:
    assert is_forbidden(path) is forbidden


def test_gitignore_covers_local_notes() -> None:
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "*.local.md" in lines
