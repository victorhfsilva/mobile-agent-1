from __future__ import annotations

from pathlib import Path

import pytest

from pentest_agent.agent.findings import FindingsStore
from pentest_agent.agent.knowledge import KnowledgeBase
from pentest_agent.agent.tools import ToolContext, ToolRegistry
from pentest_agent.scope import Scope, Target
from pentest_agent.types import ToolCall


def make_context(tmp_path: Path, target_url: str, **overrides) -> tuple[ToolContext, ToolRegistry]:
    work = tmp_path / "run"
    work.mkdir(parents=True, exist_ok=True)
    scope = Scope(Target.parse(target_url))
    kb = KnowledgeBase(
        skills_dir=overrides.pop("skills_dir", None),
        reports_dir=overrides.pop("reports_dir", None),
    ).load()
    findings = FindingsStore(work)
    ctx = ToolContext(
        scope=scope,
        work_dir=work,
        knowledge=kb,
        findings=findings,
        config={},
        request_delay=0.0,
        request_jitter=0.0,
        **overrides,
    )
    return ctx, ToolRegistry(ctx)


def run(registry: ToolRegistry, name: str, **arguments):
    return registry.execute(ToolCall(id="call_1", name=name, arguments=arguments))


# ----------------------------------------------------------------------
def test_http_request_no_escopo(tmp_path, mock_target):
    _, registry = make_context(tmp_path, mock_target.base_url)
    result = run(registry, "http_request", url=f"{mock_target.base_url}/user", method="GET")
    assert not result.is_error
    assert "HTTP 200" in result.content
    assert "vazou@exemplo.com" in result.content
    assert ("GET", "/user") in mock_target.hits


def test_http_request_fora_do_escopo(tmp_path, mock_target):
    _, registry = make_context(tmp_path, mock_target.base_url)
    result = run(registry, "http_request", url="https://exemplo.com/")
    assert result.is_error
    assert "BLOQUEADO PELO ESCOPO" in result.content


def test_redirecionamento_para_fora_bloqueado(tmp_path, mock_target):
    _, registry = make_context(tmp_path, mock_target.base_url)
    result = run(registry, "http_request", url=f"{mock_target.base_url}/redirect-out")
    assert result.is_error
    assert "example.com" in result.content
    assert ("GET", "/fora") not in mock_target.hits


def test_redirecionamento_interno_seguido(tmp_path, mock_target):
    _, registry = make_context(tmp_path, mock_target.base_url)
    result = run(registry, "http_request", url=f"{mock_target.base_url}/redirect-in")
    assert not result.is_error
    assert "HTTP 403" in result.content
    assert "Redirecionamentos seguidos" in result.content


def test_corpo_bruto_nao_e_rejsonado(tmp_path, mock_target):
    _, registry = make_context(tmp_path, mock_target.base_url)
    body = '{"nome": "teste", "n": 1}'
    result = run(registry, "http_request", url=f"{mock_target.base_url}/echo", method="POST", body=body)
    assert not result.is_error
    assert body in result.content


def test_headers_padrao_e_por_requisicao(tmp_path, mock_target):
    _, registry = make_context(
        tmp_path,
        mock_target.base_url,
        default_headers={"Authorization": "Bearer token-do-teste", "X-Ambiente": "lab"},
    )
    result = run(registry, "http_request", url=f"{mock_target.base_url}/headers")
    assert not result.is_error
    assert "token-do-teste" in result.content
    assert "lab" in result.content

    override = run(
        registry,
        "http_request",
        url=f"{mock_target.base_url}/headers",
        headers={"X-Ambiente": "outro"},
    )
    assert "outro" in override.content


def test_orcamento_de_requisicoes(tmp_path, mock_target):
    _, registry = make_context(tmp_path, mock_target.base_url, max_http_requests=1)
    assert not run(registry, "http_request", url=f"{mock_target.base_url}/").is_error
    second = run(registry, "http_request", url=f"{mock_target.base_url}/")
    assert second.is_error
    assert "Orçamento" in second.content


def test_shell_executa(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com")
    result = run(registry, "shell", command="echo ola-mundo")
    assert not result.is_error
    assert "ola-mundo" in result.content
    assert "[exit=0" in result.content


def test_shell_bloqueia_comando_destrutivo(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com")
    result = run(registry, "shell", command="rm -rf /")
    assert result.is_error
    assert "bloqueado" in result.content.lower()


def test_shell_bloqueia_host_fora_do_escopo(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com")
    result = run(registry, "shell", command="nmap -sV outro.com")
    assert result.is_error
    assert "escopo" in result.content.lower()


def test_shell_desabilitado(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com", shell_enabled=False)
    assert "shell" not in registry.names()
    result = run(registry, "shell", command="id")
    assert result.is_error
    assert "desconhecida" in result.content


def test_timeout_do_shell(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com")
    result = run(registry, "shell", command="sleep 5", timeout=1)
    assert "TIMEOUT" in result.content


def test_leitura_restringa_a_raiz(tmp_path):
    ctx, registry = make_context(tmp_path, "https://app.exemplo.com")
    (ctx.work_dir / "nota.txt").write_text("conteudo interno", encoding="utf-8")
    ok = run(registry, "read_file", path="nota.txt")
    assert "conteudo interno" in ok.content

    blocked = run(registry, "read_file", path="/etc/passwd")
    assert blocked.is_error
    assert "negado" in blocked.content.lower()


def test_escrita_nao_sai_do_diretorio(tmp_path):
    ctx, registry = make_context(tmp_path, "https://app.exemplo.com")
    ok = run(registry, "write_file", path="sub/arq.txt", content="dados")
    assert not ok.is_error
    assert (ctx.work_dir / "sub" / "arq.txt").read_text(encoding="utf-8") == "dados"

    blocked = run(registry, "write_file", path="../fora.txt", content="x")
    assert blocked.is_error
    assert not (ctx.work_dir.parent / "fora.txt").exists()


def test_list_dir(tmp_path):
    ctx, registry = make_context(tmp_path, "https://app.exemplo.com")
    (ctx.work_dir / "a.txt").write_text("x", encoding="utf-8")
    result = run(registry, "list_dir", path=".")
    assert "a.txt" in result.content


def test_busca_na_base_de_conhecimento(tmp_path):
    skills = tmp_path / "skills"
    skills.mkdir()
    (skills / "sqli.md").write_text(
        "---\ntitle: Teste de SQL Injection\ntags: [sqli, injecao]\n---\n"
        "Use payloads de UNION SELECT e compare o tempo de resposta para blind.",
        encoding="utf-8",
    )
    (skills / "xss.md").write_text("# XSS\nTeste reflexão de parâmetros.", encoding="utf-8")
    _, registry = make_context(tmp_path, "https://app.exemplo.com", skills_dir=skills)

    result = run(registry, "search_knowledge", query="sql injection union")
    assert "sqli.md" in result.content
    assert "UNION" in result.content

    doc = run(registry, "read_knowledge", path="sqli.md")
    assert "blind" in doc.content

    empty = run(registry, "search_knowledge", query="kubernetes")
    assert "Nenhum resultado" in empty.content


def test_findings_deduplica_e_escala_severidade(tmp_path):
    ctx, registry = make_context(tmp_path, "https://app.exemplo.com")
    args = dict(
        title="IDOR em /api/users",
        severity="medium",
        description="Acesso a dados de outro usuário.",
        evidence="GET /api/users/2 -> 200 com e-mail de outro usuário",
        endpoint="https://app.exemplo.com/api/users/2",
    )
    first = run(registry, "record_finding", **args)
    assert "registrado" in first.content
    second = run(registry, "record_finding", **dict(args, severity="high", evidence="Reproduzido 3x"))
    assert "atualizado" in second.content
    assert len(ctx.findings) == 1
    finding = ctx.findings.all()[0]
    assert finding["severity"] == "high"
    assert "Reproduzido 3x" in finding["evidence"]


def test_finding_exige_evidencia(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com")
    result = run(
        registry,
        "record_finding",
        title="X",
        severity="high",
        description="d",
        evidence="",
    )
    assert result.is_error
    assert "evidence" in result.content


def test_finish(tmp_path):
    ctx, registry = make_context(tmp_path, "https://app.exemplo.com")
    result = run(registry, "finish", summary="Terminei", status="completed", next_steps=["revisar"])
    assert not result.is_error
    assert ctx.finished is True
    assert ctx.finish_status == "completed"
    assert ctx.findings.next_steps == ["revisar"]


def test_ferramenta_desconhecida(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com")
    result = run(registry, "metasploit", target="x")
    assert result.is_error
    assert "desconhecida" in result.content


def test_argumentos_invalidos(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com")
    call = ToolCall(id="1", name="http_request", arguments={}, parse_error="JSON inválido")
    result = registry.execute(call)
    assert result.is_error
    assert "JSON" in result.content


def test_denylist_de_ferramentas(tmp_path):
    _, registry = make_context(tmp_path, "https://app.exemplo.com", denied_tools=["shell"])
    assert "shell" not in registry.names()
    assert "http_request" in registry.names()

# ----------------------------------------------------------------------
# Foco: verificação de evidência, controle e cobertura
# ----------------------------------------------------------------------
def make_focus(**overrides):
    from pentest_agent.agent.focus import Focus

    base = dict(
        enabled=True,
        vuln_class="idor",
        label="IDOR",
        differential=True,
        http_only=True,
        require_control=True,
    )
    base.update(overrides)
    return Focus(**base)

def test_evidencia_rejeitada_quando_nao_observada(tmp_path, mock_target):
    ctx, registry = make_context(
        tmp_path,
        mock_target.base_url,
        focus=make_focus(evidence_mode="reject", require_control=False),
    )
    result = run(
        registry,
        "record_finding",
        title="IDOR",
        severity="high",
        description="d",
        evidence="GET /api/invoices/999 -> 200 com dados de outro tenant (fabricado)",
    )
    assert result.is_error
    assert "não localizada" in result.content
    assert len(ctx.findings) == 0

def test_evidencia_rebaixada_quando_nao_observada(tmp_path, mock_target):
    ctx, registry = make_context(
        tmp_path,
        mock_target.base_url,
        focus=make_focus(evidence_mode="downgrade", require_control=False),
    )
    result = run(
        registry,
        "record_finding",
        title="IDOR",
        severity="high",
        description="d",
        evidence="GET /api/invoices/999 -> 200 com dados de outro tenant (fabricado)",
        confidence="high",
    )
    assert not result.is_error
    assert "rebaixada" in result.content
    assert ctx.findings.all()[0]["confidence"] == "low"

def test_evidencia_observada_passa(tmp_path, mock_target):
    ctx, registry = make_context(
        tmp_path,
        mock_target.base_url,
        focus=make_focus(evidence_mode="reject", require_control=False),
    )
    run(registry, "http_request", url=f"{mock_target.base_url}/user", method="GET")
    result = run(
        registry,
        "record_finding",
        title="Exposição",
        severity="high",
        description="d",
        evidence='{"id": 1, "email": "vazou@exemplo.com", "role": "user"}',
        confidence="high",
    )
    assert not result.is_error, result.content
    assert ctx.findings.all()[0]["confidence"] == "high"

def test_controle_obrigatorio_rebaixa_sem_controle(tmp_path, mock_target):
    ctx, registry = make_context(
        tmp_path,
        mock_target.base_url,
        focus=make_focus(evidence_mode="off", require_control=True),
    )
    result = run(
        registry,
        "record_finding",
        title="IDOR",
        severity="high",
        description="d",
        evidence="GET /api/invoices/2 -> 200 com fatura de outro usuário",
    )
    assert not result.is_error
    assert "sem controle" in result.content
    assert ctx.findings.all()[0]["confidence"] == "low"

def test_controle_preenchido_mantem_confianca(tmp_path, mock_target):
    ctx, registry = make_context(
        tmp_path,
        mock_target.base_url,
        focus=make_focus(evidence_mode="off", require_control=True),
    )
    result = run(
        registry,
        "record_finding",
        title="IDOR",
        severity="high",
        description="d",
        evidence="GET /api/invoices/2 -> 200 com fatura de outro usuário",
        control_evidence="GET /api/invoices/1 (própria conta) -> 200",
        confidence="high",
    )
    assert not result.is_error
    finding = ctx.findings.all()[0]
    assert finding["confidence"] == "high"
    assert finding["control_evidence"]

def test_record_coverage_e_finish_bloqueado(tmp_path):
    from pentest_agent.agent.coverage import CoverageLedger

    focus = make_focus(required_tests=[])
    from pentest_agent.agent.focus import RequiredTest

    focus.required_tests = [RequiredTest(id="troca-de-id", description="Trocar ID")]
    ctx, registry = make_context(
        tmp_path,
        "https://app.exemplo.com",
        coverage=CoverageLedger(tmp_path / "run"),
        focus=focus,
        enforce_coverage=True,
    )
    blocked = run(registry, "finish", summary="fim", status="completed")
    assert blocked.is_error
    assert "troca-de-id" in blocked.content

    run(registry, "record_coverage", test="troca-de-id", result="safe")
    ok = run(registry, "finish", summary="fim", status="completed")
    assert not ok.is_error
    assert ctx.finished is True

def test_finish_parcial_com_cobertura_aberta(tmp_path):
    from pentest_agent.agent.coverage import CoverageLedger
    from pentest_agent.agent.focus import RequiredTest

    focus = make_focus(required_tests=[RequiredTest(id="dois-usuarios", description="x")])
    ctx, registry = make_context(
        tmp_path,
        "https://app.exemplo.com",
        coverage=CoverageLedger(tmp_path / "run"),
        focus=focus,
        enforce_coverage=True,
    )
    result = run(registry, "finish", summary="fim", status="partial")
    assert not result.is_error
    assert ctx.finish_status == "partial"
    assert any("dois-usuarios" in step for step in ctx.findings.next_steps)
