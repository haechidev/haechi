"""Error types. User-facing messages are bilingual (Korean first, then English)."""

from __future__ import annotations


class HaechiError(Exception):
    """Base error carrying a Korean and an English message."""

    exit_code = 2

    def __init__(self, ko: str, en: str) -> None:
        super().__init__(en)
        self.ko = ko
        self.en = en

    def __str__(self) -> str:
        # Some messages (e.g. formatted validation errors) are already bilingual per line.
        return f"{self.ko}\n{self.en}" if self.en else self.ko


class ConfigError(HaechiError):
    """Invalid or unreadable configuration."""


class InputError(HaechiError):
    """Invalid command-line input (missing text, unreadable file, …)."""
