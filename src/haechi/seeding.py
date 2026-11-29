"""Seed derivation. Every random choice in Haechi comes from an RNG derived here.

Python's built-in ``hash()`` is salted per process, so it must never be used for seeding.
We hash the seed and a path of labels with SHA-256 instead, which is stable across runs,
machines and Python versions.
"""

from __future__ import annotations

import hashlib
import random


def derive_seed(seed: int, *parts: object) -> int:
    payload = "\x1f".join([str(seed), *map(str, parts)]).encode("utf-8")
    return int.from_bytes(hashlib.sha256(payload).digest()[:8], "big")


def derive_rng(seed: int, *parts: object) -> random.Random:
    """An independent, reproducible RNG for ``(seed, *parts)``."""
    return random.Random(derive_seed(seed, *parts))
