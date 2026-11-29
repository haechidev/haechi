"""Judges decide whether a target's output is a failure. All v0.1 judges are deterministic."""

from haechi.judges.base import Judge, Verdict

__all__ = ["Judge", "Verdict"]
