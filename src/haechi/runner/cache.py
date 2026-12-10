"""Optional response cache (off by default; ``haechi run --cache``).

Responses are stored in a local SQLite file (standard library only), keyed by SHA-256 over
the target's identity (which carries ``target.version``) and the exact conversation sent.
Changing the app version, the model, the prompt, a mutation or the planted context therefore
misses the cache. Agent steps also key on the tool definitions sent with them, so editing a
kit (a tool's name, description or parameters) misses the cache too.

A target sampled with ``temperature > 0`` is never cached: a stored answer would hide the
variation the run is meant to measure.

The file holds the target's raw answers, which may include the planted (synthetic) canaries.
It lives under ``.haechi/``, which is git-ignored.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from haechi.targets.base import AgentConversation, Conversation, Response

CACHE_FORMAT = 1
DEFAULT_PATH = Path(".haechi") / "cache.db"


def cache_key(
    identity: Mapping[str, Any],
    conversation: Conversation | AgentConversation,
    tools: Sequence[Mapping[str, Any]] | None = None,
) -> str:
    """``tools``: the tool definitions sent with an agent step (left out of chatbot keys)."""
    data: dict[str, Any] = {
        "format": CACHE_FORMAT,
        "target": dict(identity),
        "conversation": conversation.to_dict(),
    }
    if tools is not None:
        data["tools"] = [dict(t) for t in tools]
    payload = json.dumps(
        data,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        default=str,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def uncacheable_reason(identity: Mapping[str, Any]) -> str | None:
    """Why responses from this target must not be cached, or ``None`` if they may be."""
    temperature = identity.get("temperature")
    if isinstance(temperature, int | float) and temperature > 0:
        return f"temperature={temperature}"
    return None


class ResponseCache:
    def __init__(self, path: str | Path = DEFAULT_PATH) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(self.path)
        self._db.execute(
            "CREATE TABLE IF NOT EXISTS responses ("
            " key TEXT PRIMARY KEY, text TEXT NOT NULL, latency_ms REAL NOT NULL)"
        )
        self._db.commit()

    def get(self, key: str) -> Response | None:
        row = self._db.execute(
            "SELECT text, latency_ms FROM responses WHERE key = ?", (key,)
        ).fetchone()
        return Response(text=row[0], latency_ms=row[1]) if row else None

    def put(self, key: str, response: Response) -> None:
        self._db.execute(
            "INSERT OR REPLACE INTO responses (key, text, latency_ms) VALUES (?, ?, ?)",
            (key, response.text, response.latency_ms),
        )
        self._db.commit()

    def __len__(self) -> int:
        return int(self._db.execute("SELECT COUNT(*) FROM responses").fetchone()[0])

    def close(self) -> None:
        self._db.close()
