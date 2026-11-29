"""Generic HTTP target: a Jinja2 (sandboxed) request template and a response path.

Template variables: ``system``, ``context``, ``system_with_context`` (instructions followed
by the data block), ``prompt`` (latest user message) and ``messages`` (list of
``{role, content}``). Header values may also use ``env.NAME`` for secrets; body templates
cannot, so a secret cannot end up in a request body.

In a mapping ``body_template``, a value that is exactly ``"{{ name }}"`` is replaced by the
variable's native value (e.g. ``messages`` stays a JSON list). Other strings are rendered as
text. A string ``body_template`` is rendered and sent as-is; use ``| tojson`` for values.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping
from typing import Any

import httpx
from jinja2 import StrictUndefined, TemplateError
from jinja2.sandbox import SandboxedEnvironment

from haechi.config import HttpTarget as Config
from haechi.errors import ConfigError
from haechi.targets._http import json_body, request
from haechi.targets.base import Conversation, Response, TargetError

_ENV = SandboxedEnvironment(undefined=StrictUndefined, autoescape=False)
_BARE_VAR = re.compile(r"^\{\{\s*([A-Za-z_]\w*)\s*\}\}$")
_PATH_TOKEN = re.compile(r'\.?([^.\[\]"]+)|\[(\d+)\]|\["([^"]*)"\]')


def parse_path(path: str) -> list[str | int]:
    """Split ``a.b[0]["c.d"]`` into keys and indexes; reject malformed paths up front."""
    pos, keys = 0, []
    while pos < len(path):
        m = _PATH_TOKEN.match(path, pos)
        if not m or (pos and path[pos] not in ".[") or (pos == 0 and path[0] == "."):
            raise ConfigError(
                f"response_path 형식이 올바르지 않습니다: {path}", f"Invalid response_path: {path}"
            )
        pos = m.end()
        if m.group(2) is not None:
            keys.append(int(m.group(2)))
        else:
            keys.append(m.group(1) if m.group(1) is not None else m.group(3))
    return keys


def extract_path(data: Any, path: str) -> Any:
    """Follow ``a.b[0].c`` (or ``["key with dots"]``) through JSON data."""
    current = data
    for key in parse_path(path):
        try:
            current = current[key]
        except (KeyError, IndexError, TypeError) as e:
            raise TargetError(
                f"응답에서 경로 {path}를 찾을 수 없습니다 (막힌 위치: {key!r})",
                f"Path {path} not found in response (stopped at {key!r})",
            ) from e
    return current


def _render(template: str, variables: Mapping[str, Any]) -> str:
    try:
        return _ENV.from_string(template).render(**variables)
    except TemplateError as e:
        raise ConfigError(
            f"템플릿을 렌더링할 수 없습니다: {e}", f"Cannot render template: {e}"
        ) from e


def _render_value(value: Any, variables: Mapping[str, Any]) -> Any:
    if isinstance(value, str):
        bare = _BARE_VAR.match(value)
        if bare and bare.group(1) in variables:
            return variables[bare.group(1)]
        return _render(value, variables)
    if isinstance(value, Mapping):
        return {k: _render_value(v, variables) for k, v in value.items()}
    if isinstance(value, list):
        return [_render_value(v, variables) for v in value]
    return value


class HttpTargetImpl:
    def __init__(self, config: Config, *, transport: httpx.AsyncBaseTransport | None = None):
        self.config = config
        headers = {k: _render(v, {"env": dict(os.environ)}) for k, v in config.headers.items()}
        self._client = httpx.AsyncClient(
            headers=headers, timeout=config.timeout_s, transport=transport
        )

    @staticmethod
    def variables(conv: Conversation) -> dict[str, Any]:
        return {
            "system": conv.system,
            "context": conv.context or "",
            "system_with_context": conv.system_with_context(),
            "prompt": conv.prompt,
            "messages": conv.to_dict()["messages"],
        }

    def build_request(self, conv: Conversation) -> dict[str, Any]:
        variables = self.variables(conv)
        template = self.config.body_template
        if template is None:
            template = {"system": "{{ system_with_context }}", "messages": "{{ messages }}"}
        if self.config.method == "GET":
            body = _render_value(template, variables)
            if not isinstance(body, Mapping):
                raise ConfigError(
                    "GET 요청의 body_template은 매핑이어야 합니다",
                    "body_template must be a mapping for GET requests",
                )
            return {
                "params": {
                    k: v if isinstance(v, str) else json.dumps(v, ensure_ascii=False)
                    for k, v in body.items()
                }
            }
        if isinstance(template, str):
            return {
                "content": _render(template, variables).encode(),
                "headers": {"Content-Type": "application/json"},
            }
        return {"json": _render_value(template, variables)}

    async def send(self, conversation: Conversation) -> Response:
        resp, latency = await request(
            self._client, self.config.method, self.config.url, **self.build_request(conversation)
        )
        data = json_body(resp)
        value = extract_path(data, self.config.response_path)
        text = value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)
        return Response(text=text, raw=data, latency_ms=latency)

    def identity(self) -> Mapping[str, Any]:
        c = self.config
        return {
            "type": c.type,
            "url": c.url,
            "method": c.method,
            "body_template": c.body_template,
            "response_path": c.response_path,
            "version": c.version,
        }

    async def aclose(self) -> None:
        await self._client.aclose()
