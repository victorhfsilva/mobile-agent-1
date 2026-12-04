from __future__ import annotations

import os
from pathlib import Path

import pytest

from pentest_agent.config import (
    DEFAULTS,
    dump_config,
    find_config_file,
    load_config,
    write_example_config,
)
from pentest_agent.errors import ConfigError


def test_defaults_sem_arquivo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = load_config(env={})
    assert cfg.get("provider") == DEFAULTS["provider"]
    assert cfg.get("max_iterations") == 160
    assert cfg.path is None


def test_arquivo_yaml_sobrescreve_padroes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "pentest-agent.yaml"
    config.write_text(
        "provider: verboo\nmodel: qwen3.8-27b\nmax_iterations: 7\nskills_dir: ./sk\n",
        encoding="utf-8",
    )
    cfg = load_config(env={})
    assert cfg.path == config
    assert cfg.get("provider") == "verboo"
    assert cfg.get("max_iterations") == 7
    assert cfg.skills_dir == (tmp_path / "sk").resolve()


def test_cli_vence_arquivo_e_ambiente(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pentest-agent.yaml").write_text("provider: openai\nmodel: do-arquivo\n", encoding="utf-8")
    cfg = load_config(
        cli_overrides={"model": "da-cli"},
        env={"PENTEST_AGENT_MODEL": "do-ambiente", "PENTEST_AGENT_PROVIDER": "deepseek"},
    )
    assert cfg.get("provider") == "deepseek"
    assert cfg.get("model") == "da-cli"


def test_env_converte_tipos(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = load_config(
        env={
            "PENTEST_AGENT_MAX_ITERATIONS": "12",
            "PENTEST_AGENT_SHELL_ENABLED": "false",
            "PENTEST_AGENT_ALLOW_OUT_OF_SCOPE": "sim",
        }
    )
    assert cfg.get("max_iterations") == 12
    assert cfg.get("shell_enabled") is False
    assert cfg.get("allow_out_of_scope") is True


def test_valor_invalido_falha(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pentest-agent.yaml").write_text("max_iterations: zero\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(env={})


def test_config_explicito_inexistente_falha(tmp_path):
    with pytest.raises(ConfigError):
        load_config(path=str(tmp_path / "nao-existe.yaml"), env={})


def test_yaml_invalido_falha(tmp_path):
    bad = tmp_path / "bad.yaml"
    bad.write_text("provider: [\n", encoding="utf-8")
    with pytest.raises(ConfigError):
        load_config(path=str(bad), env={})


def test_redacao_de_segredo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = load_config(cli_overrides={"api_key": "sk-super-secreta-123456"}, env={})
    dumped = dump_config(cfg)
    assert "sk-super-secreta-123456" not in dumped
    assert "sk-s" in dumped


def test_example_config_e_carregavel(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    path = write_example_config(tmp_path / "exemplo.yaml")
    cfg = load_config(path=str(path), env={})
    assert cfg.get("provider") == "verboo"
    assert Path(cfg.get("skills_dir")).name == "skills"
    with pytest.raises(ConfigError):
        write_example_config(path)


def test_descoberta_em_diretorio_pai_nao_ocorre(tmp_path, monkeypatch):
    """A descoberta é local ao cwd e ao home, não sobe a árvore."""

    sub = tmp_path / "a" / "b"
    sub.mkdir(parents=True)
    (tmp_path / "pentest-agent.yaml").write_text("provider: groq\n", encoding="utf-8")
    monkeypatch.chdir(sub)
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    assert find_config_file() is None


def test_paths_com_til_expandem(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    cfg = load_config(cli_overrides={"skills_dir": "~/skills"}, env={})
    assert cfg.skills_dir == (tmp_path / "skills").resolve()
