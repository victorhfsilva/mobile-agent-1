from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from pentest_agent.agent.engine import AgentEngine
from pentest_agent.config import load_config
from pentest_agent.errors import UsageError
from pentest_agent.mcp import DEFAULT_SERVERS, McpManager, McpStdioClient
from pentest_agent.mobile import ApkTarget
from pentest_agent.types import AssistantTurn, ToolCall

FAKE = Path(__file__).resolve().parent / "fake_mcp_server.py"


def fake_server_spec(**overrides) -> dict:
    spec = {
        "command": sys.executable,
        "args": [str(FAKE)],
        "enabled": True,
        "timeout": 30,
        "startup_timeout": 30,
        "include": [],
        "exclude": ["delete_*"],
    }
    spec.update(overrides)
    return spec


def test_client_handshake_e_chamada():
    client = McpStdioClient("fake", command=sys.executable, args=[str(FAKE)])
    try:
        client.start()
        assert client.server_info["name"] == "fake-mcp"
        tools = client.list_tools()
        assert {tool.name for tool in tools} == {
            "inspect_android_package",
            "search_android_classes",
            "delete_everything",
        }
        text = client.call_tool("inspect_android_package", {"path": "/tmp/app.apk"})
        assert "com.exemplo.app" in text
    finally:
        client.close()


def test_manager_filtra_include_exclude():
    manager = McpManager({"fake": fake_server_spec()})
    try:
        tools = manager.start()
        names = {tool.exposed_name for tool in tools}
        assert "fake_inspect_android_package" in names
        assert "fake_search_android_classes" in names
        assert "fake_delete_everything" not in names
        assert manager.warnings == []
    finally:
        manager.close()


def test_manager_falha_nao_derruba_quando_opcional():
    manager = McpManager(
        {"quebrado": {"command": "/nao/existe", "args": [], "enabled": True}}
    )
    try:
        tools = manager.start()
        assert tools == []
        assert manager.warnings and "indisponível" in manager.warnings[0]
    finally:
        manager.close()


def test_manager_falha_obrigatoria():
    manager = McpManager(
        {
            "quebrado": {
                "command": "/nao/existe",
                "args": [],
                "enabled": True,
                "required": True,
            }
        }
    )
    with pytest.raises(Exception):
        manager.start()


def make_apk(tmp_path: Path) -> Path:
    import zipfile

    path = tmp_path / "app.apk"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("AndroidManifest.xml", b"manifest")
        archive.writestr("classes.dex", b"dex\n035\x00")
    return path


class FakeProvider:
    name = "fake"
    model = "fake-model"
    base_url = "http://fake/v1"

    def __init__(self, turns):
        self.turns = list(turns)
        self.calls = []
        self.request_count = 0

    def chat(self, *, system, messages, tools):
        self.request_count += 1
        self.calls.append({"system": system, "messages": list(messages), "tools": list(tools)})
        return self.turns.pop(0) if self.turns else AssistantTurn(text="Fim.")


def test_engine_registra_ferramentas_mcp(tmp_path):
    apk = make_apk(tmp_path)
    provider = FakeProvider(
        [
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCall(
                        id="c1",
                        name="fake_inspect_android_package",
                        arguments={"path": str(apk)},
                    )
                ],
            ),
            AssistantTurn(
                text="",
                tool_calls=[
                    ToolCall(
                        id="c2",
                        name="finish",
                        arguments={"summary": "ok", "status": "completed"},
                    )
                ],
            ),
        ]
    )
    cfg = load_config(
        cli_overrides={
            "mcp_servers": {"fake": fake_server_spec()},
            "max_iterations": 4,
        },
        env={},
    )
    engine = AgentEngine(
        config=cfg,
        provider=provider,
        target=ApkTarget.parse(str(apk)),
        run_dir=tmp_path / "run",
    )
    try:
        result = engine.run()
        assert "fake_inspect_android_package" in engine.tools.names()
        assert "fake_delete_everything" not in engine.tools.names()
        # O prompt de sistema anuncia as ferramentas MCP.
        assert "Ferramentas MCP" in provider.calls[0]["system"]
        assert "fake_inspect_android_package" in provider.calls[0]["system"]
        # O resultado da ferramenta MCP aparece no transcript.
        transcript = (result.run_dir / "transcript.jsonl").read_text(encoding="utf-8")
        assert "com.exemplo.app" in transcript
        meta = json.loads((result.run_dir / "run.json").read_text(encoding="utf-8"))
        assert meta["mcp"]["servers"] == ["fake"]
        assert "fake_inspect_android_package" in meta["mcp"]["tools"]
    finally:
        engine.close()
    assert result.status == "completed"


def test_cli_mcp_desconhecido(tmp_path, monkeypatch, capsys):
    from pentest_agent.cli import main

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    apk = make_apk(tmp_path)
    code = main([str(apk), "--mcp", "nao-existe", "--yes", "--dry-run"])
    assert code == 2
    assert "desconhecido" in capsys.readouterr().err


def test_config_preset_rea():
    assert DEFAULT_SERVERS["rea"]["enabled"] is False
    assert DEFAULT_SERVERS["rea"]["command"] == "npx"
    assert "android" in DEFAULT_SERVERS["rea"]["env"]["REA_MCP_TOOL_FAMILIES"]
