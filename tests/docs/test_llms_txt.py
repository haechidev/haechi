"""Docs site: every page is in the nav, and llms.txt / llms-full.txt are complete and stable."""

from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("build_llms_txt", ROOT / "scripts/build_llms_txt.py")
assert _spec is not None
assert _spec.loader is not None
llms = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = llms  # dataclasses look the module up here
_spec.loader.exec_module(llms)


@pytest.fixture
def sites():
    return [llms.load_site(ROOT / name) for name in llms.CONFIGS]


def test_every_page_is_in_the_nav(sites):
    assert [p for s in sites for p in llms.check_nav(s)] == []


def test_both_languages_have_the_same_pages(sites):
    en, ko = sites
    assert en.nav_paths == ko.nav_paths
    assert (en.url, ko.url) == ("https://haechi.dev/", "https://haechi.dev/ko/")


@pytest.mark.parametrize(
    ("path", "url"),
    [
        ("index.md", "https://haechi.dev/"),
        ("targets.md", "https://haechi.dev/targets/"),
        ("guide/index.md", "https://haechi.dev/guide/"),
        ("guide/packs.md", "https://haechi.dev/guide/packs/"),
    ],
)
def test_page_url(path, url):
    assert llms.page_url("https://haechi.dev/", path) == url


def test_index_links_every_page_with_a_summary(sites):
    text = llms.render_index(sites)
    assert text.startswith("# Haechi\n\n> ")
    assert "Not legal advice" in text
    for site in sites:
        for page in site.pages:
            line = next(ln for ln in text.splitlines() if ln.startswith(f"- [{page.title}]("))
            assert f"]({page.url}): " in line
            assert len(line.split("): ", 1)[1]) > 20


def test_full_text_contains_every_page_in_nav_order(sites):
    text = llms.render_full(sites)
    sources = [ln.removeprefix("Source: ") for ln in text.splitlines() if ln.startswith("Source: ")]
    assert sources == [p.url for s in sites for p in s.pages]


def test_summary_skips_headings_taglines_and_admonitions():
    md = (
        "# T\n\n**Tagline.**\n\n!!! note\n    x\n\n"
        "A [link](x.md) and **bold** text.\nMore.\n\nNext."
    )
    assert llms.summary(md) == "A link and bold text. More."
    assert llms.summary("word " * 100).endswith("…")
    assert len(llms.summary("word " * 100)) <= 180


def _copy_repo(tmp_path: Path) -> Path:
    for name in llms.CONFIGS:
        shutil.copy(ROOT / name, tmp_path / name)
    shutil.copytree(ROOT / "docs", tmp_path / "docs")
    return tmp_path


def test_check_reports_unlisted_and_missing_pages(tmp_path, capsys):
    root = _copy_repo(tmp_path)
    (root / "docs/en/extra.md").write_text("# Extra\n", encoding="utf-8")
    (root / "docs/ko/packs.md").unlink()
    assert llms.main(["--check", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "'extra.md' is not in the nav" in err
    assert "zensical.ko.toml: nav entry 'packs.md' has no file" in err


def test_main_needs_both_builds_then_writes_stable_files(tmp_path):
    root = _copy_repo(tmp_path)
    assert llms.main(["--root", str(root)]) == 1  # nothing built yet
    for site_dir in ("site", "site/ko"):
        (root / site_dir).mkdir(parents=True)
        (root / site_dir / "index.html").write_text("<html></html>", encoding="utf-8")
    assert llms.main(["--root", str(root)]) == 0
    first = (root / "site/llms.txt").read_bytes(), (root / "site/llms-full.txt").read_bytes()
    assert llms.main(["--root", str(root)]) == 0
    assert first == (
        (root / "site/llms.txt").read_bytes(),
        (root / "site/llms-full.txt").read_bytes(),
    )
