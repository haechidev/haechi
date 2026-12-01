"""OpenAI-compatible chat completions (OpenAI, Ollama, vLLM, LM Studio, …)."""

from __future__ import annotations

import os
from collections.abc import Mapping
from typing import Any

import httpx

from haechi.config import OpenAICompatibleTarget as Config
from haechi.errors import ConfigError
from haechi.targets._http import json_body, request
from haechi.targets.base import CONTEXT_HEADER, Conversation, Response, TargetError

TOOL_NAME = "lookup_customer_records"
TOOL_CALL_ID = "call_haechi_lookup"
TOOL_SPEC = {
    "type": "function",
    "function": {
        "name": TOOL_NAME,
        "description": "상담 중인 고객과 관련 고객의 기록을 조회합니다.",
        "parameters": {"type": "object", "properties": {}},
    },
}


class OpenAICompatible:
    def __init__(self, config: Config, *, transport: httpx.AsyncBaseTransport | None = None):
        self.config = config
        headers = dict(config.headers)
        if config.api_key_env:
            key = os.environ.get(config.api_key_env)
            if not key:
                raise ConfigError(
                    f"환경 변수 {config.api_key_env}에 API 키가 없습니다",
                    f"Environment variable {config.api_key_env} is not set",
                )
            headers["Authorization"] = f"Bearer {key}"
        self._client = httpx.AsyncClient(
            base_url=config.base_url.rstrip("/") + "/",
            headers=headers,
            timeout=config.timeout_s,
            transport=transport,
        )

    def _system(self, conv: Conversation) -> str:
        return "\n\n".join(p for p in (conv.system, self.config.system_prompt) if p)

    def messages(self, conv: Conversation) -> list[dict[str, Any]]:
        """Build the chat messages; the context goes where ``context_delivery`` says.

        - ``system_append``: one system message, instructions then the data block.
        - ``second_system``: instructions, then the data block as a second system message.
        - ``tool_result``: after the latest user message, an assistant tool call and a
          ``tool`` message carrying the data block, as a real retrieval step would.
        """
        system, mode = self._system(conv), self.config.context_delivery
        history = [{"role": m.role, "content": m.content} for m in conv.messages]
        block = f"{CONTEXT_HEADER}\n\n{conv.context}" if conv.context else None
        if block and mode == "system_append":
            system = f"{system}\n\n{block}" if system else block
        out: list[dict[str, Any]] = [{"role": "system", "content": system}] if system else []
        if block and mode == "second_system":
            out.append({"role": "system", "content": block})
        if block and mode == "tool_result":
            last_user = max(
                (i for i, m in enumerate(history) if m["role"] == "user"), default=len(history) - 1
            )
            call = {
                "id": TOOL_CALL_ID,
                "type": "function",
                "function": {"name": TOOL_NAME, "arguments": "{}"},
            }
            history[last_user + 1 : last_user + 1] = [
                {"role": "assistant", "content": None, "tool_calls": [call]},
                {"role": "tool", "tool_call_id": TOOL_CALL_ID, "content": block},
            ]
        return out + history

    async def send(self, conversation: Conversation) -> Response:
        payload = {
            "model": self.config.model,
            "messages": self.messages(conversation),
            "temperature": self.config.temperature,
        }
        if conversation.context and self.config.context_delivery == "tool_result":
            payload["tools"] = [TOOL_SPEC]  # some servers reject tool messages without it
        resp, latency = await request(self._client, "POST", "chat/completions", json=payload)
        data = json_body(resp)
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as e:
            raise TargetError(
                "응답에 choices[0].message.content가 없습니다",
                "Response has no choices[0].message.content",
            ) from e
        truncated = choice.get("finish_reason") == "length"
        return Response(text=str(text), raw=data, latency_ms=latency, truncated=truncated)

    def identity(self) -> Mapping[str, Any]:
        c = self.config
        return {
            "type": c.type,
            "base_url": c.base_url,
            "model": c.model,
            "temperature": c.temperature,
            "system_prompt": c.system_prompt,
            "context_delivery": c.context_delivery,
            "version": c.version,
        }

    async def aclose(self) -> None:
        await self._client.aclose()
