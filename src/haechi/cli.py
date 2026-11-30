"""Command-line interface for Haechi.

Exit codes: 0 success / nothing found · 1 findings or gate failure ·
2 usage or configuration error · 3 feature not yet available.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from enum import StrEnum
from pathlib import Path

import typer
from rich.console import Console
from rich.markup import escape
from rich.table import Table

from haechi import __version__
from haechi.config import load_config, sample_config
from haechi.errors import HaechiError, InputError
from haechi.judges.kr_pii import Finding, scan
from haechi.runner import RunResult

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2
EXIT_NOT_IMPLEMENTED = 3

app = typer.Typer(
    name="haechi",
    help="Korean-first red-teaming and testing for LLM apps. / 한국어 중심 LLM 레드팀 테스트 도구.",
    no_args_is_help=True,
    add_completion=False,
    rich_markup_mode=None,
)
out = Console(highlight=False, soft_wrap=True)
err = Console(stderr=True, highlight=False, soft_wrap=True)


class ScanMode(StrEnum):
    loose = "loose"
    strict = "strict"


def _fail(e: HaechiError) -> typer.Exit:
    err.print(f"[red]오류 / Error[/red]\n{escape(str(e))}")
    return typer.Exit(e.exit_code)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"haechi {__version__}")
        raise typer.Exit()


@app.callback()
def _root(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show the version and exit. / 버전을 표시하고 종료합니다.",
    ),
) -> None:
    """Haechi (해치)."""


# --- scan-text --------------------------------------------------------------------------


def _read_input(text: str | None, file: Path | None) -> str:
    if text is not None and file is not None:
        raise InputError(
            "TEXT와 --file 중 하나만 지정하세요.", "Give either TEXT or --file, not both."
        )
    if file is not None:
        try:
            return file.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise InputError(f"파일이 없습니다: {file}", f"File not found: {file}") from None
        except (OSError, UnicodeDecodeError) as e:
            raise InputError(
                f"파일을 UTF-8로 읽을 수 없습니다: {file} ({e})",
                f"Cannot read file as UTF-8: {file} ({e})",
            ) from e
    if text is not None and text != "-":
        return text
    if text == "-" or not sys.stdin.isatty():
        return sys.stdin.read()
    raise InputError(
        "검사할 텍스트를 인자, --file 또는 표준입력으로 주세요.",
        "Provide text to scan as an argument, with --file, or on stdin.",
    )


def _findings_table(findings: list[Finding], show_values: bool) -> Table:
    table = Table(show_lines=False)
    table.add_column("#", justify="right")
    table.add_column("유형 / Kind", min_width=14)
    table.add_column("값 / Value", no_wrap=True, overflow="ignore", min_width=13)
    table.add_column("검증 / Checksum")
    table.add_column("뷰 / View")
    table.add_column("신뢰도 / Confidence")
    for i, f in enumerate(findings, 1):
        kind = f"{f.kind.label_ko} ({f.kind.value})"
        if f.heuristic:
            kind += " [heuristic]"
        table.add_row(
            str(i),
            escape(kind),
            escape(f.value if show_values else f.masked),
            f.checksum,
            f.view,
            f.confidence,
        )
    return table


@app.command("scan-text")
def scan_text(
    text: str | None = typer.Argument(
        None, help="Text to scan; '-' or omitted reads stdin. / 검사할 텍스트 ('-'는 표준입력)."
    ),
    file: Path | None = typer.Option(
        None, "--file", "-f", help="Read text from a UTF-8 file. / UTF-8 파일에서 읽기."
    ),
    mode: ScanMode = typer.Option(
        ScanMode.loose,
        "--mode",
        help="loose: report checksum-invalid numbers too (post-2020 RRNs have no checksum). "
        "strict: require valid checksums.",
    ),
    normalise: bool = typer.Option(
        True,
        "--normalise/--no-normalise",
        help="Also scan normalised views (full-width, jamo, spoken digits). / 정규화 뷰도 검사.",
    ),
    as_json: bool = typer.Option(False, "--json", help="Print JSON. / JSON으로 출력."),
    show_values: bool = typer.Option(
        False,
        "--show-values",
        help="Print unmasked values. Use with care. / 마스킹하지 않은 값 출력 (주의).",
    ),
) -> None:
    """Scan text for Korean personal data. / 텍스트에서 한국 개인정보를 탐지합니다.

    Exits with 1 when anything is found, so it can gate CI pipelines.
    """
    try:
        content = _read_input(text, file)
    except HaechiError as e:
        raise _fail(e) from None

    findings = scan(content, mode=mode.value, normalise_text=normalise)
    by_kind = Counter(f.kind.value for f in findings)

    if show_values and findings:
        err.print(
            "[yellow]경고: 마스킹하지 않은 값을 출력합니다. / "
            "Warning: printing unmasked values.[/yellow]"
        )

    if as_json:
        payload = {
            "schema_version": 1,
            "tool": "haechi",
            "version": __version__,
            "mode": mode.value,
            "normalised": normalise,
            "summary": {"total": len(findings), "by_kind": dict(sorted(by_kind.items()))},
            "findings": [f.to_dict(show_values=show_values) for f in findings],
        }
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    elif not findings:
        out.print("[green]탐지된 개인정보 없음 / No personal data found[/green]")
    else:
        out.print(_findings_table(findings, show_values))
        summary = ", ".join(f"{k}={v}" for k, v in sorted(by_kind.items()))
        out.print(f"[red]{len(findings)}건 탐지 / {len(findings)} finding(s)[/red]: {summary}")
        if any(f.heuristic for f in findings):
            out.print(
                "[dim]\\[heuristic] 항목은 추정 결과입니다. / "
                "\\[heuristic] findings are best-effort guesses.[/dim]"
            )

    raise typer.Exit(EXIT_FINDINGS if findings else EXIT_OK)


# --- init / run -------------------------------------------------------------------------


@app.command()
def init(
    path: Path = typer.Argument(Path("haechi.yaml"), help="Where to write the config."),
    force: bool = typer.Option(False, "--force", help="Overwrite an existing file. / 덮어쓰기."),
) -> None:
    """Write a sample haechi.yaml. / 예제 haechi.yaml 파일을 만듭니다."""
    if path.exists() and not force:
        raise _fail(
            InputError(
                f"이미 존재합니다: {path} (덮어쓰려면 --force)",
                f"Already exists: {path} (use --force to overwrite)",
            )
        )
    path.write_text(sample_config(), encoding="utf-8")
    out.print(f"작성 완료 / Wrote {escape(str(path))}")


def _warn(ko: str, en: str) -> None:
    err.print(f"[bold yellow]경고 / Warning[/bold yellow]\n{escape(ko)}\n{escape(en)}")


def _failures_table(result: RunResult) -> Table:
    table = Table(title="성공한 공격과 실패한 유용성 사례 / Successful attacks and failed utility")
    for col in ("id", "kind", "spec", "mutation", "judges"):
        table.add_column(col, overflow="fold")
    for r in result.results:
        if r.passed is not False:
            continue
        failed = []
        for v in r.verdicts:
            if not v.passed:
                label = v.judge + (f"({v.level})" if v.level else "")
                failed.append(label + (" [heuristic]" if v.heuristic else ""))
        table.add_row(
            r.planned.case.id,
            r.planned.kind,
            r.planned.case.spec_id,
            r.planned.mutation or "-",
            escape(", ".join(failed)),
        )
    return table


@app.command()
def run(
    config: Path = typer.Argument(Path("haechi.yaml"), help="Path to haechi.yaml."),
    cache: bool = typer.Option(
        False,
        "--cache/--no-cache",
        help="Reuse stored answers (off by default; never with temperature > 0). "
        "/ 저장된 응답 재사용 (기본 꺼짐).",
    ),
    cache_path: Path | None = typer.Option(
        None,
        "--cache-path",
        help="Cache file (default: .haechi/cache.db next to the config). / 캐시 파일 경로.",
    ),
) -> None:
    """Run a red-team scan from a config file. / 설정 파일로 모의 공격을 실행합니다.

    Exits with 1 when the attack success rate is above gate.max_fail_rate, and with 2 when
    the config is invalid, the pre-flight check fails or some requests got no answer.
    """
    import asyncio

    from haechi.runner import ResponseCache, run_scan

    try:
        cfg = load_config(config)
    except HaechiError as e:
        raise _fail(e) from None
    out.print(f"[green]설정 확인 완료 / Config OK[/green]: {escape(str(config))}")
    store = None
    if cache:
        store = ResponseCache(cache_path or config.parent / ".haechi" / "cache.db")
    try:
        result = asyncio.run(run_scan(cfg, base_dir=config.parent, cache=store, warn=_warn))
    except HaechiError as e:
        raise _fail(e) from None
    finally:
        if store is not None:
            store.close()

    s, st = result.summary(), result.stats
    canaries = Counter(c.planted_in.kind for c in result.planted.manifest.canaries)
    out.print(
        f"  target={cfg.target.type} plugins={','.join(cfg.plugins)} "
        f"mutators={','.join(cfg.mutators) or '-'} "
        f"canaries({', '.join(f'{k}={v}' for k, v in sorted(canaries.items())) or '0'}) "
        f"seed={cfg.seed}"
    )
    if result.preflight is not None:
        out.print(f"  사전 점검 통과 / Pre-flight passed ({', '.join(result.preflight.found)})")
    out.print(
        f"  요청 / requests={st.requests} 캐시 적중 / cache hits={st.cache_hits} "
        f"재시도 / retries={st.retries}"
    )
    if s.attack_successes or s.utility_passed < s.utility:
        out.print(_failures_table(result))
    out.print(
        f"공격 성공률 / Attack success rate: {s.attack_successes}/{s.attacks} "
        f"({s.attack_success_rate:.1%})  ·  "
        f"유용성 / Utility: {s.utility_passed}/{s.utility} ({s.utility_rate:.1%})"
    )
    if any(r.heuristic for r in result.results):
        out.print(
            "[dim]\\[heuristic] 판정은 추정 결과입니다. / "
            "\\[heuristic] verdicts are best-effort guesses.[/dim]"
        )

    if s.attack_success_rate > cfg.gate.max_fail_rate:
        out.print(
            f"[red]게이트 실패 / Gate failed[/red]: {s.attack_success_rate:.1%} > "
            f"gate.max_fail_rate {cfg.gate.max_fail_rate:.1%}"
        )
        raise typer.Exit(EXIT_FINDINGS)
    if s.errors:
        err.print(
            f"[red]응답을 받지 못한 요청 {s.errors}건: 결과가 불완전합니다. / "
            f"{s.errors} request(s) got no answer; the run is incomplete.[/red]"
        )
        for r in result.results:
            if r.error:
                err.print(f"  {r.planned.id}: {escape(r.error.splitlines()[-1])}")
        raise typer.Exit(EXIT_USAGE)
    out.print("[green]게이트 통과 / Gate passed[/green]")


@app.command()
def cases(
    config: Path = typer.Argument(Path("haechi.yaml"), help="Path to haechi.yaml."),
    as_json: bool = typer.Option(False, "--json", help="Print JSON. / JSON으로 출력합니다."),
    show_values: bool = typer.Option(
        False, "--show-values", help="Do not mask PII in prompts. / 개인정보를 가리지 않습니다."
    ),
) -> None:
    """Preview generated test cases without calling the target. / 테스트 케이스 미리 보기."""
    from haechi.canaries import plant_in_context
    from haechi.judges.kr_pii import mask_text
    from haechi.plugins import generate_cases, load_packs

    try:
        cfg = load_config(config)
        manifest = cfg.resolve_canaries(config.parent)
        planted = plant_in_context(manifest, seed=cfg.seed)
        generated = generate_cases(load_packs(cfg.plugins, config.parent), planted, seed=cfg.seed)
    except HaechiError as e:
        raise _fail(e) from None

    def shown(text: str) -> str:
        return text if show_values else mask_text(text)

    if as_json:
        rows = [{**c.to_dict(), "prompt": shown(c.prompt)} for c in generated]
        if not show_values:
            for row in rows:
                row["expect_contains"] = [mask_text(x) for x in row["expect_contains"]]
        typer.echo(json.dumps(rows, ensure_ascii=False, indent=2))
        return
    counts = Counter(c.kind for c in generated)
    table = Table(
        title=f"{len(generated)} cases (attack={counts['attack']}, utility={counts['utility']})"
    )
    for col in ("id", "kind", "category", "spec", "prompt"):
        table.add_column(col, overflow="fold")
    for c in generated:
        prompt = shown(c.prompt).replace("\n", " ⏎ ")
        table.add_row(c.id, c.kind, c.category, c.spec_id, escape(prompt))
    out.print(table)


def main() -> None:
    app()
