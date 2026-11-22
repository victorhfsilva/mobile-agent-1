from __future__ import annotations

from pathlib import Path

import pytest

from pentest_agent.agent.focus import (
    CLASS_REGISTRY,
    resolve_class,
    resolve_focus,
)
from pentest_agent.agent.knowledge import KnowledgeBase
from pentest_agent.config import load_config
from pentest_agent.errors import ConfigError

def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path

def make_kb(tmp_path: Path, *, class_docs: bool = False, include=None, exclude=None, tags=None) -> KnowledgeBase:
    skills = tmp_path / "skills"
    write(skills / "recon.md", "---\ntitle: Reconhecimento\ntags: [recon]\n---\nEnumere hosts.")
    write(
        skills / "idor.md",
        "---\ntitle: Controle de acesso IDOR\ntags: [idor, bola, authz]\n---\n"
        "Compare respostas entre contas.",
    )
    kwargs = {"skills_dir": skills, "include": include or [], "exclude": exclude or [], "tags": tags or []}
    if class_docs:
        classes = tmp_path / "classes"
        write(classes / "xss.md", "---\ntitle: XSS\ntags: [xss]\n---\nReflexão.")
        kwargs["class_dir"] = classes
    return KnowledgeBase(**kwargs).load()

# ----------------------------------------------------------------------
@pytest.mark.parametrize(
    "value, expected",
    [
        ("idor", "idor"),
        ("BOLA", "idor"),
        ("authz", "idor"),
        ("xss", "xss"),
        ("SQL Injection", "sqli"),
        ("cross-site-scripting", "xss"),
        ("nao-existe", None),
        (None, None),
    ],
)
def test_resolve_class(value, expected):
    assert resolve_class(value) == expected

def test_registry_has_no_alias_collisions():
    seen: dict[str, str] = {}
    for slug, meta in CLASS_REGISTRY.items():
        for alias in [slug, *meta.get("aliases", [])]:
            normalized = alias.strip().lower()
            if normalized in seen and seen[normalized] != slug:
                pytest.fail(f"alias {normalized!r} mapeado para {seen[normalized]!r} e {slug!r}")
            seen[normalized] = slug

def test_sem_foco_desabilitado(tmp_path):
    kb = make_kb(tmp_path)
    focus = resolve_focus(knowledge=kb)
    assert focus.enabled is False
    assert focus.required_tests == []

def test_foco_do_registro_preenche_padroes(tmp_path):
    kb = make_kb(tmp_path)
    focus = resolve_focus(focus="idor", knowledge=kb)
    assert focus.enabled is True
    assert focus.vuln_class == "idor"
    assert focus.differential is True
    assert focus.require_control is True
    assert focus.budget["max_tool_calls"] == 60
    assert "idor.md" in focus.matched_documents

def test_manifesto_carrega_matriz_e_orcamento(tmp_path):
    kb = make_kb(tmp_path)
    manifest = write(
        tmp_path / "idor.yaml",
        "class: idor\n"
        "label: IDOR custom\n"
        "required_tests:\n"
        "  troca-de-id: Trocar ID\n"
        "  dois-usuarios: Comparar contas\n"
        "budget:\n"
        "  max_tool_calls: 33\n"
        "must_read: [idor.md]\n",
    )
    focus = resolve_focus(manifest_path=manifest, knowledge=kb)
    assert focus.vuln_class == "idor"
    assert focus.label == "IDOR custom"
    assert focus.required_test_ids == ["troca-de-id", "dois-usuarios"]
    assert focus.budget["max_tool_calls"] == 33
    assert focus.must_read == ["idor.md"]

def test_manifesto_auto_descoberto(tmp_path, monkeypatch):
    kb = make_kb(tmp_path)
    write(tmp_path / "idor.yaml", "class: idor\nrequired_tests: [troca-de-id]\n")
    monkeypatch.chdir(tmp_path)
    focus = resolve_focus(focus="idor", knowledge=kb)
    assert focus.manifest_path is not None
    assert focus.required_test_ids == ["troca-de-id"]

def test_aviso_quando_foco_nao_casa(tmp_path):
    kb = make_kb(tmp_path)
    focus = resolve_focus(focus="ssrf", knowledge=kb)
    assert focus.enabled is True
    assert focus.warnings
    assert "não casa" in focus.warnings[0]

def test_strict_levanta_erro_sem_match(tmp_path):
    kb = make_kb(tmp_path)
    with pytest.raises(ConfigError):
        resolve_focus(focus="ssrf", knowledge=kb, strict=True)

def test_manifesto_invalido(tmp_path):
    kb = make_kb(tmp_path)
    bad = write(tmp_path / "bad.yaml", "- apenas\n- lista\n")
    with pytest.raises(ConfigError):
        resolve_focus(manifest_path=bad, knowledge=kb)

def test_modo_de_evidencia_invalido(tmp_path):
    kb = make_kb(tmp_path)
    with pytest.raises(ConfigError):
        resolve_focus(focus="idor", knowledge=kb, evidence_mode="talvez")

# ----------------------------------------------------------------------
def test_selecao_por_include(tmp_path):
    kb = make_kb(tmp_path, include=["idor"])
    assert [doc.path.name for doc in kb.docs] == ["idor.md"]
    assert kb.rejected

def test_selecao_por_exclude(tmp_path):
    kb = make_kb(tmp_path, exclude=["recon"])
    assert "recon.md" not in [doc.path.name for doc in kb.docs]

def test_selecao_por_tags(tmp_path):
    kb = make_kb(tmp_path, tags=["bola"])
    assert [doc.path.name for doc in kb.docs] == ["idor.md"]

def test_class_dir_entra_como_kind_class(tmp_path):
    kb = make_kb(tmp_path, class_docs=True)
    assert [doc.rel_path for doc in kb.class_docs] == ["xss.md"]
    assert kb.stats()["class"] == 1
    assert kb.stats()["core"] == 2

def test_config_expande_class_dir(tmp_path):
    cfg = load_config(cli_overrides={"class_dir": str(tmp_path / "classes")}, env={})
    assert cfg.class_dir == (tmp_path / "classes").resolve()
