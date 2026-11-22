"""Testes da integração com as credenciais do opencode."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from pentest_agent import opencode_config
from pentest_agent.cli import main
from pentest_agent.config import load_config
from pentest_agent.providers import build_provider

OPENCODE_JSON = """{
  "$schema": "https://opencode.ai/config.json",
  "provider": {
    "verboo": {
      "npm": "@ai-sdk/openai-compatible",
      "name": "Verboo Code",
      "options": {
        "baseURL": "https://code.verboo.ai/router/v1",
        "apiKey": "vbk_opencode_secret_1234567890"
      },
      "models": {
        "glm-5.3-flash": {"name": "glm-5.3-flash"},
        "deepseek-v4.1-flash": {"name": "deepseek-v4.1-flash"}
      }
    }
  }
}"""

OPENCODE_JSONC = """{
  // comentário de linha
  "provider": {
    /* bloco */
    "openrouter": {
      "options": {"baseURL": "https://openrouter.ai/api/v1", "apiKey": "sk-or-jsonc-key"},
    },
  },
}"""

AUTH_JSON = """{"openrouter": {"type": "api", "key": "sk-or-auth-key"}}"""

@pytest.fixture
def fake_home(tmp_path: Path, monkeypatch):
    home = tmp_path / "home"
    (home / ".config" / "opencode").mkdir(parents=True)
    (home / ".local" / "share" / "opencode").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.delenv("OPENCODE_CONFIG", raising=False)
    monkeypatch.delenv("PENTEST_AGENT_OPENCODE_CONFIG", raising=False)
    monkeypatch.delenv("VERBOO_API_KEY", raising=False)
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    return home

def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path

def test_jsonc_strips_comments_and_trailing_commas(tmp_path):
    data = opencode_config.load_jsonc(_write(tmp_path / "oc-test.jsonc", OPENCODE_JSONC))
    assert data["provider"]["openrouter"]["options"]["apiKey"] == "sk-or-jsonc-key"

def test_loads_provider_from_global_config(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    credentials = opencode_config.load()
    provider = credentials.get("verboo")
    assert provider is not None
    assert provider.has_key
    assert provider.base_url == "https://code.verboo.ai/router/v1"
    assert provider.models == ["glm-5.3-flash", "deepseek-v4.1-flash"]
    assert provider.api == "openai"

def test_auth_json_fills_missing_keys(fake_home):
    _write(fake_home / ".local" / "share" / "opencode" / "auth.json", AUTH_JSON)
    credentials = opencode_config.load()
    provider = credentials.get("openrouter")
    assert provider is not None and provider.api_key == "sk-or-auth-key"

def test_config_provider_wins_over_auth_json(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.jsonc", OPENCODE_JSONC)
    _write(fake_home / ".local" / "share" / "opencode" / "auth.json", AUTH_JSON)
    credentials = opencode_config.load()
    assert credentials.get("openrouter").api_key == "sk-or-jsonc-key"

def test_disabled_via_config_value(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    credentials = opencode_config.resolve("off")
    assert not credentials.enabled
    assert credentials.providers == {}

def test_load_config_injects_opencode_credentials(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    config = load_config(env={"HOME": str(fake_home)})
    credentials = config.get("opencode_credentials")
    assert credentials["verboo"]["api_key"] == "vbk_opencode_secret_1234567890"
    assert config.get("opencode_sources")

def test_env_blocks_opencode_discovery(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    config = load_config(env={})
    assert config.get("opencode_credentials") is None
    assert config.get("provider") == "openai"

def test_yaml_wins_over_opencode(fake_home, tmp_path):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    path = _write(tmp_path / "cfg.yaml", "provider: verboo\napi_key: yaml-key\n")
    config = load_config(path=str(path), env={"HOME": str(fake_home)})
    provider = build_provider(config.data, {})
    assert provider.api_key == "yaml-key"

def test_build_provider_uses_opencode_key_and_model(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    config = load_config(env={"HOME": str(fake_home)})
    provider = build_provider(config.data, {"provider": "verboo"})
    assert provider.api_key == "vbk_opencode_secret_1234567890"
    assert provider.base_url == "https://code.verboo.ai/router/v1"
    assert provider.model == "glm-5.3-flash"

def test_single_opencode_provider_is_auto_selected(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    config = load_config(env={"HOME": str(fake_home)})
    assert config.get("provider") == "verboo"
    assert config.get("opencode_provider_auto") == "verboo"

def test_multiple_opencode_providers_do_not_guess(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    _write(fake_home / ".local" / "share" / "opencode" / "auth.json", AUTH_JSON)
    config = load_config(env={"HOME": str(fake_home)})
    assert config.get("provider") == "openai"

def test_secret_is_masked_in_redacted_config(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    config = load_config(env={"HOME": str(fake_home)})
    dumped = json.dumps(config.redacted())
    assert "vbk_opencode_secret_1234567890" not in dumped
    assert "vbk_" in dumped

def test_providers_command_reports_opencode(fake_home, capsys):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    assert main(["providers"]) == 0
    out = capsys.readouterr().out
    assert "opencode" in out
    assert "vbk_opencode_secret_1234567890" not in out

def test_cli_flag_disables_opencode(fake_home, capsys):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    assert main(["providers", "--no-opencode-config"]) == 0
    out = capsys.readouterr().out
    assert "Credenciais do opencode" not in out

def test_yaml_can_disable_opencode(fake_home, tmp_path):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    path = _write(tmp_path / "cfg.yaml", "opencode_config: off\n")
    config = load_config(path=str(path), env={"HOME": str(fake_home)})
    assert config.get("opencode_credentials") is None

def test_explicit_path_is_used(fake_home, tmp_path):
    other = _write(tmp_path / "custom" / "opencode.json", OPENCODE_JSON)
    config = load_config(env={"HOME": str(fake_home), "OPENCODE_CONFIG": str(other)})
    assert config.get("opencode_credentials")["verboo"]["api_key"].startswith("vbk_")

def test_env_prefix_disables_opencode(fake_home):
    _write(fake_home / ".config" / "opencode" / "opencode.json", OPENCODE_JSON)
    config = load_config(
        env={"HOME": str(fake_home), "PENTEST_AGENT_OPENCODE_CONFIG": "off"}
    )
    assert config.get("opencode_credentials") is None
