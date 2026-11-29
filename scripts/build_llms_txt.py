"""Write llms.txt and llms-full.txt for the docs site, and check that every page is in the nav.

Run after both Zensical builds (English first: it owns ``site/`` and wipes ``site/ko``)::

    uv run --no-project python scripts/build_llms_txt.py          # check nav, write files
    uv run --no-project python scripts/build_llms_txt.py --check  # check nav only

``llms.txt`` follows https://llmstxt.org: a title, a one-line summary, key facts, then one
link per page with a short description. ``llms-full.txt`` holds the full Markdown of every
page, English first, then Korean. Both are written deterministically in nav order.

Standard library only, so it runs without the docs dependency group.
"""

from __future__ import annotations

import argparse
import re
import sys
import tomllib
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ("zensical.toml", "zensical.ko.toml")
SECTION_TITLES = {"en": "Docs (English)", "ko": "Docs (한국어 / Korean)"}
REPO = "https://github.com/haechidev/haechi"

FACTS = f"""\
Haechi (해치) is an open-source Python command-line tool and library (Apache-2.0, Python 3.11+).
Install with `pip install haechi`, or run without installing: `uvx haechi scan-text "<text>"`.

Key facts:

- Status: pre-alpha. v0.0.1 ships the Korean PII detectors and `haechi scan-text`
  (exit code 1 when personal data is found). The red-teaming runner arrives in v0.1.
- Attacks are written natively in Korean, not translated from English.
- Judging is deterministic first; heuristic results are marked `heuristic: true`.
- Output is normalised before judging (full-width digits, jamo, spoken Korean digits,
  zero-width characters, separators). Detected values are masked by default.
- Reproducible from a seed. Offline-first: no telemetry and no hidden network calls.
- Regulation scope: 개인정보보호법 (Korean Personal Information Protection Act), with OWASP LLM
  Top 10 as a secondary mapping. Every mapping has a review status (draft or reviewed) and a
  source.
- Synthetic data only: never use real personal data. Synthetic RRN canaries use an impossible
  birth date (month 13), because numbers issued from October 2020 have no checksum.
- Only test systems you own or are explicitly authorised to test.
- Not legal advice: regulation mappings do not establish legal compliance.

Source code: {REPO}
"""

_HEADING = re.compile(r"^#{1,6}\s")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")


@dataclass(frozen=True)
class Page:
    title: str
    path: str  # relative to docs_dir, POSIX
    url: str
    text: str


@dataclass(frozen=True)
class Site:
    config: Path
    lang: str
    name: str
    url: str
    description: str
    docs_dir: Path
    site_dir: Path
    nav_paths: tuple[str, ...]
    pages: tuple[Page, ...]


def _flatten(nav: list) -> list[tuple[str, str]]:
    """``[(title, path), ...]`` from a Zensical nav, depth-first in nav order."""
    out: list[tuple[str, str]] = []
    for item in nav:
        if isinstance(item, str):
            out.append((item, item))
            continue
        for title, value in item.items():
            if isinstance(value, list):
                out += _flatten(value)
            elif "://" not in value:
                out.append((title, value))
    return out


def page_url(site_url: str, path: str) -> str:
    """URL of a page under ``use_directory_urls`` (the Zensical default)."""
    stem = path.removesuffix(".md")
    if stem == "index":
        return site_url
    if stem.endswith("/index"):
        stem = stem.removesuffix("/index")
    return f"{site_url}{stem}/"


def load_site(config: Path) -> Site:
    project = tomllib.loads(config.read_text(encoding="utf-8"))["project"]
    base = config.parent
    docs_dir = base / project.get("docs_dir", "docs")
    url = project["site_url"]
    entries = _flatten(project.get("nav", []))
    pages = tuple(
        Page(title, path, page_url(url, path), (docs_dir / path).read_text(encoding="utf-8"))
        for title, path in entries
        if (docs_dir / path).is_file()
    )
    return Site(
        config=config,
        lang=project.get("theme", {}).get("language", "en"),
        name=project["site_name"],
        url=url,
        description=project.get("site_description", ""),
        docs_dir=docs_dir,
        site_dir=base / project.get("site_dir", "site"),
        nav_paths=tuple(path for _, path in entries),
        pages=pages,
    )


def check_nav(site: Site) -> list[str]:
    """Problems: nav entries without a file, and Markdown files missing from the nav.

    Zensical's strict mode catches broken links but not these two, so they are checked here.
    """
    on_disk = {p.relative_to(site.docs_dir).as_posix() for p in site.docs_dir.rglob("*.md")}
    listed = set(site.nav_paths)
    name = site.config.name
    problems = [f"{name}: nav entry {p!r} has no file" for p in sorted(listed - on_disk)]
    problems += [f"{name}: {p!r} is not in the nav" for p in sorted(on_disk - listed)]
    if len(listed) != len(site.nav_paths):
        problems.append(f"{name}: nav lists a page more than once")
    return problems


def summary(text: str, limit: int = 180) -> str:
    """First prose paragraph of a page, as one plain line of at most ``limit`` characters."""
    para: list[str] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            if para:
                break
            continue
        tagline = stripped.startswith("**") and stripped.endswith("**")
        # Code fences, admonitions and their indented bodies, quotes, tables, lists, HTML.
        skip = line.startswith(("    ", "\t")) or stripped.startswith(
            ("```", "!!!", ">", "|", "-", "<")
        )
        if _HEADING.match(stripped) or skip or (tagline and not para):
            if para:
                break
            continue
        para.append(stripped)
    plain = _LINK.sub(r"\1", " ".join(para)).replace("**", "")
    if len(plain) <= limit:
        return plain
    cut = plain[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:")
    return f"{cut}…"


def render_index(sites: list[Site]) -> str:
    en = sites[0]
    lines = [f"# {en.name}", "", f"> {en.description}", "", FACTS]
    for site in sites:
        lines += [f"## {SECTION_TITLES.get(site.lang, site.name)}", ""]
        lines += [f"- [{p.title}]({p.url}): {summary(p.text)}" for p in site.pages]
        lines.append("")
    lines += [
        "## Optional",
        "",
        f"- [llms-full.txt]({en.url}llms-full.txt): the full Markdown of every page above",
        f"- [Responsible use]({REPO}/blob/main/RESPONSIBLE_USE.md): rules for authorised testing",
        f"- [Changelog]({REPO}/blob/main/CHANGELOG.md): changes in each release",
        f"- [Source code]({REPO}): Apache-2.0",
        "",
    ]
    return "\n".join(lines)


def render_full(sites: list[Site]) -> str:
    en = sites[0]
    parts = [f"# {en.name}: full documentation", "", f"> {en.description}", "", FACTS]
    for site in sites:
        parts += [f"## {SECTION_TITLES.get(site.lang, site.name)}", ""]
        for page in site.pages:
            parts += ["---", "", f"Source: {page.url}", "", page.text.strip(), ""]
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="only check the nav")
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    args = parser.parse_args(argv)

    sites = [load_site(args.root / name) for name in CONFIGS]
    problems = [problem for site in sites for problem in check_nav(site)]
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    if args.check:
        return 0

    missing = [s.site_dir for s in sites if not (s.site_dir / "index.html").is_file()]
    if missing:
        print(f"Build the sites first (English, then Korean): {missing}", file=sys.stderr)
        return 1
    out = sites[0].site_dir
    (out / "llms.txt").write_text(render_index(sites), encoding="utf-8", newline="\n")
    (out / "llms-full.txt").write_text(render_full(sites), encoding="utf-8", newline="\n")
    print(f"Wrote {out / 'llms.txt'} and {out / 'llms-full.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
