from __future__ import annotations

import json

import pytest

from pentest_agent.config import load_config
from pentest_agent.errors import AuthenticationError, ConfigError, ProviderError
from pentest_agent.providers import (
    AnthropicProvider,
    OpenAICompatibleProvider,
    build_provider,
    get_preset,
    resolve_name,
)
from pentest_agent.types import AssistantTurn, ToolCall, assistant_message, user_message


# ----------------------------------------------------------------------
# OpenAI-compatible
# ----------------------------------------------------------------------
def test_payload_openai_com_tool_calls():
    provider = OpenAICompatibleProvider(
        name="openai",
        model="gpt-4.1",
        api_key="sk-teste",
        base_url="https://api.openai.com/v1",
    )
    turn = AssistantTurn(
        text="vou testar",
        tool_calls=[ToolCall(id="c1", name="http_request", arguments={"url": "https://x/", "method": "GET"})],
    )
    messages = [
        user_message("olá"),
        assistant_message(turn),
        {"role": "tool", "tool_call_id": "c1", "name": "http_request", "content": "HTTP 200"},
    ]
    url, headers, payload = provider.build_request(
        "sistema",
        messages,
        [{"name": "http_request", "description": "d", "parameters": {"type": "object", "properties": {}}}],
    )
    assert url == "https://api.openai.com/v1/chat/completions"
    assert headers["Authorization"] == "Bearer sk-teste"
    assert payload["messages"][0] == {"role": "system", "content": "sistema"}
    assert payload["messages"][2]["tool_calls"][0]["function"]["name"] == "http_request"
    assert json.loads(payload["messages"][2]["tool_calls"][0]["function"]["arguments"])["method"] == "GET"
    assert payload["messages"][3] == {"role": "tool", "tool_call_id": "c1", "content": "HTTP 200"}
    assert payload["tools"][0]["type"] == "function"
    assert payload["tool_choice"] == "auto"
    assert payload["max_tokens"] == 4096
    assert payload["stream"] is False


def test_parse_resposta_openai_com_tool_calls():
    provider = OpenAICompatibleProvider(name="openai", model="m", api_key="k", base_url="http://x/v1")
    data = {
        "choices": [
            {
                "finish_reason": "tool_calls",
                "message": {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "call_9",
                            "type": "function",
                            "function": {"name": "shell", "arguments": '{"command": "nmap -sV alvo"}'},
                        }
                    ],
                },
            }
        ],
        "usage": {"prompt_tokens": 5, "completion_tokens": 3},
    }
    turn = provider.parse_response(data)
    assert turn.text == ""
    assert turn.tool_calls[0].name == "shell"
    assert turn.tool_calls[0].arguments["command"] == "nmap -sV alvo"
    assert turn.usage["input_tokens"] == 5
    assert turn.usage["total_tokens"] == 8


def test_parse_json_invalido_nos_argumentos():
    provider = OpenAICompatibleProvider(name="openai", model="m", api_key="k", base_url="http://x/v1")
    data = {
        "choices": [
            {
                "message": {
                    "content": "",
                    "tool_calls": [{"id": "1", "function": {"name": "shell", "arguments": "{invalido"}}],
                }
            }
        ]
    }
    turn = provider.parse_response(data)
    assert turn.tool_calls[0].parse_error is not None
    assert turn.tool_calls[0].arguments == {}


def test_parse_conteudo_em_blocos():
    provider = OpenAICompatibleProvider(name="openai", model="m", api_key="k", base_url="http://x/v1")
    turn = provider.parse_response(
        {"choices": [{"message": {"content": [{"type": "text", "text": "parte 1"}, {"type": "text", "text": "parte 2"}]}}]}
    )
    assert turn.text == "parte 1\nparte 2"


def test_erro_no_corpo_json():
    provider = OpenAICompatibleProvider(name="openai", model="m", api_key="k", base_url="http://x/v1")
    with pytest.raises(ProviderError):
        provider.parse_response({"error": {"message": "modelo inexistente"}})


# ----------------------------------------------------------------------
# Anthropic
# ----------------------------------------------------------------------
def test_payload_anthropic():
    provider = AnthropicProvider(
        name="anthropic",
        model="claude-sonnet-4-5",
        api_key="sk-ant",
        base_url="https://api.anthropic.com/v1",
    )
    turn = AssistantTurn(text="ok", tool_calls=[ToolCall(id="t1", name="shell", arguments={"command": "id"})])
    messages = [
        user_message("oi"),
        assistant_message(turn),
        {"role": "tool", "tool_call_id": "t1", "name": "shell", "content": "uid=0"},
        {"role": "tool", "tool_call_id": "t2", "name": "shell", "content": "gid=0"},
    ]
    url, headers, payload = provider.build_request(
        "sistema",
        messages,
        [{"name": "shell", "description": "d", "parameters": {"type": "object", "properties": {}}}],
    )
    assert url == "https://api.anthropic.com/v1/messages"
    assert headers["x-api-key"] == "sk-ant"
    assert headers["anthropic-version"] == "2023-06-01"
    assert payload["system"] == "sistema"
    assert payload["max_tokens"] == 4096
    assert payload["tools"][0]["input_schema"] == {"type": "object", "properties": {}}
    assert payload["messages"][1]["content"][1]["type"] == "tool_use"
    # Dois tool_results consecutivos viram UMA mensagem de usuário.
    assert len(payload["messages"]) == 3
    assert payload["messages"][2]["role"] == "user"
    assert len(payload["messages"][2]["content"]) == 2


def test_parse_resposta_anthropic():
    provider = AnthropicProvider(name="anthropic", model="m", api_key="k", base_url="https://api.anthropic.com/v1")
    data = {
        "type": "message",
        "role": "assistant",
        "content": [
            {"type": "text", "text": "Vou executar."},
            {"type": "tool_use", "id": "toolu_1", "name": "http_request", "input": {"url": "https://alvo/"}},
        ],
        "stop_reason": "tool_use",
        "usage": {"input_tokens": 10, "output_tokens": 4},
    }
    turn = provider.parse_response(data)
    assert turn.text == "Vou executar."
    assert turn.tool_calls[0].id == "toolu_1"
    assert turn.tool_calls[0].arguments["url"] == "https://alvo/"
    assert turn.usage["total_tokens"] == 14


def test_parse_erro_anthropic():
    provider = AnthropicProvider(name="anthropic", model="m", api_key="k", base_url="https://api.anthropic.com/v1")
    with pytest.raises(ProviderError):
        provider.parse_response({"type": "error", "error": {"type": "overloaded_error"}})


# ----------------------------------------------------------------------
# HTTP: retentativas e autenticação
# ----------------------------------------------------------------------
def test_retentativa_em_429(mock_llm):
    provider = OpenAICompatibleProvider(
        name="mock",
        model="mock-model",
        api_key="k",
        base_url=mock_llm.base_url,
        max_retries=2,
        sleep=lambda _: None,
    )
    mock_llm.fail_first = 429
    mock_llm.script = [{"text": "ok"}]
    turn = provider.chat(system="s", messages=[user_message("oi")], tools=[])
    assert turn.text == "ok"
    assert provider.request_count == 2


def test_erro_401_vira_authentication_error(mock_llm):
    provider = OpenAICompatibleProvider(
        name="mock",
        model="mock-model",
        api_key="chave-ruim",
        base_url=mock_llm.base_url,
        max_retries=0,
        sleep=lambda _: None,
    )
    mock_llm.fail_first = 401
    with pytest.raises(AuthenticationError) as exc:
        provider.chat(system="s", messages=[user_message("oi")], tools=[])
    assert "401" in str(exc.value)


def test_base_url_sem_versao_gera_dica(mock_llm):
    provider = OpenAICompatibleProvider(
        name="mock",
        model="m",
        api_key="k",
        base_url=mock_llm.base_url.replace("/v1", ""),
        max_retries=0,
        sleep=lambda _: None,
    )
    with pytest.raises(ProviderError) as exc:
        provider.chat(system="s", messages=[user_message("oi")], tools=[])
    assert "404" in str(exc.value)


# ----------------------------------------------------------------------
# Catálogo e fábrica
# ----------------------------------------------------------------------
def test_alias_claude():
    assert resolve_name("claude") == "anthropic"
    assert get_preset("claude").name == "anthropic"


def test_preset_verboo():
    preset = get_preset("verboo")
    assert preset.base_url == "https://code.verboo.ai/router/v1"
    assert preset.api_key_env == "VERBOO_API_KEY"
    assert preset.api == "openai"


def test_provedor_desconhecido():
    with pytest.raises(ConfigError):
        get_preset("inexistente")


def test_build_provider_sem_chave(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    cfg = load_config(cli_overrides={"provider": "openai", "model": "gpt-4.1"}, env={})
    with pytest.raises(ConfigError) as exc:
        build_provider(cfg.data)
    assert "OPENAI_API_KEY" in str(exc.value)


def test_build_provider_openai_like_com_base_url_obrigatoria(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = load_config(cli_overrides={"provider": "openai-like", "api_key": "k"}, env={})
    with pytest.raises(ConfigError):
        build_provider(cfg.data)


def test_build_provider_descoberta_de_modelo(tmp_path, monkeypatch, mock_llm):
    monkeypatch.chdir(tmp_path)
    cfg = load_config(
        cli_overrides={
            "provider": "openai-like",
            "base_url": mock_llm.base_url,
            "api_key": "k",
        },
        env={},
    )
    provider = build_provider(cfg.data)
    assert provider.model == "mock-model"


def test_modelo_de_raciocinio_usa_max_completion_tokens(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    cfg = load_config(
        cli_overrides={"provider": "openai", "api_key": "k", "model": "o3"},
        env={},
    )
    provider = build_provider(cfg.data)
    assert provider.max_tokens_field == "max_completion_tokens"
    assert provider.send_temperature is False


def test_custom_provider_no_arquivo(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "pentest-agent.yaml"
    config.write_text(
        """
providers:
  gateway:
    api: openai
    base_url: https://gateway.interno/v1
    api_key_env: GATEWAY_KEY
    model: qwen-local
""",
        encoding="utf-8",
    )
    monkeypatch.setenv("GATEWAY_KEY", "segredo")
    cfg = load_config(cli_overrides={"provider": "gateway"}, env={"GATEWAY_KEY": "segredo"})
    provider = build_provider(cfg.data, {"provider": "gateway"})
    assert provider.base_url == "https://gateway.interno/v1"
    assert provider.model == "qwen-local"
