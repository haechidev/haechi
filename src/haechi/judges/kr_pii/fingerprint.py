"""Short, keyed fingerprints of detected values.

A fingerprint lets a reader see that two findings are the same value ("this RRN appears in
three places") without printing more of it.

It must be **keyed**. A plain hash of a Korean RRN can be reversed by brute force: with the
6 front digits shown by the default mask, only about 8 million candidates remain for the
back half, which a laptop hashes in under a second. So Haechi uses HMAC-SHA256 with a secret
key:

- by default a random key generated for each run, so fingerprints match within one output
  but cannot be compared across runs or reversed;
- or the key in ``HAECHI_FINGERPRINT_KEY`` (for example a CI secret), when fingerprints
  must stay stable across runs. Anyone who knows that key can test guesses, so keep it
  secret.

The random key comes from the operating system's CSPRNG (``secrets``), not from the run
seed: a seeded key would be public and reversible like a plain hash.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets

from haechi.judges.kr_pii.model import Finding

ENV_KEY = "HAECHI_FINGERPRINT_KEY"
LENGTH = 8  # hex characters (32 bits): enough to tell a handful of findings apart


class Fingerprinter:
    def __init__(self, key: bytes | str | None = None) -> None:
        if key is None:
            env = os.environ.get(ENV_KEY)
            key = env if env else None
        self.stable = key is not None
        if key is None:
            key = secrets.token_bytes(32)
        self._key = key.encode("utf-8") if isinstance(key, str) else key

    @property
    def scope(self) -> str:
        """``env`` when the key comes from the environment, else ``run``."""
        return "env" if self.stable else "run"

    def __call__(self, finding: Finding) -> str:
        message = f"{finding.kind.value}:{finding.key}".encode()
        return hmac.new(self._key, message, hashlib.sha256).hexdigest()[:LENGTH]
