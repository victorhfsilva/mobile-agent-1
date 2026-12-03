"""Pasta de trabalho persistente: entrada de contexto + saída cumulativa."""

from __future__ import annotations

import json
from pathlib import Path

from pentest_agent.agent.engine import AgentEngine
from pentest_agent.config import load_config
from pentest_agent.scope import Target
from pentest_agent.types import AssistantTurn, ToolCall


class FakeProvider:
    name = "fake"
    model = "fake-model"
    base_url = "http://fake/v1"

    def __init__(self, turns: list[object]) -> None:
        self.turns = list(turns)
        self.request_count = 0
        self.calls: list[dict] = []

    def chat(self, *, system, messages, tools):
        self.request_count += 1
        self.calls.append({"system": system, "messages": list(messages), "tools": list(tools)})
        turn = self.turns.pop(0) if self.turns else AssistantTurn(text="Fim.")
        if isinstance(turn, Exception):
            raise turn
        return turn


def turn(*calls: ToolCall, text: str = "") -> AssistantTurn:
    return AssistantTurn(text=text, tool_calls=list(calls))


def finding_call(call_id: str, title: str, severity: str, evidence: str) -> ToolCall:
    return ToolCall(
        id=call_id,
        name="record_finding",
        arguments={
            "title": title,
            "severity": severity,
            "description": f"Achado: {title}.",
            "evidence": evidence,
            "confidence": "high",
        },
    )


def run_engine(workspace: Path, provider: FakeProvider, target_url: str) -> AgentEngine:
    cfg = load_config(cli_overrides={"workspace_dir": str(workspace)}, env={})
    engine = AgentEngine(config=cfg, provider=provider, target=Target.parse(target_url))
    try:
        engine.run()
    finally:
        engine.close()
    return engine


def test_workspace_e_entrada_e_saida_cumulativa(tmp_path, mock_target):
    workspace = tmp_path / "engajamento"

    first = FakeProvider(
        [
            turn(finding_call("c1", "IDOR em /user", "high", "GET /user/1 -> 200 dados alheios")),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
        ]
    )
    engine1 = run_engine(workspace, first, mock_target.base_url)

    assert engine1.run_dir == workspace.resolve()
    data = json.loads((workspace / "findings.json").read_text(encoding="utf-8"))
    assert data["counts"]["high"] == 1
    assert data["findings"][0]["id"] == "F-001"
    assert (workspace / "report.md").is_file()

    # A segunda execução lê o contexto anterior e complementa os achados.
    second = FakeProvider(
        [
            turn(finding_call("c1", "XSS refletido em /busca", "medium", "GET /busca?q=<script>")),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
        ]
    )
    engine2 = run_engine(workspace, second, mock_target.base_url)

    data = json.loads((workspace / "findings.json").read_text(encoding="utf-8"))
    titles = {item["title"] for item in data["findings"]}
    assert titles == {"IDOR em /user", "XSS refletido em /busca"}
    assert {item["id"] for item in data["findings"]} == {"F-001", "F-002"}

    report = (workspace / "report.md").read_text(encoding="utf-8")
    assert "IDOR em /user" in report
    assert "XSS refletido em /busca" in report

    # O histórico de execuções e o contexto da aplicação foram preservados.
    runs = (workspace / "runs.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(runs) == 2
    context_paths = {doc.rel_path for doc in engine2.knowledge.context_docs}
    assert "report.md" in context_paths
    assert "findings.json" in context_paths
    assert engine2.knowledge.workspace_dir == workspace.resolve()


def test_workspace_mescla_achado_repetido_sem_duplicar(tmp_path, mock_target):
    workspace = tmp_path / "engajamento"
    title = "IDOR em /user"
    first = FakeProvider(
        [
            turn(finding_call("c1", title, "high", "primeira evidencia")),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
        ]
    )
    run_engine(workspace, first, mock_target.base_url)

    second = FakeProvider(
        [
            turn(finding_call("c1", title, "high", "segunda evidencia")),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
        ]
    )
    run_engine(workspace, second, mock_target.base_url)

    data = json.loads((workspace / "findings.json").read_text(encoding="utf-8"))
    assert len(data["findings"]) == 1
    evidence = data["findings"][0]["evidence"]
    assert "primeira evidencia" in evidence
    assert "segunda evidencia" in evidence


def test_workspace_config_por_ambiente(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = load_config(env={"PENTEST_AGENT_WORKSPACE_DIR": "./caso"})
    assert cfg.workspace_dir == (tmp_path / "caso").resolve()


def test_workspace_indexa_saidas_de_ferramentas(tmp_path):
    from pentest_agent.agent.knowledge import KnowledgeBase

    workspace = tmp_path / "engajamento"
    workspace.mkdir()
    (workspace / "nmap.xml").write_text(
        '<?xml version="1.0"?>\n<nmaprun><host><port portid="443"/></host></nmaprun>',
        encoding="utf-8",
    )
    (workspace / "nuclei.jsonl").write_text(
        '{"template-id":"cve-2021-1","matched-at":"https://app/x"}\n', encoding="utf-8"
    )
    (workspace / "ffuf.csv").write_text("url,status\nhttps://app/admin,200\n", encoding="utf-8")
    (workspace / "httpx.txt").write_text("https://app [200] nginx\n", encoding="utf-8")
    (workspace / "shot.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    (workspace / "report.md").write_text("# Relatório\nIDOR confirmado.\n", encoding="utf-8")

    kb = KnowledgeBase(workspace_dir=workspace).load()
    paths = {doc.rel_path for doc in kb.context_docs}
    assert {"nmap.xml", "nuclei.jsonl", "ffuf.csv", "httpx.txt", "report.md"} <= paths
    assert "shot.png" not in paths

    by_path = {doc.rel_path: doc for doc in kb.context_docs}
    # Saídas de máquina usam o nome do arquivo como título.
    assert by_path["nmap.xml"].title == "nmap"
    assert by_path["nuclei.jsonl"].title == "nuclei"

    # A busca alcança o conteúdo das saídas de ferramentas.
    hits = kb.search("nmaprun portid")
    assert any(hit.doc.rel_path == "nmap.xml" for hit in hits)
