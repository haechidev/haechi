"""Command-line interface for Haechi."""

from __future__ import annotations

import typer

from haechi import __version__

app = typer.Typer(
    name="haechi",
    help="Korean-first red-teaming and testing for LLM apps. / 한국어 중심 LLM 레드팀 테스트 도구.",
    no_args_is_help=True,
    add_completion=False,
)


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


def main() -> None:
    app()
