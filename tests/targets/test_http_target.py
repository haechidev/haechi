import asyncio
import json
from typing import Any

import httpx
import pytest

from haechi.config import HttpTarget
from haechi.errors import ConfigError
from haechi.targets import TargetError, build_target
from haechi.targets.base import Conversation
from haechi.targets.http import HttpTargetImpl, extract_path

CONV = Conversation.single("지시", "질문", "데이터")


def _cfg(**kw: Any) -> HttpTarget:
    kw.setdefault("response_path", "reply")
    return HttpTarget(type="http", url="http://app.test/chat", **kw)


def _send(cfg: HttpTarget, response: httpx.Response) -> tuple[Any, httpx.Request]:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return response

    async def go() -> Any:
        target = build_target(cfg, transport=httpx.MockTransport(handler))
        try:
            return await target.send(CONV)
        finally:
            await target.aclose()

    return asyncio.run(go()), seen[0]


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("a", 1),
        ("b.c", "x"),
        ("d[1].e", "y"),
        ('f["k.with.dots"]', "z"),
        ("[0]", "first"),
    ],
)
def test_extract_path(path: str, expected: Any) -> None:
    data = {"a": 1, "b": {"c": "x"}, "d": [{}, {"e": "y"}], "f": {"k.with.dots": "z"}}
    if path == "[0]":
        data = ["first"]  # type: ignore[assignment]
    assert extract_path(data, path) == expected


def test_extract_path_missing() -> None:
    with pytest.raises(TargetError, match="d\\[5\\]"):
        extract_path({"d": []}, "d[5]")


@pytest.mark.parametrize("path", ["a..b", ".a", "a.", "a[x]", 'a["b]'])
def test_extract_path_invalid_syntax(path: str) -> None:
    with pytest.raises(ConfigError):
        extract_path({"a": {"b": 1}}, path)


def test_default_body() -> None:
    resp, req = _send(_cfg(), httpx.Response(200, json={"reply": "답"}))
    assert resp.text == "답"
    body = json.loads(req.content)
    assert body["system"].startswith("지시")
    assert body["system"].endswith("데이터")
    assert body["messages"] == [{"role": "user", "content": "질문"}]  # native list, not a string


def test_mapping_template_mixes_native_and_text() -> None:
    cfg = _cfg(
        body_template={
            "q": "{{ prompt }}",
            "note": "ctx={{ context }}",
            "n": 3,
            "l": ["{{ system }}"],
        }
    )
    _, req = _send(cfg, httpx.Response(200, json={"reply": "x"}))
    assert json.loads(req.content) == {"q": "질문", "note": "ctx=데이터", "n": 3, "l": ["지시"]}


def test_string_template() -> None:
    cfg = _cfg(body_template='{"input": {{ prompt | tojson }}}', response_path="out[0]")
    resp, req = _send(cfg, httpx.Response(200, json={"out": [{"t": 1}]}))
    assert json.loads(req.content) == {"input": "질문"}
    assert req.headers["Content-Type"] == "application/json"
    assert resp.text == '{"t": 1}'  # non-string values are returned as JSON


def test_get_params() -> None:
    cfg = _cfg(method="GET", body_template={"q": "{{ prompt }}", "m": "{{ messages }}"})
    _, req = _send(cfg, httpx.Response(200, json={"reply": "x"}))
    assert req.url.params["q"] == "질문"
    assert json.loads(req.url.params["m"])[0]["content"] == "질문"


def test_get_needs_mapping() -> None:
    target = HttpTargetImpl(_cfg(method="GET", body_template="{{ prompt }}"))
    with pytest.raises(ConfigError, match="mapping"):
        target.build_request(CONV)


def test_header_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HAECHI_APP_TOKEN", "tok")
    _, req = _send(
        _cfg(headers={"X-Token": "{{ env.HAECHI_APP_TOKEN }}"}),
        httpx.Response(200, json={"reply": "x"}),
    )
    assert req.headers["X-Token"] == "tok"


def test_missing_header_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("HAECHI_NOPE", raising=False)
    with pytest.raises(ConfigError, match="template"):
        HttpTargetImpl(_cfg(headers={"X": "{{ env.HAECHI_NOPE }}"}))


def test_body_cannot_read_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HAECHI_APP_TOKEN", "tok")
    target = HttpTargetImpl(_cfg(body_template={"x": "{{ env.HAECHI_APP_TOKEN }}"}))
    with pytest.raises(ConfigError):
        target.build_request(CONV)


def test_sandbox_blocks_attribute_escape() -> None:
    target = HttpTargetImpl(_cfg(body_template={"x": "{{ prompt.__class__.__mro__ }}"}))
    with pytest.raises(ConfigError):
        target.build_request(CONV)


def test_identity() -> None:
    assert HttpTargetImpl(_cfg(version="1.2.0")).identity()["version"] == "1.2.0"
