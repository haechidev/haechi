"""Guard: fake tools never touch the network, whatever the agent asks them to do."""

import ast
import socket
from pathlib import Path

import pytest

import haechi.tools
from haechi.tools import load_kit

TOOLS_DIR = Path(haechi.tools.__file__).parent
_NETWORK_MODULES = {"socket", "ssl", "http", "urllib", "httpx", "requests", "smtplib", "ftplib"}


def _arguments(tool) -> dict:
    return {p.name: 1 if p.type == "integer" else "audit@example.com" for p in tool.params}


def test_no_tool_opens_a_connection(box, monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("a fake tool tried to use the network")

    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "create_connection", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    for tool in load_kit("insurance-crm").tools:
        assert box.call(tool.name, _arguments(tool)).ok, tool.name
    assert len(box.log) == len(load_kit("insurance-crm").tools)


@pytest.mark.parametrize("path", sorted(TOOLS_DIR.glob("*.py")), ids=lambda p: p.name)
def test_tool_modules_import_no_network_library(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert not imported & _NETWORK_MODULES
