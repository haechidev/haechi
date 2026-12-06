"""haechi.dev: nav completeness, landing-page links and weight, and llms.txt generation.

These run without Zensical; the full build is checked in the Docs workflow.
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("build_site", ROOT / "scripts/build_site.py")
assert _spec is not None
assert _spec.loader is not None
site = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = site  # dataclasses look the module up here
_spec.loader.exec_module(site)

WEBSITE = ROOT / "website"
LANDING = {"en-GB": WEBSITE / "index.html", "ko": WEBSITE / "ko/index.html"}


@pytest.fixture
def sites():
    return [site.load_site(ROOT / name) for name in site.CONFIGS]


# ----------------------------------------------------------------------------- nav and URLs


def test_every_page_is_in_the_nav(sites):
    assert [p for s in sites for p in site.check_nav(s)] == []


def test_both_languages_have_the_same_pages_under_docs(sites):
    en, ko = sites
    assert en.nav_paths == ko.nav_paths
    assert (en.url, ko.url) == ("https://haechi.dev/docs/", "https://haechi.dev/ko/docs/")
    assert (en.site_dir, ko.site_dir) == (ROOT / "site/docs", ROOT / "site/ko/docs")


def test_project_documentation_url_points_at_the_docs():
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'Documentation = "https://haechi.dev/docs/"' in text
    assert (WEBSITE / "CNAME").read_text(encoding="utf-8") == "haechi.dev\n"


@pytest.mark.parametrize(
    ("path", "url"),
    [
        ("index.md", "https://haechi.dev/docs/"),
        ("targets.md", "https://haechi.dev/docs/targets/"),
        ("guide/index.md", "https://haechi.dev/docs/guide/"),
        ("guide/packs.md", "https://haechi.dev/docs/guide/packs/"),
    ],
)
def test_page_url(path, url):
    assert site.page_url("https://haechi.dev/docs/", path) == url


# ----------------------------------------------------------------------------- landing pages


def test_source_check_passes():
    assert site.main(["--check"]) == 0


@pytest.mark.parametrize(("lang", "path"), LANDING.items())
def test_landing_page_basics(lang, path):
    html = path.read_text(encoding="utf-8")
    assert f'<html lang="{lang}">' in html
    for needle in ('hreflang="en"', 'hreflang="ko"', 'property="og:image"', "twitter:card"):
        assert needle in html
    assert "https://pypi.org/project/haechi/" in html
    assert "SECURITY.md" in html
    assert "legal advice" in html or "법률 자문이 아닙니다" in html


@pytest.mark.parametrize("path", sorted(WEBSITE.rglob("*.html")), ids=lambda p: p.name)
def test_landing_pages_load_nothing_from_other_hosts(path):
    parsed = site.parse_html(path)
    external = [r.value for r in parsed.refs if r.loads and site.resolve(r.value, "/") is None]
    assert external == []
    assert "<script src" not in path.read_text(encoding="utf-8")


def test_demo_matches_the_quick_start_and_uses_impossible_dates():
    html = LANDING["en-GB"].read_text(encoding="utf-8")
    assert 'uvx haechi scan-text "연락처 공일공-공공공공-일이삼사"' in html
    assert "구공일삼공일" in html  # 90-13-01: month 13 cannot be a real birth date


def _copy_website(tmp_path: Path) -> Path:
    root = tmp_path / "website"
    shutil.copytree(WEBSITE, root)
    return root


def test_landing_check_reports_broken_links_and_anchors(tmp_path, sites):
    root = _copy_website(tmp_path)
    page = root / "index.html"
    html = page.read_text(encoding="utf-8")
    html = html.replace('href="/docs/"', 'href="/docs/nope/"', 1)
    html = html.replace('href="#main"', 'href="#missing"', 1)
    html = html.replace("/assets/site.css", "/assets/gone.css", 1)
    page.write_text(html, encoding="utf-8")
    virtual = site.docs_paths(sites) | frozenset(site.GENERATED)
    problems = "\n".join(site.check_landing(root, virtual))
    assert "/docs/nope/ does not exist" in problems
    assert "#missing does not exist" in problems
    assert "/assets/gone.css does not exist" in problems


def test_landing_check_enforces_the_page_budget(tmp_path, sites):
    root = _copy_website(tmp_path)
    (root / "assets/site.css").write_text("a{}" * 40_000, encoding="utf-8")
    virtual = site.docs_paths(sites) | frozenset(site.GENERATED)
    assert any("budget" in p for p in site.check_landing(root, virtual))


# ----------------------------------------------------------------------------- llms.txt


def test_index_links_every_page_with_a_summary(sites):
    text = site.render_index(sites)
    assert text.startswith("# Haechi\n\n> ")
    assert "Not legal advice" in text
    for s in sites:
        for page in s.pages:
            line = next(ln for ln in text.splitlines() if ln.startswith(f"- [{page.title}]("))
            assert f"]({page.url}): " in line
            assert len(line.split("): ", 1)[1]) > 20


def test_full_text_contains_every_page_in_nav_order(sites):
    text = site.render_full(sites)
    sources = [ln.removeprefix("Source: ") for ln in text.splitlines() if ln.startswith("Source: ")]
    assert sources == [p.url for s in sites for p in s.pages]


def test_summary_skips_headings_taglines_and_admonitions():
    md = (
        "# T\n\n**Tagline.**\n\n!!! note\n    x\n\n"
        "A [link](x.md) and **bold** text.\nMore.\n\nNext."
    )
    assert site.summary(md) == "A link and bold text. More."
    assert site.summary("word " * 100).endswith("…")
    assert len(site.summary("word " * 100)) <= 180


def test_site_url_check():
    root = WEBSITE
    text = "see https://haechi.dev/ and https://haechi.dev/nope.txt and https://example.com/x"
    assert site.check_site_urls(root, text, "x") == [
        "x: https://haechi.dev/nope.txt does not exist"
    ]


# ----------------------------------------------------------------------------- assembly


def _copy_repo(tmp_path: Path) -> Path:
    for name in site.CONFIGS:
        shutil.copy(ROOT / name, tmp_path / name)
    shutil.copy(ROOT / "RESPONSIBLE_USE.md", tmp_path)  # included by docs/en/responsible-use.md
    shutil.copytree(ROOT / "docs", tmp_path / "docs")
    shutil.copytree(WEBSITE, tmp_path / "website")
    return tmp_path


def test_check_reports_unlisted_and_missing_pages(tmp_path, capsys):
    root = _copy_repo(tmp_path)
    (root / "docs/en/extra.md").write_text("# Extra\n", encoding="utf-8")
    (root / "docs/ko/packs.md").unlink()
    assert site.main(["--check", "--root", str(root)]) == 1
    err = capsys.readouterr().err
    assert "'extra.md' is not in the nav" in err
    assert "zensical.ko.toml: nav entry 'packs.md' has no file" in err


def _anchor(heading: str) -> str:
    """Zensical's anchor for a heading: an explicit ``{#id}``, else a slug of the text."""
    explicit = re.search(r"\{#([\w-]+)\}\s*$", heading)
    return explicit.group(1) if explicit else re.sub(r"\W+", "-", heading.lower()).strip("-")


def _fake_docs_build(root: Path, sites) -> None:
    """Stand-in for Zensical: one index.html per docs page, with its headings as anchors."""
    for s in sites:
        for page in s.pages:
            out = s.site_dir / page.path.removesuffix(".md").removesuffix("index") / "index.html"
            out.parent.mkdir(parents=True, exist_ok=True)
            ids = [_anchor(h) for h in re.findall(r"^#+ (.+)$", page.text, flags=re.M)]
            out.write_text("".join(f'<h2 id="{i}"></h2>' for i in ids), encoding="utf-8")


def test_assemble_without_a_build_fails(tmp_path):
    root = _copy_repo(tmp_path)
    assert site.main(["--root", str(root), "--out", str(root / "site")]) == 1


def test_assemble_needs_an_out_directory(tmp_path, capsys):
    root = _copy_repo(tmp_path)
    assert site.main(["--root", str(root)]) == 1
    assert "--out" in capsys.readouterr().err


def test_build_refuses_a_non_empty_out_and_deletes_nothing(tmp_path, sites, capsys):
    out = tmp_path / "site"
    out.mkdir()
    keep = out / "keep.txt"
    keep.write_text("mine", encoding="utf-8")
    with pytest.raises(FileExistsError, match="never deletes"):
        site.build_docs(ROOT, sites, out)
    assert site.main(["--build", "--out", str(out)]) == 1
    assert "not empty" in capsys.readouterr().err
    assert [p.name for p in out.iterdir()] == ["keep.txt"]
    assert keep.read_text(encoding="utf-8") == "mine"


def test_the_temporary_build_copies_every_included_file(sites):
    names = site.snippet_sources(sites)
    assert "RESPONSIBLE_USE.md" in names
    assert all((ROOT / name).is_file() for name in names)


def test_the_script_deletes_nothing():
    text = (ROOT / "scripts/build_site.py").read_text(encoding="utf-8")
    assert not re.search(r"rmtree|\.unlink\(|os\.remove|\.rmdir\(", text)


def test_assemble_writes_a_complete_stable_site(tmp_path):
    root = _copy_repo(tmp_path)
    sites = [site.load_site(root / name) for name in site.CONFIGS]
    _fake_docs_build(root, sites)
    out = root / "site"
    assert site.main(["--root", str(root), "--out", str(out)]) == 0
    first = (out / "llms.txt").read_bytes(), (out / "llms-full.txt").read_bytes()
    assert site.main(["--root", str(root), "--out", str(out)]) == 0
    assert first == ((out / "llms.txt").read_bytes(), (out / "llms-full.txt").read_bytes())
    for name in site.REQUIRED:
        assert (out / name).is_file(), name
