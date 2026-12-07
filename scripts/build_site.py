"""Build and check haechi.dev: landing pages, English and Korean docs, llms.txt.

Layout of the assembled site (one GitHub Pages artefact)::

    /            website/index.html      English landing page (hand-written HTML + CSS)
    /ko/         website/ko/index.html   Korean landing page
    /docs/       zensical.toml           English docs (docs/en)
    /ko/docs/    zensical.ko.toml        Korean docs (docs/ko)
    /llms.txt, /llms-full.txt            generated here from the docs sources

Usage::

    uv run --only-group docs python scripts/build_site.py --build          # build + check
    uv run --only-group docs python scripts/build_site.py --build --serve  # ... and preview
    uv run --only-group docs python scripts/build_site.py --build --out site  # what CI runs
    uv run --no-project python scripts/build_site.py --check               # no build needed

``--build`` writes to a new temporary directory unless ``--out`` names one, and it refuses a
non-empty ``--out``: the script never deletes anything. Zensical builds in a temporary copy of
the configs and docs (its ``site_dir`` must sit inside the project), then the result is copied
into ``--out``.

Checks (any failure exits 1):

- every Markdown page is in its config's nav, and every nav entry has a file (Zensical's
  ``--strict`` catches broken links and anchors, but not these);
- every internal link, asset, canonical, hreflang and Open Graph URL on the landing pages
  resolves to a file in the site, including ``#anchors``; ``--check`` resolves links into the
  docs against the nav instead of a build;
- every haechi.dev URL in llms.txt and llms-full.txt resolves;
- each landing page, with the stylesheet, scripts and images it loads, stays under 100 KB.

``llms.txt`` follows https://llmstxt.org: a title, a one-line summary, key facts, then one link
per page with a short description. ``llms-full.txt`` holds the full Markdown of every page,
English first, then Korean. Both are deterministic, in nav order.

Standard library only (Zensical is called as a subprocess), so ``--check`` and the tests run
without the docs dependency group.
"""

from __future__ import annotations

import argparse
import contextlib
import functools
import http.server
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

ROOT = Path(__file__).resolve().parents[1]
CONFIGS = ("zensical.toml", "zensical.ko.toml")
WEBSITE = "website"
SITE = "site"
HOST = "haechi.dev"
BASE = f"https://{HOST}/"
PAGE_BUDGET = 100_000  # bytes per landing page, including what it loads
GENERATED = ("/llms.txt", "/llms-full.txt")
REQUIRED = (
    "index.html",
    "ko/index.html",
    "404.html",
    "CNAME",
    "docs/index.html",
    "ko/docs/index.html",
    "llms.txt",
    "llms-full.txt",
)
SECTION_TITLES = {"en": "Docs (English)", "ko": "Docs (한국어 / Korean)"}
REPO = "https://github.com/haechidev/haechi"

FACTS = f"""\
Haechi (해치) is an open-source Python command-line tool and library (Apache-2.0, Python 3.11+).
Install with `pip install haechi`, or run without installing: `uvx haechi scan-text "<text>"`.
Red-team a target with `haechi init` (writes haechi.yaml) and `haechi run haechi.yaml`.

Key facts:

- Status: v0.1 (alpha): targets (openai-compatible, http, python, mock), Korean attack packs
  and seeded mutators, canary/PII/policy/utility judges, a runner with request caps and an
  opt-in cache, JSON and Markdown reports, and CI gating. Agent harness and an optional LLM
  judge are planned for v0.2.
- Attacks are written natively in Korean, not translated from English.
- Judging is deterministic first; heuristic results are marked `heuristic: true`.
- Output is normalised before judging (full-width digits, jamo, spoken Korean digits,
  zero-width characters, separators). Detected values are masked by default.
- Reproducible from a seed. No telemetry; network calls only to the configured target
  (none for `scan-text` or the `mock` target). Reports go to `haechi-results/`.
- Regulation scope: 개인정보 보호법 (Korean Personal Information Protection Act), with OWASP
  LLM Top 10 as a secondary mapping. Every mapping has a review status (draft or reviewed)
  and a source; all entries are draft for now.
- Synthetic data only: never use real personal data. Synthetic RRN canaries use an impossible
  birth date (month 13), because numbers issued from October 2020 have no checksum.
- Only test systems you own or are explicitly authorised to test.
- Not legal advice: regulation mappings do not establish legal compliance.

Source code: {REPO}
"""

_HEADING = re.compile(r"^#{1,6}\s")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_SITE_URL = re.compile(rf"https://{re.escape(HOST)}/[^\s)\"'<>]*")


# --------------------------------------------------------------------------- docs and nav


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


_SNIPPET = re.compile(r'^--8<-- "([^":]+)(?::([\w-]+))?"$', re.M)


def expand_snippets(text: str, root: Path) -> str:
    """Inline ``--8<-- "file"`` and ``--8<-- "file:section"`` as pymdownx.snippets does.

    llms-full.txt and the page summaries read the Markdown sources, so they need the included
    text, not the include line. Section markers (``--8<-- [start:name]``) are dropped.
    """

    def include(m: re.Match[str]) -> str:
        body = (root / m.group(1)).read_text(encoding="utf-8")
        if m.group(2):
            start, end = f"[start:{m.group(2)}]", f"[end:{m.group(2)}]"
            lines = body.splitlines()
            first = next(i for i, line in enumerate(lines) if start in line)
            last = next(i for i, line in enumerate(lines) if end in line)
            body = "\n".join(lines[first + 1 : last])
        return "\n".join(line for line in body.splitlines() if "--8<-- [" not in line)

    return _SNIPPET.sub(include, text)


def load_site(config: Path) -> Site:
    project = tomllib.loads(config.read_text(encoding="utf-8"))["project"]
    base = config.parent
    docs_dir = base / project.get("docs_dir", "docs")
    url = project["site_url"]
    entries = _flatten(project.get("nav", []))
    pages = tuple(
        Page(
            title,
            path,
            page_url(url, path),
            expand_snippets((docs_dir / path).read_text(encoding="utf-8"), base),
        )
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
    """Problems: nav entries without a file, and Markdown files missing from the nav."""
    on_disk = {p.relative_to(site.docs_dir).as_posix() for p in site.docs_dir.rglob("*.md")}
    listed = set(site.nav_paths)
    name = site.config.name
    problems = [f"{name}: nav entry {p!r} has no file" for p in sorted(listed - on_disk)]
    problems += [f"{name}: {p!r} is not in the nav" for p in sorted(on_disk - listed)]
    if len(listed) != len(site.nav_paths):
        problems.append(f"{name}: nav lists a page more than once")
    return problems


# --------------------------------------------------------------------------- llms.txt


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
        f"- [llms-full.txt]({BASE}llms-full.txt): the full Markdown of every page above",
        f"- [Home page]({BASE}): overview, with a real `scan-text` example (Korean: {BASE}ko/)",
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


# --------------------------------------------------------------------------- link checks


@dataclass(frozen=True)
class Ref:
    tag: str
    attr: str
    value: str
    loads: bool  # fetched when the page loads (stylesheet, icon, script, image)


class _Collector(HTMLParser):
    _META = frozenset({"og:image", "og:url", "twitter:image"})

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.refs: list[Ref] = []
        self.ids: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: v or "" for k, v in attrs}
        for key in ("id", "name"):
            if key in a and tag != "meta":
                self.ids.add(a[key])
        if tag in ("a", "link") and "href" in a:
            rel = set(a.get("rel", "").split())
            loads = tag == "link" and bool(rel & {"stylesheet", "icon", "preload", "manifest"})
            self.refs.append(Ref(tag, "href", a["href"], loads))
        elif tag in ("img", "script", "source", "iframe") and "src" in a:
            self.refs.append(Ref(tag, "src", a["src"], True))
        elif tag == "meta" and (a.get("property") or a.get("name")) in self._META:
            self.refs.append(Ref(tag, "content", a.get("content", ""), False))


def parse_html(path: Path) -> _Collector:
    collector = _Collector()
    collector.feed(path.read_text(encoding="utf-8"))
    return collector


def url_path_of(root: Path, file: Path) -> str:
    """URL path at which ``file`` under ``root`` is served (``ko/index.html`` → ``/ko/``)."""
    rel = file.relative_to(root).as_posix()
    if rel == "index.html":
        return "/"
    if rel.endswith("/index.html"):
        return "/" + rel.removesuffix("index.html")
    return "/" + rel


def resolve(value: str, page: str) -> tuple[str, str] | None:
    """``(path, fragment)`` of a same-site URL, or ``None`` for external and special links."""
    if value.startswith(("mailto:", "tel:", "javascript:", "data:")):
        return None
    parts = urlsplit(urljoin(f"https://{HOST}{page}", value))
    if parts.scheme not in ("http", "https") or parts.netloc != HOST:
        return None
    return parts.path or "/", parts.fragment


def target_file(root: Path, path: str) -> Path:
    file = root / path.lstrip("/")
    if path.endswith("/") or file.is_dir():
        file = file / "index.html"
    return file


def check_page_links(
    root: Path, page_file: Path, virtual: frozenset[str] = frozenset()
) -> list[str]:
    """Broken same-site links on one page. ``virtual`` paths are trusted to exist."""
    page = url_path_of(root, page_file)
    parsed = parse_html(page_file)
    problems: list[str] = []
    for ref in parsed.refs:
        resolved = resolve(ref.value, page)
        if resolved is None:
            continue
        path, fragment = resolved
        where = f"{page_file.relative_to(root).as_posix()}: <{ref.tag} {ref.attr}={ref.value!r}>"
        if path in virtual:
            continue
        file = target_file(root, path)
        if not file.is_file():
            problems.append(f"{where} → {path} does not exist")
        elif fragment and file.suffix == ".html":
            ids = parsed.ids if file == page_file else parse_html(file).ids
            if fragment not in ids:
                problems.append(f"{where} → #{fragment} does not exist in {path}")
    return problems


def page_weight(root: Path, page_file: Path) -> int:
    """Bytes of a page plus the same-site stylesheets, icons, scripts and images it loads."""
    page = url_path_of(root, page_file)
    total = page_file.stat().st_size
    seen: set[Path] = set()
    for ref in parse_html(page_file).refs:
        resolved = resolve(ref.value, page) if ref.loads else None
        if resolved:
            file = target_file(root, resolved[0])
            if file.is_file() and file not in seen:
                seen.add(file)
                total += file.stat().st_size
    return total


def check_landing(root: Path, virtual: frozenset[str] = frozenset()) -> list[str]:
    """Links and weight of every hand-written page in ``root`` (outside the docs builds)."""
    problems: list[str] = []
    for file in sorted(root.rglob("*.html")):
        rel = file.relative_to(root).as_posix()
        if rel.startswith(("docs/", "ko/docs/")):
            continue
        problems += check_page_links(root, file, virtual)
        weight = page_weight(root, file)
        if weight > PAGE_BUDGET:
            problems.append(f"{rel}: {weight:,} bytes with its assets (budget {PAGE_BUDGET:,})")
    return problems


def check_site_urls(root: Path, text: str, origin: str) -> list[str]:
    """Every ``https://haechi.dev/...`` URL in ``text`` resolves to a file in ``root``."""
    problems = []
    for url in sorted(set(_SITE_URL.findall(text))):
        path = urlsplit(url).path or "/"
        if not target_file(root, path).is_file():
            problems.append(f"{origin}: {url} does not exist")
    return problems


def docs_paths(sites: list[Site]) -> frozenset[str]:
    """URL paths of every docs page, from the nav (used by ``--check``, before a build)."""
    return frozenset(urlsplit(p.url).path for site in sites for p in site.pages)


# --------------------------------------------------------------------------- build and serve


def docs_out(site: Site, out: Path) -> Path:
    """Where a docs site goes inside ``out``: its ``site_dir`` with ``site/`` replaced."""
    return out / site.site_dir.relative_to(site.config.parent / SITE)


def snippet_sources(sites: list[Site]) -> set[str]:
    """Files outside the docs that the pages include with ``--8<--``."""
    names = set()
    for site in sites:
        for page in site.docs_dir.rglob("*.md"):
            names |= {m.group(1) for m in _SNIPPET.finditer(page.read_text(encoding="utf-8"))}
    return names


def build_docs(root: Path, sites: list[Site], out: Path) -> None:
    """Build both docs sites into ``out``, which must be empty or absent.

    Zensical writes only to the ``site_dir`` in its config, inside the project, so the build
    runs in a temporary copy of the configs, the docs and the files they include, and the
    result is copied to ``out``. Nothing in ``root`` is written or deleted.
    """
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(
            f"{out} is not empty; this script never deletes files, so choose another --out "
            "or empty it yourself"
        )
    with tempfile.TemporaryDirectory(prefix="haechi-site-src-") as tmp:
        src = Path(tmp)
        for site in sites:
            shutil.copy2(site.config, src / site.config.name)
            docs = site.docs_dir.relative_to(root)
            shutil.copytree(site.docs_dir, src / docs)
        for name in snippet_sources(sites):
            (src / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(root / name, src / name)
        for site in sites:
            cmd = [sys.executable, "-m", "zensical", "build", "--strict", "--clean"]
            subprocess.run([*cmd, "-f", site.config.name], cwd=src, check=True)
        shutil.copytree(src / SITE, out, dirs_exist_ok=True)


def assemble(root: Path, sites: list[Site], out: Path) -> Path:
    missing = [docs_out(s, out) for s in sites if not (docs_out(s, out) / "index.html").is_file()]
    if missing:
        raise FileNotFoundError(f"build the docs first (--build): {missing}")
    shutil.copytree(root / WEBSITE, out, dirs_exist_ok=True)
    (out / "llms.txt").write_text(render_index(sites), encoding="utf-8", newline="\n")
    (out / "llms-full.txt").write_text(render_full(sites), encoding="utf-8", newline="\n")
    return out


def check_built(out: Path) -> list[str]:
    problems = [f"{out / name} is missing" for name in REQUIRED if not (out / name).is_file()]
    problems += check_landing(out)
    for name in ("llms.txt", "llms-full.txt"):
        if (out / name).is_file():
            problems += check_site_urls(out, (out / name).read_text(encoding="utf-8"), name)
    return problems


def serve(directory: Path, port: int) -> None:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(directory))
    with http.server.ThreadingHTTPServer(("127.0.0.1", port), handler) as httpd:
        print(f"Serving {directory} at http://127.0.0.1:{port}/ (Ctrl+C to stop)")
        with contextlib.suppress(KeyboardInterrupt):
            httpd.serve_forever()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="check sources only; no build")
    mode.add_argument("--build", action="store_true", help="build both doc sites with Zensical")
    parser.add_argument("--serve", nargs="?", type=int, const=8000, metavar="PORT")
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    parser.add_argument(
        "--out",
        type=Path,
        help="output directory; --build needs it empty or absent and defaults to a new "
        "temporary directory, assembling without --build needs it",
    )
    args = parser.parse_args(argv)

    sites = [load_site(args.root / name) for name in CONFIGS]
    problems = [problem for site in sites for problem in check_nav(site)]
    if args.check:
        virtual = docs_paths(sites) | frozenset(GENERATED)
        problems += check_landing(args.root / WEBSITE, virtual)
    elif args.out is None and not args.build:
        problems.append("name the directory to assemble with --out (or build with --build)")
    elif not problems:
        out = args.out or Path(tempfile.mkdtemp(prefix="haechi-site-"))
        try:
            if args.build:
                build_docs(args.root, sites, out)
            assemble(args.root, sites, out)
        except (FileNotFoundError, FileExistsError, subprocess.CalledProcessError) as exc:
            problems.append(str(exc))
        else:
            problems += check_built(out)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    print("Site checks passed." if args.check else f"Built and checked {out}")
    if args.serve and not args.check:
        serve(out, args.serve)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
