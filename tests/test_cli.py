from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from pentest_agent.cli import main

ROOT = Path(__file__).resolve().parents[1]


def _isolate(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    for name in (
        "PENTEST_AGENT_CONFIG",
        "PENTEST_AGENT_PROVIDER",
        "PENTEST_AGENT_MODEL",
        "PENTEST_AGENT_API_KEY",
        "PENTEST_AGENT_SKILLS_DIR",
        "PENTEST_AGENT_REPORTS_DIR",
    ):
        monkeypatch.delenv(name, raising=False)


def test_providers_lista(capsys):
    assert main(["providers"]) == 0
    out = capsys.readouterr().out
    for name in ("anthropic", "verboo", "deepseek", "openai-like", "ollama"):
        assert name in out


def test_version(capsys):
    assert main(["version"]) == 0
    assert "pentest-agent" in capsys.readouterr().out


def test_dry_run_sem_chave(tmp_path, monkeypatch, capsys):
    _isolate(monkeypatch, tmp_path)
    code = main(["https://app.exemplo.com", "--dry-run", "--yes", "--provider", "openai", "--model", "gpt-4.1"])
    assert code == 0
    out = capsys.readouterr().out
    assert "Configuração resolvida" in out
    assert "app.exemplo.com" in out
    assert "gpt-4.1" in out


def test_alvo_invalido(tmp_path, monkeypatch, capsys):
    _isolate(monkeypatch, tmp_path)
    code = main(["ftp://app.exemplo.com", "--yes"])
    assert code == 4


def test_exige_confirmacao_sem_tty(tmp_path, monkeypatch, mock_llm):
    _isolate(monkeypatch, tmp_path)
    code = main(
        [
            "https://app.exemplo.com",
            "--provider", "openai-like",
            "--base-url", mock_llm.base_url,
            "--api-key", "k",
            "--model", "mock-model",
        ]
    )
    assert code == 2


def test_config_init_e_show(tmp_path, monkeypatch, capsys):
    _isolate(monkeypatch, tmp_path)
    assert main(["config", "init", str(tmp_path / "cfg.yaml")]) == 0
    capsys.readouterr()
    assert main(["config", "show", "--config", str(tmp_path / "cfg.yaml")]) == 0
    out = capsys.readouterr().out
    assert "verboo" in out


def test_knowledge_lista(tmp_path, monkeypatch, capsys):
    _isolate(monkeypatch, tmp_path)
    skills = tmp_path / "skills"
    skills.mkdir()
    (skills / "recon.md").write_text("# Reconhecimento\nEnumere subdomínios.", encoding="utf-8")
    assert main(["knowledge", "--skills-dir", str(skills)]) == 0
    out = capsys.readouterr().out
    assert "recon.md" in out
    assert "Total  : 1" in out or "Total  : 1 documento" in out


def test_fluxo_completo_via_cli(tmp_path, monkeypatch, capsys, mock_llm, mock_target):
    _isolate(monkeypatch, tmp_path)
    mock_llm.script = [
        {
            "tool_calls": [
                {
                    "id": "c1",
                    "type": "function",
                    "function": {
                        "name": "http_request",
                        "arguments": json.dumps({"url": f"{mock_target.base_url}/user", "method": "GET"}),
                    },
                }
            ]
        },
        {
            "tool_calls": [
                {
                    "id": "c2",
                    "type": "function",
                    "function": {
                        "name": "record_finding",
                        "arguments": json.dumps(
                            {
                                "title": "Dados de usuário sem autenticação",
                                "severity": "high",
                                "description": "O endpoint /user devolve e-mail sem exigir sessão.",
                                "evidence": f"GET {mock_target.base_url}/user -> 200 com e-mail",
                                "endpoint": f"{mock_target.base_url}/user",
                                "method": "GET",
                                "confidence": "high",
                            }
                        ),
                    },
                }
            ]
        },
        {
            "tool_calls": [
                {
                    "id": "c3",
                    "type": "function",
                    "function": {
                        "name": "finish",
                        "arguments": json.dumps(
                            {"summary": "Um achado de alta severidade.", "status": "completed"}
                        ),
                    },
                }
            ]
        },
    ]

    code = main(
        [
            mock_target.base_url,
            "--provider", "openai-like",
            "--base-url", mock_llm.base_url,
            "--api-key", "chave-de-teste",
            "--model", "mock-model",
            "--yes",
            "--no-shell",
            "--quiet",
            "--json",
            "--output-dir", str(tmp_path / "runs"),
        ]
    )
    captured = capsys.readouterr()
    assert code == 0, captured.err
    result = json.loads(captured.out)
    assert result["status"] == "completed"
    assert result["findings"] == 1
    assert Path(result["report"]).is_file()

    report = Path(result["report"]).read_text(encoding="utf-8")
    assert "Dados de usuário sem autenticação" in report
    assert "HTTP 200" in report or "e-mail" in report

    # O provedor recebeu o prompt de sistema com o alvo e as ferramentas.
    first_request = mock_llm.requests[0]
    assert first_request["messages"][0]["role"] == "system"
    assert mock_target.base_url in first_request["messages"][0]["content"]
    names = {tool["function"]["name"] for tool in first_request["tools"]}
    assert {"http_request", "read_file", "record_finding", "finish"} <= names
    assert "shell" not in names  # --no-shell

    # O alvo recebeu a requisição do agente.
    assert ("GET", "/user") in mock_target.hits


def test_binario_do_checkout():
    script = ROOT / "bin" / "pentest-agent"
    proc = subprocess.run([str(script), "version"], capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    assert "pentest-agent" in proc.stdout


def test_sem_argumentos_mostra_ajuda(capsys):
    code = main([])
    assert code == 2
    assert "usage" in capsys.readouterr().err.lower()


def test_max_iterations_via_cli(tmp_path, monkeypatch, capsys):
    _isolate(monkeypatch, tmp_path)
    code = main(["https://app.exemplo.com", "--dry-run", "--yes", "--max-iterations", "250"])
    assert code == 0
    assert "max_iterations: 250" in capsys.readouterr().out
