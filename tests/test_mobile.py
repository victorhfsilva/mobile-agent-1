from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from pentest_agent.agent.engine import AgentEngine
from pentest_agent.agent.tools import ToolContext, ToolRegistry
from pentest_agent.agent.knowledge import KnowledgeBase
from pentest_agent.agent.findings import FindingsStore
from pentest_agent.config import load_config
from pentest_agent.errors import ScopeError, TargetError
from pentest_agent.mobile import ApkTarget, MobileScope
from pentest_agent.types import AssistantTurn, ToolCall


def make_apk(tmp_path: Path, name: str = "app.apk") -> Path:
    path = tmp_path / name
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("AndroidManifest.xml", b"\x03\x00\x08\x00binary-manifest")
        archive.writestr("classes.dex", b"dex\n035\x00SECRET_API_KEY=sk-live-abc123\nhttp://api.exemplo.com/v1\n")
        archive.writestr("assets/config.json", '{"api":"https://api.exemplo.com","firebase":"AIzaSyFakeKey"}')
        archive.writestr("lib/arm64-v8a/libnative.so", b"\x7fELF\x02\x01\x01\x00fake-native")
        archive.writestr("META-INF/CERT.RSA", b"fake-signature")
        archive.writestr("resources.arsc", b"fake-resources")
    return path


def test_apk_target_valida_e_calcula_hash(tmp_path):
    path = make_apk(tmp_path)
    target = ApkTarget.parse(str(path))
    assert target.is_apk
    assert target.path == path.resolve()
    assert target.size == path.stat().st_size
    assert len(target.sha256) == 64
    assert target.host == "app"


def test_apk_target_rejeita_invalido(tmp_path):
    with pytest.raises(TargetError):
        ApkTarget.parse("")
    with pytest.raises(TargetError):
        ApkTarget.parse(str(tmp_path / "nao-existe.apk"))
    txt = tmp_path / "arquivo.txt"
    txt.write_text("x")
    with pytest.raises(TargetError):
        ApkTarget.parse(str(txt))


def test_mobile_scope_rede_opt_in(tmp_path):
    target = ApkTarget.parse(str(make_apk(tmp_path)))
    scope = MobileScope(target=target)
    assert not scope.network_enabled
    with pytest.raises(ScopeError):
        scope.check_url("https://api.exemplo.com/v1")
    scope.check_command("unzip -l app.apk")
    with pytest.raises(ScopeError):
        scope.check_command("curl https://api.exemplo.com/v1")

    with_hosts = MobileScope(target=target, extra_hosts=["api.exemplo.com"])
    with_hosts.check_url("https://api.exemplo.com/v1")
    with_hosts.check_command("curl https://api.exemplo.com/v1")
    with pytest.raises(ScopeError):
        with_hosts.check_url("https://outro.com/")


def make_registry(tmp_path: Path, apk: Path) -> tuple[ToolContext, ToolRegistry]:
    work = tmp_path / "run"
    work.mkdir()
    ctx = ToolContext(
        scope=MobileScope(target=ApkTarget.parse(str(apk))),
        work_dir=work,
        knowledge=KnowledgeBase().load(),
        findings=FindingsStore(work),
        config={},
        apk_path=apk,
        network_enabled=False,
        request_delay=0.0,
        request_jitter=0.0,
    )
    return ctx, ToolRegistry(ctx)


def run(registry: ToolRegistry, name: str, **arguments):
    return registry.execute(ToolCall(id="call_1", name=name, arguments=arguments))


def test_ferramentas_apk(tmp_path):
    apk = make_apk(tmp_path)
    ctx, registry = make_registry(tmp_path, apk)
    names = set(registry.names())
    assert {"apk_info", "extract_apk", "apk_search"} <= names
    assert "http_request" not in names  # sem rede autorizada

    info = run(registry, "apk_info")
    assert not info.is_error
    assert "classes.dex" in info.content
    assert "arm64-v8a" in info.content

    extracted = run(registry, "extract_apk")
    assert not extracted.is_error
    assert (ctx.work_dir / "apk_extracted" / "classes.dex").is_file()

    found = run(registry, "apk_search", query="SECRET_API_KEY")
    assert not found.is_error
    assert "classes.dex" in found.content
    assert "sk-live-abc123" in found.content

    regex = run(registry, "apk_search", query=r"AIza[0-9A-Za-z]+", regex=True)
    assert "assets/config.json" in regex.content


def test_extract_apk_bloqueia_path_traversal(tmp_path):
    bad = tmp_path / "bad.apk"
    with zipfile.ZipFile(bad, "w") as archive:
        archive.writestr("../fora.txt", "x")
        archive.writestr("ok.txt", "ok")
    ctx, registry = make_registry(tmp_path, bad)
    result = run(registry, "extract_apk")
    assert not result.is_error
    assert "insegura" in result.content
    assert not (ctx.work_dir.parent / "fora.txt").exists()
    assert (ctx.work_dir / "apk_extracted" / "ok.txt").is_file()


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


def turn(*calls: ToolCall, text: str = "") -> AssistantTurn:
    return AssistantTurn(text=text, tool_calls=list(calls))


def test_engine_modo_apk(tmp_path):
    apk = make_apk(tmp_path)
    target = ApkTarget.parse(str(apk))
    provider = FakeProvider(
        [
            turn(ToolCall(id="c1", name="apk_info", arguments={})),
            turn(
                ToolCall(
                    id="c2",
                    name="record_finding",
                    arguments={
                        "title": "Credencial hardcoded no DEX",
                        "severity": "high",
                        "description": "Chave de API embutida em classes.dex.",
                        "evidence": "classes.dex: SECRET_API_KEY=sk-live-abc123",
                        "endpoint": "classes.dex",
                        "confidence": "high",
                    },
                )
            ),
            turn(ToolCall(id="c3", name="finish", arguments={"summary": "Análise concluída.", "status": "completed"})),
        ]
    )
    cfg = load_config(cli_overrides={"max_iterations": 5}, env={})
    engine = AgentEngine(config=cfg, provider=provider, target=target, run_dir=tmp_path / "run")
    try:
        result = engine.run()
    finally:
        engine.close()

    assert result.status == "completed"
    assert result.findings == 1
    assert (result.run_dir / "target.apk").is_file()
    assert target.sha256 in provider.calls[0]["system"]
    assert "APK" in provider.calls[0]["system"]
    report = result.report_path.read_text(encoding="utf-8")
    assert "aplicativo móvel" in report
    assert target.sha256 in report
    meta = json.loads((result.run_dir / "run.json").read_text(encoding="utf-8"))
    assert meta["target_kind"] == "apk"
    assert meta["artifact"]["sha256"] == target.sha256


def test_cli_dry_run_com_apk(tmp_path, monkeypatch, capsys):
    from pentest_agent.cli import main

    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    for name in (
        "PENTEST_AGENT_CONFIG",
        "PENTEST_AGENT_PROVIDER",
        "PENTEST_AGENT_MODEL",
        "PENTEST_AGENT_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    apk = make_apk(tmp_path)
    code = main([str(apk), "--dry-run", "--yes", "--provider", "openai", "--model", "gpt-4.1"])
    assert code == 0
    out = capsys.readouterr().out
    assert "Alvo normalizado" in out
    assert '"kind": "apk"' in out
    assert ApkTarget.parse(str(apk)).sha256 in out
