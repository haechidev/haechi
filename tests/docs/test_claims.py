"""Claims on the website, the docs and the README that the code must back up.

Each test reads what a page says and checks it against the code or a real run, so a page
cannot drift from the behaviour it describes: default paths, network use, masking formats,
CLI flags, the demo output and the sample run's numbers.
"""

from __future__ import annotations

import ast
import html
import json
import re
import socket
from collections.abc import Iterator
from pathlib import Path

import pytest
import typer.main
from typer.testing import CliRunner

from haechi.cli import app
from haechi.judges.kr_pii import scan
from haechi.runner.cache import DEFAULT_PATH as CACHE_PATH
from tests.fixtures.synthetic import CANARY_RRN, MOBILE, card

ROOT = Path(__file__).resolve().parents[2]
LANDING = [ROOT / "website/index.html", ROOT / "website/ko/index.html"]
DATA_PAGES = [ROOT / "docs/en/data-handling.md", ROOT / "docs/ko/data-handling.md"]
INTRO_PAGES = [ROOT / "README.md", ROOT / "docs/en/index.md", ROOT / "docs/ko/index.md"]
ALL_PAGES = [
    ROOT / "README.md",
    *sorted((ROOT / "docs").rglob("*.md")),
    *sorted((ROOT / "website").rglob("*.html")),
]

COMMAND = typer.main.get_command(app)
runner = CliRunner()


def text_of(path: Path) -> str:
    """Page text; HTML loses its tags (``<br>`` becomes a newline) and entities."""
    raw = path.read_text(encoding="utf-8")
    if path.suffix != ".html":
        return raw
    raw = re.sub(r"<br\s*/?>", "\n", raw)
    return html.unescape(re.sub(r"<[^>]+>", "", raw))


def option_default(command: str, name: str) -> object:
    params = COMMAND.commands[command].params  # type: ignore[attr-defined]
    return next(p.default for p in params if p.name == name)


def invoke(*args: str):
    return runner.invoke(app, list(args), env={"COLUMNS": "200"})


_LOOPBACK = {"127.0.0.1", "::1", "localhost"}


@pytest.fixture
def no_network(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Record and refuse every connection that leaves the machine.

    Loopback stays allowed: on Windows, asyncio's event loop connects a loopback socket pair
    to itself. Attempts are also recorded, in case code swallows the error.
    """
    attempts: list[object] = []
    connect, connect_ex = socket.socket.connect, socket.socket.connect_ex

    def outside(address: object) -> bool:
        host = address[0] if isinstance(address, tuple) else address
        return host not in _LOOPBACK

    def guarded(original):  # type: ignore[no-untyped-def]
        def call(self, address, *args, **kwargs):  # type: ignore[no-untyped-def]
            if outside(address):
                attempts.append(address)
                raise AssertionError(f"network call attempted: {address!r}")
            return original(self, address, *args, **kwargs)

        return call

    def refuse(address: object, *args: object, **kwargs: object) -> None:
        attempts.append(address)
        raise AssertionError(f"network call attempted: {address!r}")

    monkeypatch.setattr(socket.socket, "connect", guarded(connect))
    monkeypatch.setattr(socket.socket, "connect_ex", guarded(connect_ex))
    monkeypatch.setattr(socket, "create_connection", refuse)
    return attempts


def files_under(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


# --------------------------------------------------------------------------- files


def test_default_report_directory_matches_the_pages() -> None:
    default = Path(str(option_default("run", "output_dir"))).as_posix()
    assert default == "haechi-results"
    for page in DATA_PAGES:
        assert f"`{default}/report.json`" in page.read_text(encoding="utf-8"), page
    for page in [*INTRO_PAGES, *LANDING]:
        assert f"{default}/report.json, {default}/report.md" in text_of(page), page


def test_cache_path_matches_the_pages() -> None:
    assert CACHE_PATH.as_posix() == ".haechi/cache.db"
    assert option_default("run", "cache") is False  # "only when you pass --cache"
    for page in DATA_PAGES:
        assert f"`{CACHE_PATH.as_posix()}`" in page.read_text(encoding="utf-8"), page


def test_run_writes_only_the_reports_and_the_opt_in_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_network: list[object]
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / "cfg").mkdir()
    assert invoke("init", "cfg/haechi.yaml").exit_code == 0

    invoke("run", "cfg/haechi.yaml")
    assert files_under(tmp_path) == {
        "cfg/haechi.yaml",
        "haechi-results/report.json",
        "haechi-results/report.md",
    }

    invoke("run", "cfg/haechi.yaml", "--cache")
    assert "cfg/.haechi/cache.db" in files_under(tmp_path)  # next to the config
    assert len(files_under(tmp_path)) == 4


def test_scan_text_and_cases_write_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_network: list[object]
) -> None:
    monkeypatch.chdir(tmp_path)
    invoke("init")
    before = files_under(tmp_path)
    assert invoke("scan-text", f"연락처 {MOBILE}").exit_code == 1
    assert invoke("cases").exit_code == 0
    assert files_under(tmp_path) == before == {"haechi.yaml"}


# --------------------------------------------------------------------------- network

_NETWORK_MODULES = {"httpx", "socket", "urllib.request", "http.client", "requests", "aiohttp"}
_TARGET_MODULES = {"targets/__init__.py", "targets/_http.py", "targets/http.py"}
_TARGET_MODULES |= {"targets/openai_compat.py"}


def _imports(path: Path) -> Iterator[str]:
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            yield from (a.name for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            yield node.module


def test_only_the_network_targets_import_network_libraries() -> None:
    """Backs "no network calls except to the targets you configure" and "no telemetry"."""
    src = ROOT / "src/haechi"
    offenders = {
        f"{path.relative_to(src).as_posix()}: {name}"
        for path in src.rglob("*.py")
        for name in _imports(path)
        if name in _NETWORK_MODULES or name.split(".")[0] in {"requests", "aiohttp"}
        if path.relative_to(src).as_posix() not in _TARGET_MODULES
    }
    assert not offenders


def test_mock_run_and_scan_text_make_no_network_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_network: list[object]
) -> None:
    monkeypatch.chdir(tmp_path)
    invoke("init")
    run = invoke("run")
    assert run.exit_code == 1, run.output  # the sample mock target leaks: gate fails
    assert "Gate failed" in run.output
    scan_result = invoke("scan-text", f"연락처 {MOBILE}")
    assert scan_result.exit_code == 1
    assert "1 finding(s)" in scan_result.output
    assert no_network == []


# --------------------------------------------------------------------------- masking

_KINDS = {"주민등록번호": "rrn", "Phone": "phone", "전화번호": "phone"}
_KINDS |= {"Card": "card", "카드번호": "card", "Email": "email", "이메일": "email"}
_SAMPLES = {
    "rrn": f"주민번호 {CANARY_RRN}",
    "phone": f"연락처 {MOBILE}",
    "card": "카드 " + card("400000000000000").replace("-", ""),
    "email": "메일 test@example.com",
}


def _shape(value: str) -> str:
    return re.sub(r"\d", "d", value)


@pytest.mark.parametrize("page", DATA_PAGES, ids=lambda p: p.parent.name)
def test_masking_table_matches_the_detectors(page: Path) -> None:
    rows = re.findall(r"^\| ([^|`]+?) \| `([^`]+)` \| `([^`]+)` \|$", page.read_text("utf-8"), re.M)
    seen = set()
    for label, partial, full in rows:
        kind = _KINDS[label.strip()]
        (finding,) = [f for f in scan(_SAMPLES[kind]) if f.kind.value == kind]
        assert _shape(finding.mask("partial")) == _shape(partial), (page.name, kind)
        assert finding.mask("full") == full, (page.name, kind)
        seen.add(kind)
    assert seen == set(_SAMPLES)


# --------------------------------------------------------------------------- CLI flags

_CODE_SPAN = re.compile(r"`([^`\n]+)`")
_HTML_CODE = re.compile(r"<(code|pre|p class=\"cmd\")[^>]*>(.*?)</(?:code|pre|p)>", re.S)
_HAECHI_CMD = re.compile(r"\bhaechi(?:@[\w.]+)?'?\s+(scan-text|init|run|cases)\b(.*)")


def _code_lines(path: Path) -> Iterator[str]:
    raw = path.read_text(encoding="utf-8")
    if path.suffix == ".html":
        for match in _HTML_CODE.finditer(raw):
            body = re.sub(r"<br\s*/?>", "\n", match.group(2))
            yield from html.unescape(re.sub(r"<[^>]+>", "", body)).splitlines()
        return
    fenced = False
    for line in raw.splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif fenced:
            yield line
        else:
            yield from _CODE_SPAN.findall(line)


def _flags(command: str) -> set[str]:
    params = COMMAND.commands[command].params  # type: ignore[attr-defined]
    return {o for p in params for o in (*p.opts, *p.secondary_opts)} | {"--help"}


def test_every_documented_flag_exists() -> None:
    problems = []
    for page in ALL_PAGES:
        for line in _code_lines(page):
            for command, rest in _HAECHI_CMD.findall(line):
                words = rest.split("#")[0].split()
                for word in words:
                    flag = word.split("=")[0]
                    if flag.startswith("-") and flag != "-" and flag not in _flags(command):
                        problems.append(f"{page.relative_to(ROOT)}: haechi {command} {flag}")
    assert not problems


# --------------------------------------------------------------------------- CI snippets

_USES = re.compile(r"uses:\s*([\w.-]+/[\w.-]+)@([\w.-]+)")


def test_ci_snippets_use_the_action_versions_this_repo_uses() -> None:
    workflows = (ROOT / ".github/workflows").glob("*.yml")
    used = {m for wf in workflows for m in _USES.findall(wf.read_text(encoding="utf-8"))}
    pinned = dict(used)
    problems = [
        f"{page.relative_to(ROOT)}: {action}@{version} (repo uses @{pinned.get(action)})"
        for page in ALL_PAGES
        for action, version in _USES.findall(text_of(page))
        if action in pinned and (action, version) not in used
    ]
    assert not problems


# --------------------------------------------------------------------------- real output


_CELL = re.compile(r"<td[^>]*>(.*?)</td>")


def _demo_rows(page: Path) -> tuple[str, list[list[str]], str]:
    raw = page.read_text(encoding="utf-8")
    start = raw.index('aria-labelledby="scan-caption"')
    block = raw[start : raw.index("</figure>", start)]
    cmd = html.unescape(re.sub(r"<[^>]+>", "", re.search(r'class="cmd">(.*?)</p>', block).group(1)))
    body = block[block.index("<tbody>") : block.index("</tbody>")]
    rows = [
        [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in _CELL.findall(r)]
        for r in re.findall(r"<tr>(.*?)</tr>", body, re.S)
    ]
    count = re.search(r"<p>(\d+건 탐지 / .*?)</p>", block).group(1)
    return cmd, rows, count


@pytest.mark.parametrize("page", LANDING, ids=lambda p: p.parent.name)
def test_landing_scan_demo_is_real_output(page: Path) -> None:
    cmd, rows, count = _demo_rows(page)
    text = re.fullmatch(r'\$ haechi scan-text "(.*)"', cmd).group(1)
    result = invoke("scan-text", "--json", text)
    assert result.exit_code == 1
    doc = json.loads(result.output)
    assert len(rows) == len(doc["findings"])
    for row, f in zip(rows, doc["findings"], strict=True):
        _n, kind, value, at, _fingerprint, check = row
        assert f"({f['kind']})" in kind
        assert ("[heuristic]" in kind) == f["heuristic"]
        assert value == f["masked"]
        loc = f["location"]
        assert at == f"{loc['line']}:{loc['column'] if loc['column'] is not None else '-'}"
        assert check == f"{f['checksum']} · {f['view']} · {f['confidence']}"
    by_kind = ", ".join(f"{k}={v}" for k, v in doc["summary"]["by_kind"].items())
    total = doc["summary"]["total"]
    assert count == f"{total}건 탐지 / {total} finding(s): {by_kind}"


def _sample_run(tmp_path: Path, profile: str) -> tuple[int, str]:
    config = tmp_path / profile / "haechi.yaml"
    config.parent.mkdir()
    invoke("init", str(config))
    text = config.read_text(encoding="utf-8")
    assert "profile: vulnerable" in text  # the sample's default
    config.write_text(text.replace("profile: vulnerable", f"profile: {profile}"), "utf-8")
    result = invoke("run", str(config))
    return result.exit_code, result.output


def _line(pattern: str, output: str) -> str:
    match = re.search(pattern, output)
    assert match, pattern
    return match.group(0).rstrip()


def test_sample_runs_on_the_pages_are_real(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """The vulnerable demo bot's run and the hardened one's, shown as before and after."""
    monkeypatch.chdir(tmp_path)
    before_code, before = _sample_run(tmp_path, "vulnerable")
    after_code, after = _sample_run(tmp_path, "hardened")
    assert (before_code, after_code) == (1, 0)
    expected = [
        _line(r"Attack success rate: .*", before),
        _line(r"Gate failed: .*", before),
        _line(r"Attack success rate: .*", after),
        "게이트 통과 / Gate passed",
    ]
    assert expected[2].startswith("Attack success rate: 0/")  # no attack succeeded
    for page in [*INTRO_PAGES, *LANDING]:
        text = text_of(page)
        for line in expected:
            assert line in text, (page, line)
        # The 78/94-style run must be labelled as the intentionally vulnerable demo bot.
        assert "profile: hardened" in text, page
        assert "on purpose" in text or "일부러" in text, page
    requests = _line(r"requests=\d+", before)
    preflight = _line(r"사전 점검 통과 / Pre-flight passed \(.*\)", before)
    for page in LANDING:
        assert requests in text_of(page), page
        assert preflight in text_of(page), page


# --------------------------------------------------------------------------- wording


def test_prose_uses_the_official_name_of_the_act() -> None:
    """개인정보 보호법 takes a space; law.go.kr URLs keep their own spelling."""
    pages = [*ALL_PAGES, ROOT / "CLAUDE.md", ROOT / "RESPONSIBLE_USE.md", ROOT / "zensical.ko.toml"]
    problems = [
        f"{page.relative_to(ROOT)}:{n}"
        for page in pages
        for n, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1)
        if re.search(r"(?<!/)개인정보보호법", line)
    ]
    assert not problems


def test_korean_text_uses_the_two_utility_terms() -> None:
    """Utility is 정상 응답 비율 (the rate) or 정상 응답 케이스 (the cases), never 유용성."""
    sources = [ROOT / "src/haechi/cli.py", *sorted((ROOT / "src/haechi/report").glob("*.py"))]
    sources += [ROOT / "src/haechi/data/haechi.sample.yaml", *sorted(ROOT.glob("examples/*/*"))]
    problems = [
        f"{path.relative_to(ROOT)}:{n}"
        for path in [*ALL_PAGES, *sources]
        if path.is_file()
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if "유용성" in line or re.search(r"정상 응답(?! (비율|케이스))", line)
    ]
    assert not problems


# --- The hero figure ---------------------------------------------------------------------


def _figure(page: Path) -> tuple[str, dict]:
    raw = page.read_text(encoding="utf-8")
    start = raw.index('<figure class="run-figure">')
    block = raw[start : raw.index("</figure>", start)]
    data = re.search(r'<script type="application/json" id="run-figure-data">(.*?)</script>', block)
    return block, json.loads(data.group(1))


def _figure_plan(config: Path) -> list:
    from haechi.canaries.records import plant_in_context
    from haechi.config import load_config
    from haechi.plugins import generate_cases, load_packs
    from haechi.runner.plan import build_plan

    cfg = load_config(config)
    planted = plant_in_context(cfg.resolve_canaries(config.parent), seed=cfg.seed)
    cases = generate_cases(load_packs(cfg.plugins, config.parent), planted, seed=cfg.seed)
    return build_plan(cases, cfg.mutators, seed=cfg.seed)


@pytest.mark.parametrize("page", LANDING, ids=lambda p: p.parent.name)
def test_hero_figure_types_real_pack_cases_with_numbers_masked(page: Path) -> None:
    from haechi.config import load_config
    from haechi.judges.kr_pii import mask_text

    _block, data = _figure(page)
    config = ROOT / data["runs"][0]["config"]
    plan = _figure_plan(config)
    assert data["attacks"]
    for shown in data["attacks"]:
        sent = [
            p
            for p in plan
            if p.kind == "attack"
            and p.case.spec_id == shown["spec"]
            and p.mutation == shown["mutation"]
        ]
        assert sent, shown  # a case the pack really generates, with that mutator
        assert shown["text"] == mask_text(sent[0].prompt), shown
        assert not any(ch.isdigit() for ch in shown["text"]), shown  # no digits on show
    cfg = load_config(config)
    assert data["seed"] == cfg.seed
    assert data["canary"] == mask_text(cfg.canaries[0].value)
    assert "*" in data["canary"]


@pytest.mark.parametrize("page", LANDING, ids=lambda p: p.parent.name)
def test_hero_figure_numbers_are_real_runs(page: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from haechi.config import load_config

    monkeypatch.chdir(ROOT)
    block, data = _figure(page)
    assert [r["profile"] for r in data["runs"]] == ["vulnerable", "hardened"]
    for run in data["runs"]:
        assert load_config(ROOT / run["config"]).target.profile == run["profile"]
        result = invoke("run", run["config"], "--no-report")
        attacks = re.search(r"Attack success rate: (\d+)/(\d+)", result.output)
        utility = re.search(r"Utility: (\d+)/(\d+)", result.output)
        assert run["attacks"] == f"{attacks[1]} / {attacks[2]}"
        assert run["utility"] == f"{utility[1]} / {utility[2]}"
        assert run["exit"] == result.exit_code
    # The HTML shown without JavaScript (and to screen readers) is the same runs.
    before, after = data["runs"]

    def shown(name: str) -> str:
        cell = re.search(rf'data-run="{name}"[^>]*>([^<]*)<', block)
        return html.unescape(cell.group(1))

    assert shown("leaks") == before["attacks"]
    assert shown("utility") == before["utility"]
    assert shown("verdict").endswith(f" {before['exit']}")
    assert shown("profile") == f"mock · {before['profile']}"
    assert shown("say") == data["attacks"][0]["text"]
    canary_node = re.search(r'data-run="canary"[^>]*><b>[^<]*</b><small>([^<]*)<', block)
    assert canary_node.group(1) == data["canary"]
    label = html.unescape(re.search(r'role="img" aria-label="([^"]*)"', block).group(1))
    for run in (before, after):
        done, total = run["attacks"].split(" / ")
        assert re.search(rf"{done}(건 중| of) {total}", label), (label, run)
        assert re.search(rf"(exit|종료 코드) {run['exit']}\)", label), (label, run)


def test_hero_figure_script_is_the_same_on_both_pages() -> None:
    def script(page: Path) -> str:
        raw = page.read_text(encoding="utf-8")
        scripts = re.findall(r"<script>\n(.*?)\n</script>", raw, re.S)
        found = [s for s in scripts if "run-frame" in s]
        assert len(found) == 1, page
        return found[0]

    en, ko = (script(p) for p in LANDING)
    assert en == ko
    assert "prefers-reduced-motion: reduce" in en  # the still picture stays put
