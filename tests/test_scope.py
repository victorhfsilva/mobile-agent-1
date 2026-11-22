from __future__ import annotations

import pytest

from pentest_agent.errors import ScopeError
from pentest_agent.scope import Scope, Target, registrable_domain


@pytest.mark.parametrize(
    "raw,expected_url",
    [
        ("https://app.exemplo.com", "https://app.exemplo.com"),
        ("app.exemplo.com", "https://app.exemplo.com"),
        ("http://app.exemplo.com:8080/x", "http://app.exemplo.com:8080/x"),
        ("app.exemplo.com:8080", "http://app.exemplo.com:8080"),
        ("127.0.0.1:5000", "http://127.0.0.1:5000"),
        ("localhost:3000", "http://localhost:3000"),
        ("exemplo.com:443", "https://exemplo.com"),
        ("https://exemplo.com/a?b=1", "https://exemplo.com/a?b=1"),
    ],
)
def test_target_normalizacao(raw, expected_url):
    assert Target.parse(raw).url == expected_url


def test_target_invalido():
    with pytest.raises(ScopeError):
        Target.parse("")
    with pytest.raises(ScopeError):
        Target.parse("ftp://exemplo.com")
    with pytest.raises(ScopeError):
        Target.parse("exemplo com espaço")


@pytest.mark.parametrize(
    "host,domain",
    [
        ("app.exemplo.com", "exemplo.com"),
        ("a.b.exemplo.com.br", "exemplo.com.br"),
        ("exemplo.com.br", "exemplo.com.br"),
        ("localhost", "localhost"),
        ("10.0.0.1", "10.0.0.1"),
    ],
)
def test_dominio_registravel(host, domain):
    assert registrable_domain(host) == domain


def test_escopo_permite_subdominios():
    scope = Scope(Target.parse("https://app.exemplo.com"))
    assert scope.is_in_scope("app.exemplo.com")
    assert scope.is_in_scope("api.exemplo.com")
    assert scope.is_in_scope("deep.api.exemplo.com")
    assert not scope.is_in_scope("exemplo.com.evil.net")
    assert not scope.is_in_scope("outro.com")


def test_escopo_ip_exato():
    scope = Scope(Target.parse("http://10.0.0.5:8080"))
    assert scope.is_in_scope("10.0.0.5")
    assert not scope.is_in_scope("10.0.0.6")


def test_hosts_extras_e_wildcard():
    scope = Scope(
        Target.parse("https://app.exemplo.com"),
        extra_hosts=["*.parceiro.com", "api.outra.io"],
    )
    assert scope.is_in_scope("qualquer.parceiro.com")
    assert scope.is_in_scope("api.outra.io")
    assert scope.is_in_scope("sub.api.outra.io")
    assert not scope.is_in_scope("malicioso.com")


def test_metadados_bloqueados_por_padrao():
    scope = Scope(Target.parse("https://app.exemplo.com"))
    with pytest.raises(ScopeError) as exc:
        scope.check_url("http://169.254.169.254/latest/meta-data/")
    assert "metadados" in str(exc.value)
    assert "169.254.169.254" in scope._blocked_attempts


def test_metadados_quando_alvo_explicito():
    scope = Scope(Target.parse("http://169.254.169.254"))
    scope.check_url("http://169.254.169.254/latest/meta-data/")


def test_allow_out_of_scope():
    scope = Scope(Target.parse("https://app.exemplo.com"), allow_out_of_scope=True)
    scope.check_url("https://outro.com/x")
    scope.check_command("nmap outro.com")


def test_url_fora_do_escopo():
    scope = Scope(Target.parse("https://app.exemplo.com"))
    with pytest.raises(ScopeError):
        scope.check_url("https://outro.com/x")
    with pytest.raises(ScopeError):
        scope.check_url("file:///etc/passwd")


def test_comando_com_host_fora_do_escopo():
    scope = Scope(Target.parse("https://app.exemplo.com"))
    with pytest.raises(ScopeError):
        scope.check_command("nmap -sV outro.com")
    with pytest.raises(ScopeError):
        scope.check_command("curl http://8.8.8.8/")
    with pytest.raises(ScopeError):
        scope.check_command("nikto -h 203.0.113.10:8080")

    scope.check_command("nmap -sV app.exemplo.com")
    scope.check_command("ffuf -u https://app.exemplo.com/FUZZ -w lista.txt")
    scope.check_command("nuclei -u https://api.exemplo.com -t cves/")


def test_comando_de_ferramenta_local_liberado():
    scope = Scope(Target.parse("https://app.exemplo.com"))
    scope.check_command("python3 -m http.server 8000 --bind 127.0.0.1")
    scope.check_command("nc -l 4444")


def test_hosts_extraidos_de_comando():
    scope = Scope(Target.parse("https://app.exemplo.com"))
    hosts = scope.hosts_in_command("curl -s https://app.exemplo.com/api | jq .")
    assert "app.exemplo.com" in hosts


def test_descricao_do_escopo():
    scope = Scope(Target.parse("https://app.exemplo.com"))
    assert "exemplo.com" in scope.describe()
    assert scope.to_dict()["target"] == "https://app.exemplo.com"
