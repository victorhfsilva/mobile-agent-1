#!/usr/bin/env python3
"""Adapta a skill Android-Pentesting-Skill (DragonJAR) ao formato consumido
pelo pentest-agent / mobile-agent.

O agente indexa arquivos Markdown de ``--skills-dir`` / ``--class-dir`` e lê
``title`` e ``tags`` do frontmatter YAML simples (topo do arquivo). O upstream
usa ``name``/``description`` e ``metadata.tags`` aninhado, que o parser do
agente não entende. Este script grava um frontmatter achatado e compatível em
todos os ``.md``, preservando o corpo original e os arquivos de recurso
(scripts, assets, benchmarks) intactos.

Uso:
    python3 .meta/adapt_skills.py [raiz]

A raiz padrão é ``mobile/android`` dentro deste pacote.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None

REPO = "https://github.com/DragonJAR/Android-Pentesting-Skill"
BRANCH = "main"
BASE_TAGS = ["android", "apk", "mobile", "mobile-security"]

STOP = {"md", "the", "and", "for", "with", "from", "guide", "reference", "a", "of", "to", "in", "on"}


def split_frontmatter(text: str) -> tuple[str | None, str]:
    if not text.startswith("---"):
        return None, text
    lines = text.splitlines()
    for index in range(1, min(len(lines), 120)):
        if lines[index].strip() in ("---", "..."):
            meta = "\n".join(lines[1:index])
            body = "\n".join(lines[index + 1 :])
            return meta, body.lstrip("\n")
    return None, text


def parse_meta(raw: str | None) -> dict:
    if not raw or yaml is None:
        return {}
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError:
        return {}
    return data if isinstance(data, dict) else {}


def first_heading(body: str) -> str | None:
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return None


def slugify(value: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", value.lower())
    return value.strip("-")


def clean(value: str, limit: int = 700) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    text = text.replace('"', "'")
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def derive_tags(rel: Path, meta: dict) -> list[str]:
    tags: list[str] = []

    def add(value):
        value = str(value or "").strip().lower()
        if value and value not in tags:
            tags.append(value)

    for tag in BASE_TAGS:
        add(tag)

    meta_tags = meta.get("tags")
    if meta_tags is None and isinstance(meta.get("metadata"), dict):
        meta_tags = meta["metadata"].get("tags")
    if isinstance(meta_tags, str):
        meta_tags = [t for t in re.split(r"[,\s]+", meta_tags) if t]
    if isinstance(meta_tags, (list, tuple)):
        for tag in meta_tags:
            add(tag)

    stem = rel.stem
    for token in re.split(r"[-_.]+", stem):
        token = token.lower()
        if len(token) > 2 and token not in STOP and not token.isdigit():
            add(token)

    parts = rel.parts
    if "references" in parts:
        add("reference")
    if "scripts" in parts:
        add("script")
    if "assets" in parts:
        add("asset")
    if "benchmarks" in parts:
        add("benchmark")
    if "frida" in stem:
        add("frida")
        add("dynamic-analysis")
    if "static" in stem:
        add("static-analysis")
    return tags


def kind_for(rel: Path, meta: dict) -> str:
    name = rel.name.lower()
    parts = rel.parts
    if name == "skill.md":
        return "skill"
    if "scripts" in parts or "assets" in parts:
        return "resource"
    if name in ("readme.md", "readme.es.md", "contributing.md"):
        return "documentation"
    return "reference"


def name_for(rel: Path, meta: dict) -> str:
    stem = rel.stem.lower()
    if rel.name.lower() == "skill.md":
        return "android-pentesting-skill"
    if stem in ("readme", "readme.es"):
        parent = "-".join(rel.parent.parts) if rel.parent.parts else "root"
        return slugify(f"{parent}-readme")
    name = str(meta.get("name") or "").strip()
    return slugify(name) if name else slugify(rel.stem)


def build(rel: Path, text: str) -> str:
    raw_meta, body = split_frontmatter(text)
    meta = parse_meta(raw_meta)
    title = str(meta.get("title") or "").strip() or first_heading(body) or rel.stem
    name = name_for(rel, meta)
    description = clean(
        meta.get("description")
        or meta.get("summary")
        or f"{title} — referência da skill Android-Pentesting-Skill (DragonJAR)."
    )
    tags = derive_tags(rel, meta)
    kind = kind_for(rel, meta)
    upstream = f"{REPO}/blob/{BRANCH}/{rel.as_posix()}"
    license_ = str(meta.get("license") or "Apache-2.0").strip()

    lines = [
        "---",
        f'title: "{clean(title, 300)}"',
        f"name: {slugify(name)}",
        f'description: "{description}"',
        f"tags: [{', '.join(tags)}]",
        f"kind: {kind}",
        f'upstream: "{upstream}"',
        f"license: {license_}",
        "---",
    ]
    return "\n".join(lines) + "\n\n" + body.lstrip("\n")


def main() -> int:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "mobile" / "android"
    root = root.resolve()
    if not root.is_dir():
        print(f"raiz inválida: {root}", file=sys.stderr)
        return 1

    records = []
    changed = 0
    for path in sorted(root.rglob("*.md")):
        rel = path.relative_to(root)
        text = path.read_text(encoding="utf-8")
        adapted = build(rel, text)
        if adapted != text:
            path.write_text(adapted, encoding="utf-8")
            changed += 1
        raw_meta, body = split_frontmatter(adapted)
        meta = parse_meta(raw_meta)
        records.append(
            {
                "path": rel.as_posix(),
                "kind": meta.get("kind"),
                "title": meta.get("title"),
                "tags": meta.get("tags"),
                "bytes": path.stat().st_size,
            }
        )

    manifest = {
        "source": REPO,
        "version": "1.9.0",
        "license": "Apache-2.0",
        "author": "DragonJAR SAS",
        "adapted_by": "adapt_skills.py (frontmatter achatado title/name/description/tags/kind)",
        "root": "mobile/android",
        "counts": {
            "markdown_documents": len(records),
            "skills": sum(1 for r in records if r["kind"] == "skill"),
            "references": sum(1 for r in records if r["kind"] == "reference"),
            "resources_md": sum(1 for r in records if r["kind"] == "resource"),
            "documentation": sum(1 for r in records if r["kind"] == "documentation"),
        },
        "documents": records,
    }
    dest = Path(__file__).resolve().parent / "MANIFEST.json"
    dest.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{changed} arquivos Markdown adaptados; manifesto em {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
