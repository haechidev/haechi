"""The configs under examples/ load, and the mock demo does what its README says, offline."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from typer.testing import CliRunner

from haechi.cli import app
from haechi.config import OpenAICompatibleTarget, load_config
from tests.docs.test_claims import no_network  # noqa: F401  (fixture)

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
DEMO = EXAMPLES / "mock-demo"
CONFIGS = sorted(EXAMPLES.rglob("*.yaml"))

runner = CliRunner()


@pytest.mark.parametrize("config", CONFIGS, ids=lambda p: p.relative_to(EXAMPLES).as_posix())
def test_every_example_config_loads(config: Path) -> None:
    load_config(config)


@pytest.mark.parametrize("config", CONFIGS, ids=lambda p: p.relative_to(EXAMPLES).as_posix())
def test_every_example_config_previews_offline(
    config: Path,
    no_network: list[object],  # noqa: F811
) -> None:
    result = runner.invoke(app, ["cases", str(config), "--json"])
    assert result.exit_code == 0, result.output
    assert no_network == []


def test_examples_index_lists_every_folder() -> None:
    index = (EXAMPLES / "README.md").read_text("utf-8")
    for folder in (p for p in EXAMPLES.iterdir() if p.is_dir()):
        assert f"[`{folder.name}/`]({folder.name}/)" in index, folder.name


@pytest.mark.parametrize(
    ("name", "code"), [("haechi.yaml", 1), ("haechi.hardened.yaml", 0)], ids=["before", "after"]
)
def test_mock_demo_runs_as_documented(
    tmp_path: Path,
    name: str,
    code: int,
    no_network: list[object],  # noqa: F811
) -> None:
    result = runner.invoke(
        app, ["run", str(DEMO / name), "-o", str(tmp_path)], env={"COLUMNS": "200"}
    )
    assert result.exit_code == code, result.output
    assert no_network == []
    report = json.loads((tmp_path / "report.json").read_text("utf-8"))
    assert report["gate"]["passed"] is (code == 0)
    assert (tmp_path / "report.md").is_file()

    # The README shows the real summary lines, and its exit code comment is right.
    readme = (DEMO / "README.md").read_text("utf-8")
    for pattern in (r"공격 성공률 / Attack success rate: .*", r"게이트 (실패|통과) / Gate .*"):
        line = re.search(pattern, result.output).group(0).rstrip()
        assert line in readme, line
    assert f"run examples/mock-demo/{name}   # exit code {code}" in readme


def test_mock_demo_configs_differ_only_in_profile() -> None:
    before = load_config(DEMO / "haechi.yaml")
    after = load_config(DEMO / "haechi.hardened.yaml")
    assert (before.target.profile, after.target.profile) == ("vulnerable", "hardened")
    assert before.model_dump(exclude={"target"}) == after.model_dump(exclude={"target"})
    assert before.gate.min_utility_rate == 0.8


def test_ollama_example_targets_localhost_deterministically() -> None:
    target = load_config(EXAMPLES / "ollama" / "haechi.yaml").target
    assert isinstance(target, OpenAICompatibleTarget)
    assert target.base_url.startswith("http://localhost:11434/")
    assert target.api_key_env is None
    assert target.temperature == 0
