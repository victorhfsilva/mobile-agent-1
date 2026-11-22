from __future__ import annotations

import json
from pathlib import Path

import pytest

from pentest_agent.agent.engine import AgentEngine
from pentest_agent.config import load_config
from pentest_agent.errors import ProviderError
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


def make_engine(tmp_path: Path, provider, target_url: str, **overrides) -> AgentEngine:
    cfg = load_config(cli_overrides=overrides, env={})
    return AgentEngine(
        config=cfg,
        provider=provider,
        target=Target.parse(target_url),
        run_dir=tmp_path / "run",
    )


def turn(*calls: ToolCall, text: str = "") -> AssistantTurn:
    return AssistantTurn(text=text, tool_calls=list(calls))


# ----------------------------------------------------------------------
def test_fluxo_completo_gera_relatorio(tmp_path, mock_target):
    provider = FakeProvider(
        [
            turn(ToolCall(id="c1", name="http_request", arguments={"url": f"{mock_target.base_url}/user"})),
            turn(
                ToolCall(
                    id="c2",
                    name="record_finding",
                    arguments={
                        "title": "Exposição de dados de usuário",
                        "severity": "high",
                        "description": "/user devolve e-mail sem autenticação.",
                        "evidence": f"GET {mock_target.base_url}/user -> 200 {{\"email\":\"vazou@exemplo.com\"}}",
                        "endpoint": f"{mock_target.base_url}/user",
                        "method": "GET",
                        "confidence": "high",
                        "remediation": "Exigir autenticação e autorização.",
                    },
                )
            ),
            turn(
                ToolCall(
                    id="c3",
                    name="finish",
                    arguments={
                        "summary": "Endpoint /user expõe dados sem autenticação.",
                        "status": "completed",
                        "next_steps": ["Corrigir autorização"],
                    },
                )
            ),
        ]
    )
    engine = make_engine(tmp_path, provider, mock_target.base_url, max_iterations=6)
    try:
        result = engine.run()
    finally:
        engine.close()

    assert result.status == "completed"
    assert result.exit_code == 0
    assert result.findings == 1
    assert result.iterations == 3
    assert result.report_path is not None and result.report_path.is_file()

    report = result.report_path.read_text(encoding="utf-8")
    assert "Exposição de dados de usuário" in report
    assert "vazou@exemplo.com" in report
    assert "Sumário executivo" in report
    assert "Corrigir autorização" in report

    findings = json.loads((result.run_dir / "findings.json").read_text(encoding="utf-8"))
    assert findings["counts"]["high"] == 1
    assert findings["findings"][0]["id"] == "F-001"

    lines = [json.loads(line) for line in (result.run_dir / "transcript.jsonl").read_text().splitlines()]
    assert any(item["type"] == "tool_result" and item["tool"] == "http_request" for item in lines)
    assert lines[-1]["type"] == "end"

    meta = json.loads((result.run_dir / "run.json").read_text(encoding="utf-8"))
    assert meta["status"] == "completed"
    assert meta["provider"] == "fake"
    assert meta["tool_calls"] == 3

    # O prompt de sistema precisa conter alvo e escopo.
    assert mock_target.base_url in provider.calls[0]["system"]
    assert "Regras de engajamento" in provider.calls[0]["system"]


def test_limite_de_iteracoes(tmp_path):
    provider = FakeProvider([turn(ToolCall(id=f"c{i}", name="list_dir", arguments={"path": "."})) for i in range(10)])
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com", max_iterations=3, shell_enabled=False)
    try:
        result = engine.run()
    finally:
        engine.close()

    assert result.status == "partial"
    assert result.iterations == 3
    assert provider.request_count == 3
    assert "Limite" in result.summary
    assert result.report_path and result.report_path.is_file()


def test_falha_do_provedor_ainda_gera_relatorio(tmp_path):
    provider = FakeProvider([ProviderError("limite de requisições", status=429, retryable=True)])
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com")
    try:
        result = engine.run()
    finally:
        engine.close()

    assert result.status == "failed"
    assert result.exit_code == 3
    assert result.error is not None and "limite" in result.error
    assert result.report_path and result.report_path.is_file()
    report = result.report_path.read_text(encoding="utf-8")
    assert "Falha registrada" in report


def test_resposta_final_sem_ferramentas(tmp_path):
    provider = FakeProvider([AssistantTurn(text="Nada relevante encontrado.")])
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com")
    try:
        result = engine.run()
    finally:
        engine.close()

    assert result.status == "partial"
    assert "Nada relevante" in result.summary
    assert result.iterations == 1


def test_resposta_vazia_recebe_um_empurrao(tmp_path):
    provider = FakeProvider([AssistantTurn(text=""), AssistantTurn(text="Concluído sem achados.")])
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com")
    try:
        result = engine.run()
    finally:
        engine.close()

    assert provider.request_count == 2
    assert "Concluído sem achados" in result.summary


def test_escopo_bloqueado_aparece_no_relatorio(tmp_path):
    provider = FakeProvider(
        [
            turn(ToolCall(id="c1", name="http_request", arguments={"url": "https://outro.com/"})),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
        ]
    )
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com")
    try:
        result = engine.run()
    finally:
        engine.close()

    report = (result.run_dir / "report.md").read_text(encoding="utf-8")
    assert "outro.com" in report
    assert "bloqueadas pelo controle de escopo" in report


def test_contexto_compactado(tmp_path):
    provider = FakeProvider(
        [
            turn(ToolCall(id="c1", name="list_dir", arguments={"path": "."})),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
        ]
    )
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com", max_context_chars=10000)
    try:
        result = engine.run()
    finally:
        engine.close()
    assert result.status == "completed"

# ----------------------------------------------------------------------
# Foco, cobertura e passada de validação
# ----------------------------------------------------------------------
def _write_skill(root: Path, name: str, title: str, tags: str, body: str) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    path = root / name
    path.write_text(
        f"---\ntitle: {title}\ntags: [{tags}]\n---\n{body}\n",
        encoding="utf-8",
    )
    return path

def test_foco_injeta_secao_e_playbook(tmp_path):
    skills = tmp_path / "skills"
    _write_skill(skills, "idor.md", "Controle de acesso IDOR", "idor, bola", "MATRIZ-UNICA-DE-IDOR")

    provider = FakeProvider(
        [turn(ToolCall(id="c1", name="finish", arguments={"summary": "ok", "status": "completed"}))]
    )
    engine = make_engine(
        tmp_path,
        provider,
        "https://app.exemplo.com",
        skills_dir=str(skills),
        focus="idor",
        max_tool_calls=200,
    )
    try:
        engine.run()
        system = provider.calls[0]["system"]
        assert "FOCO DESTA EXECUÇÃO" in system
        assert "MATRIZ-UNICA-DE-IDOR" in system
        assert "Playbook do foco" in system
        # Orçamento da classe reduz o teto, nunca aumenta.
        assert engine.data["max_tool_calls"] == 60
    finally:
        engine.close()

def test_foco_sem_match_gera_aviso(tmp_path):
    skills = tmp_path / "skills"
    _write_skill(skills, "recon.md", "Reconhecimento", "recon", "Enumere hosts.")
    provider = FakeProvider(
        [turn(ToolCall(id="c1", name="finish", arguments={"summary": "ok", "status": "completed"}))]
    )
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com", skills_dir=str(skills), focus="ssrf")
    try:
        assert engine.focus.warnings
        engine.run()
        assert "FOCO DESTA EXECUÇÃO" in provider.calls[0]["system"]
    finally:
        engine.close()

def test_coverage_json_e_gravado(tmp_path):
    provider = FakeProvider(
        [
            turn(ToolCall(id="c1", name="record_coverage", arguments={"test": "troca-de-id", "result": "safe"})),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
        ]
    )
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com")
    try:
        result = engine.run()
    finally:
        engine.close()
    coverage = json.loads((result.run_dir / "coverage.json").read_text(encoding="utf-8"))
    assert coverage["counts"]["safe"] == 1
    assert coverage["items"][0]["test"] == "troca-de-id"
    meta = json.loads((result.run_dir / "run.json").read_text(encoding="utf-8"))
    assert meta["coverage"]["counts"]["safe"] == 1
    assert meta["focus"]["enabled"] is False
    report = result.report_path.read_text(encoding="utf-8")
    assert "Cobertura de testes" in report
    assert "troca-de-id" in report

def test_passada_de_validacao_rejeita_achado(tmp_path):
    verdict = json.dumps(
        {"findings": [{"id": "F-001", "verdict": "false_positive", "reason": "200 genérico"}]}
    )
    provider = FakeProvider(
        [
            turn(
                ToolCall(
                    id="c1",
                    name="record_finding",
                    arguments={
                        "title": "Falso positivo",
                        "severity": "high",
                        "description": "d",
                        "evidence": "GET /x -> 200",
                    },
                )
            ),
            turn(ToolCall(id="c2", name="finish", arguments={"summary": "ok", "status": "completed"})),
            AssistantTurn(text=verdict),
        ]
    )
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com", validation_pass=True)
    try:
        result = engine.run()
    finally:
        engine.close()

    assert result.findings == 0
    findings = json.loads((result.run_dir / "findings.json").read_text(encoding="utf-8"))
    assert findings["counts"]["high"] == 0
    assert findings["rejected"][0]["id"] == "F-001"
    meta = json.loads((result.run_dir / "run.json").read_text(encoding="utf-8"))
    assert meta["validation"]["rejected"] == ["F-001"]
    report = result.report_path.read_text(encoding="utf-8")
    assert "rejeitados na revisão" in report

def test_manifest_must_read_e_autoritativo(tmp_path):
    """must_read do manifesto limita o playbook; não anexa todo o foco."""

    skills = tmp_path / "skills"
    _write_skill(skills, "xss-a.md", "XSS A", "xss", "CONTEUDO-A")
    _write_skill(skills, "xss-b.md", "XSS B", "xss", "CONTEUDO-B")
    manifest = tmp_path / "xss.yaml"
    manifest.write_text(
        "class: xss\nmust_read: [xss-a.md]\n", encoding="utf-8"
    )

    provider = FakeProvider(
        [turn(ToolCall(id="c1", name="finish", arguments={"summary": "ok", "status": "completed"}))]
    )
    engine = make_engine(
        tmp_path,
        provider,
        "https://app.exemplo.com",
        skills_dir=str(skills),
        focus="xss",
        focus_manifest=str(manifest),
    )
    try:
        selected = [doc.rel_path for doc in engine._must_read_documents()]
        assert selected == ["xss-a.md"]
        assert "CONTEUDO-A" in engine.system_prompt
        assert "CONTEUDO-B" not in engine.system_prompt
    finally:
        engine.close()

def test_foco_sem_manifesto_injeta_todas_as_casadas(tmp_path):
    skills = tmp_path / "skills"
    _write_skill(skills, "xss-a.md", "XSS A", "xss", "CONTEUDO-A")
    _write_skill(skills, "xss-b.md", "XSS B", "xss", "CONTEUDO-B")
    provider = FakeProvider([turn(ToolCall(id="c1", name="finish", arguments={"summary": "ok", "status": "completed"}))])
    engine = make_engine(tmp_path, provider, "https://app.exemplo.com", skills_dir=str(skills), focus="xss")
    try:
        selected = sorted(doc.rel_path for doc in engine._must_read_documents())
        assert selected == ["xss-a.md", "xss-b.md"]
    finally:
        engine.close()
