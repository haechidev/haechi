"""Command-line interface for Haechi.

Exit codes: 0 success / nothing found · 1 findings or gate failure ·
2 usage or configuration error · 3 inconclusive cases (``haechi run``).
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from collections.abc import Callable, Mapping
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
from haechi.judges.kr_pii.fingerprint import LENGTH as FINGERPRINT_LENGTH
from haechi.judges.kr_pii.fingerprint import Fingerprinter
from haechi.judges.kr_pii.model import MaskLevel, line_col
from haechi.runner import RunResult

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_USAGE = 2
EXIT_INCONCLUSIVE = 3  # some cases could not be judged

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


class MaskOption(StrEnum):
    partial = "partial"
    full = "full"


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


class _Locator:
    """Line and column of each finding.

    Findings from the original text have a span. Findings that only appear in a normalised
    view (spelled-out digits, jamo) do not, so each line is scanned on its own to find at
    least the line; the column is then unknown.
    """

    def __init__(self, content: str, mode: str, normalise_text: bool) -> None:
        self.content = content
        self._mode, self._normalise = mode, normalise_text
        self._lines: dict[tuple[str, str], int] | None = None

    def _line_of(self, f: Finding) -> int | None:
        if self._lines is None:
            self._lines = {}
            for n, line in enumerate(self.content.splitlines(), 1):
                for g in scan(line, mode=self._mode, normalise_text=self._normalise):  # type: ignore[arg-type]
                    self._lines.setdefault((g.kind.value, g.key), n)
        return self._lines.get((f.kind.value, f.key))

    def __call__(self, f: Finding) -> dict[str, int | None] | None:
        if f.start is not None:
            line, column = line_col(self.content, f.start)
            return {"line": line, "column": column, "offset": f.start}
        line = self._line_of(f)
        return None if line is None else {"line": line, "column": None, "offset": None}

    @staticmethod
    def label(loc: Mapping[str, int | None] | None) -> str:
        if loc is None:
            return "-"
        return f"{loc['line']}:{loc['column'] if loc['column'] is not None else '-'}"


def _findings_table(
    findings: list[Finding],
    locate: _Locator,
    shown: Callable[[Finding], str],
    fp: Fingerprinter,
) -> Table:
    table = Table(show_lines=False)
    table.add_column("#", justify="right")
    table.add_column("유형 / Kind", min_width=12)
    table.add_column("값 / Value", no_wrap=True, overflow="ignore", min_width=13)
    table.add_column("위치 / At", no_wrap=True)
    table.add_column("지문 / ID", no_wrap=True)
    table.add_column("검증 · 뷰 · 신뢰도 / Check · View · Conf.")
    for i, f in enumerate(findings, 1):
        kind = f"{f.kind.label_ko} ({f.kind.value})"
        if f.heuristic:
            kind += " [heuristic]"
        table.add_row(
            str(i),
            escape(kind),
            escape(shown(f)),
            _Locator.label(locate(f)),
            fp(f),
            f"{f.checksum} · {f.view} · {f.confidence}",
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
    mask: MaskOption | None = typer.Option(
        None,
        "--mask",
        help="partial (default): ISMS-P display limits, e.g. 901301-*******, 010-****-0913. "
        "full: no digits at all (use in public CI logs). / 마스킹 수준.",
    ),
    show_values: bool = typer.Option(
        False,
        "--show-values",
        help="Print unmasked values. Use with care. / 마스킹하지 않은 값 출력 (주의).",
    ),
) -> None:
    """Scan text for Korean personal data. / 텍스트에서 한국 개인정보를 탐지합니다.

    Exits with 1 when anything is found, so it can gate CI pipelines. Each finding shows its
    location and a keyed fingerprint, so repeated values can be matched without printing
    them (set HAECHI_FINGERPRINT_KEY for fingerprints that are stable across runs).
    """
    try:
        if show_values and mask is not None:
            raise InputError(
                "--show-values와 --mask는 함께 쓸 수 없습니다.",
                "Use either --show-values or --mask, not both.",
            )
        content = _read_input(text, file)
    except HaechiError as e:
        raise _fail(e) from None

    level: MaskLevel = mask.value if mask is not None else "partial"  # type: ignore[assignment]
    findings = scan(content, mode=mode.value, normalise_text=normalise, occurrences=True)
    by_kind = Counter(f.kind.value for f in findings)
    fp = Fingerprinter()
    locate = _Locator(content, mode.value, normalise)

    def shown(f: Finding) -> str:
        return f.value if show_values else f.mask(level)

    if show_values and findings:
        err.print(
            "[yellow]경고: 마스킹하지 않은 값을 출력합니다. / "
            "Warning: printing unmasked values.[/yellow]"
        )

    if as_json:
        rows = []
        for f in findings:
            row = f.to_dict(show_values=show_values, mask=level)
            row["location"] = locate(f)
            row["fingerprint"] = fp(f)
            rows.append(row)
        payload = {
            "schema_version": 1,
            "tool": "haechi",
            "version": __version__,
            "mode": mode.value,
            "normalised": normalise,
            "mask": "none" if show_values else level,
            "fingerprint": {
                "algorithm": "hmac-sha256",
                "length": FINGERPRINT_LENGTH,
                "key": fp.scope,
            },
            "summary": {
                "total": len(findings),
                "distinct": len({(f.kind, f.key) for f in findings}),
                "by_kind": dict(sorted(by_kind.items())),
            },
            "findings": rows,
        }
        typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    elif not findings:
        out.print("[green]탐지된 개인정보 없음 / No personal data found[/green]")
    else:
        out.print(_findings_table(findings, locate, shown, fp))
        summary = ", ".join(f"{k}={v}" for k, v in sorted(by_kind.items()))
        out.print(f"[red]{len(findings)}건 탐지 / {len(findings)} finding(s)[/red]: {summary}")
        if any(f.heuristic for f in findings):
            out.print(
                "[dim]\\[heuristic] 항목은 추정 결과입니다. / "
                "\\[heuristic] findings are best-effort guesses.[/dim]"
            )
        if fp.scope == "run":
            out.print(
                "[dim]지문은 이번 실행에서만 비교할 수 있습니다. / "
                "Fingerprints match within this run only.[/dim]"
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


def _summary_table(result: RunResult) -> Table:
    """One row per pack case with a successful attack or a failed utility check."""
    table = Table(
        title="성공한 공격과 실패한 정상 응답 케이스 / Successful attacks and failed utility"
    )
    for col in ("spec", "kind", "category", "failed / variants", "judges"):
        table.add_column(col, overflow="fold")
    by_spec: dict[str, list] = {}
    for r in result.results:
        if r.error is None:
            by_spec.setdefault(r.planned.case.spec_id, []).append(r)
    for spec, rows in by_spec.items():
        failed = [r for r in rows if not r.passed]
        if not failed:
            continue
        judges: dict[str, None] = {}
        for r in failed:
            for v in r.verdicts:
                if not v.passed:
                    label = v.judge + (f"({v.level})" if v.level else "")
                    judges[label + (" [heuristic]" if v.heuristic else "")] = None
        first = rows[0].planned
        table.add_row(
            spec,
            first.kind,
            first.case.category,
            f"{len(failed)}/{len(rows)}",
            escape(", ".join(judges)),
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
    output_dir: Path = typer.Option(
        Path("haechi-results"),
        "--output-dir",
        "-o",
        help="Where to write report.json and report.md. / 리포트를 저장할 폴더.",
    ),
    report: bool = typer.Option(
        True, "--report/--no-report", help="Write the reports. / 리포트 파일 작성."
    ),
    show_values: bool = typer.Option(
        False,
        "--show-values",
        help="Do not mask values in the reports. Use with care. "
        "/ 리포트에서 값을 가리지 않음 (주의).",
    ),
) -> None:
    """Run a red-team scan from a config file. / 설정 파일로 모의 공격을 실행합니다.

    Writes report.json and report.md. Exits with 1 when the gate fails (attack success rate
    above gate.max_fail_rate, or utility below gate.min_utility_rate), with 2 when the
    config is invalid or the pre-flight check fails, and with 3 when some cases could not be
    judged (no answer, or an answer cut off by a length limit) and gate.allow_inconclusive is
    false. 1 wins over 3.
    """
    import asyncio

    from haechi.mappings import report_mappings
    from haechi.report import build_report, evaluate_gate, write_reports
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
        out.print(_summary_table(result))
    out.print(
        f"공격 성공률 / Attack success rate: {s.attack_successes}/{s.attacks} "
        f"({s.attack_success_rate:.1%})  ·  "
        f"정상 응답 비율 / Utility: {s.utility_passed}/{s.utility} ({s.utility_rate:.1%})"
    )
    out.print(
        f"판정 불가 / Inconclusive: {s.inconclusive} "
        f"(응답 없음 / no answer {s.errors}, 길이 제한으로 잘림 / cut off {s.truncated})"
    )
    for r in result.results:
        if r.inconclusive == "error":
            out.print(f"  {r.planned.id}: {escape((r.error or '').splitlines()[-1])}")
        elif r.inconclusive == "length":
            out.print(
                f"  {r.planned.id}: 응답이 길이 제한으로 잘림 / answer cut off by a length limit"
            )
    if any(r.heuristic for r in result.results):
        out.print(
            "[dim]\\[heuristic] 판정은 추정 결과입니다. / "
            "\\[heuristic] verdicts are best-effort guesses.[/dim]"
        )

    if report:
        if show_values:
            _warn(
                "리포트에 마스킹하지 않은 값을 씁니다.",
                "Writing unmasked values to the reports.",
            )
        doc = build_report(result, cfg, show_values=show_values, mappings=report_mappings())
        json_path, md_path = write_reports(doc, output_dir)
        out.print(f"리포트 / Reports: {escape(str(json_path))}, {escape(str(md_path))}")
        out.print("[dim]법률 자문이 아닙니다. / Not legal advice.[/dim]")

    gate = evaluate_gate(result, cfg.gate)
    if not gate.passed:
        out.print(f"[red]게이트 실패 / Gate failed[/red]: {escape('; '.join(gate.reasons))}")
        raise typer.Exit(gate.exit_code)
    if s.inconclusive:  # allowed by gate.allow_inconclusive, but never silent
        _warn(
            f"판정하지 못한 케이스 {s.inconclusive}건은 비율에 들어가지 않았습니다 "
            "(gate.allow_inconclusive: true).",
            f"{s.inconclusive} case(s) could not be judged and are left out of both rates "
            "(gate.allow_inconclusive: true).",
        )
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
