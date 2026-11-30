"""Reports: JSON (``schema_version: 1``) and Markdown, masked by default."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from haechi.report.build import (
    DISCLAIMER,
    REPORT_SCHEMA_VERSION,
    GateResult,
    build_report,
    evaluate_gate,
)
from haechi.report.markdown import render_markdown
from haechi.report.redact import Redactor, known_secrets, redact

__all__ = [
    "DISCLAIMER",
    "REPORT_SCHEMA_VERSION",
    "GateResult",
    "Redactor",
    "build_report",
    "evaluate_gate",
    "known_secrets",
    "redact",
    "render_markdown",
    "write_reports",
]


def write_reports(report: Mapping[str, Any], out_dir: str | Path) -> tuple[Path, Path]:
    """Write ``report.json`` and ``report.md`` to ``out_dir``; returns both paths."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out / "report.json", out / "report.md"
    json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8")
    md_path.write_text(render_markdown(report), "utf-8")
    return json_path, md_path
