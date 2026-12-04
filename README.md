# mobile-agent-core-skills-1 — Android Pentesting Skill (adaptado)

Pacote de skills, scripts e recursos para o agente móvel
([`mobile-agent-1`](../mobile-agent-1)), adaptado a partir de
[DragonJAR/Android-Pentesting-Skill](https://github.com/DragonJAR/Android-Pentesting-Skill)
(v1.9.0, Apache-2.0).

O material foi convertido para o **mesmo formato de conhecimento** já aceito por
`pentest-agent` / `mobile-agent`: documentos Markdown com frontmatter YAML
achatado (`title`, `name`, `description`, `tags`, `kind`, `upstream`), lidos por
`--skills-dir` / `--class-dir`. Nenhum dos agentes foi alterado.

## Estrutura

```
mobile-agent-core-skills-1/
├── mobile/android/                 # raiz da skill (use como --skills-dir)
│   ├── SKILL.md                    # skill principal (workflow 6 fases)
│   ├── references/                 # 88 referências (com frontmatter adaptado)
│   ├── scripts/                    # 36+ scripts (.sh/.py) e regras Semgrep
│   ├── assets/frida-scripts/       # 38 scripts Frida (.js)
│   ├── benchmarks/                 # ground-truth + scoreboard
│   ├── README.md / README.es.md / CONTRIBUTING.md / LICENSE
├── .focus/                         # manifestos de foco (ver abaixo)
└── .meta/
    ├── MANIFEST.json               # inventário + contagens + tags
    └── adapt_skills.py             # script idempotente de adaptação
```

Somente os `.md` foram reescritos (frontmatter). **Scripts, assets, JSON,
schemas e benchmarks foram preservados intactos**, incluindo caminhos relativos
internos (`references/...`, `../scripts/...`).

## Uso com o mobile-agent-1

```bash
export VERBOO_API_KEY="..."

/opt/mobile-agent-1/bin/pentest-agent run ./app.apk \
  --skills-dir /opt/mobile-agent-core-skills-1/mobile/android \
  --allow-host api.exemplo.com          # opcional: testar o backend
```

O diretório `mobile/android` é a raiz da skill porque os documentos referenciam
`scripts/...`, `assets/...` e `references/...` a partir dela. O agente indexa
`SKILL.md`, `references/` e os `README.md`; scripts e assets ficam disponíveis
como recursos para o shell/Frida.

Configuração recomendada (`pentest-agent.yaml`):

```yaml
skills_dir: /opt/mobile-agent-core-skills-1/mobile/android
knowledge:
  max_files: 500
  max_file_chars: 120000   # várias referências passam de 20 KB
  context_chars: 18000
  top_k: 5
```

## Foco por classe

O registro de foco do agente é orientado a web; para Android use um manifesto
explícito com `--focus` + `--focus-manifest`:

```bash
--focus android-static   --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-static.yaml
--focus android-dynamic  --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-dynamic.yaml
--focus android-ipc      --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-ipc.yaml
--focus android-storage  --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-storage.yaml
--focus android-network  --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-network.yaml
--focus android-rasp     --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-rasp.yaml
--focus android-native   --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-native.yaml
--focus android-report   --focus-manifest /opt/mobile-agent-core-skills-1/.focus/android-report.yaml
```

## Verificação rápida

```bash
PYTHONPATH=/opt/mobile-agent-1 python3 -m pentest_agent knowledge \
  --skills-dir /opt/mobile-agent-core-skills-1/mobile/android
```

Deve listar `Total : 114 documento(s)` (100 Markdown indexáveis na árvore +
documentos de recurso) e nenhum rejeitado. Alternativamente, carregue
`KnowledgeBase(skills_dir=...)` no Python e confirme `stats()["total"]` > 100 e
`rejected` vazio.

## Adaptação idempotente

Para regerar o frontmatter após atualizar o upstream:

```bash
git -C /tmp/android-pentest-skill pull
rsync -a --exclude .git /tmp/android-pentest-skill/ \
  /opt/mobile-agent-core-skills-1/mobile/android/
python3 /opt/mobile-agent-core-skills-1/.meta/adapt_skills.py
```

## Escopo e licença

Uso somente em testes **autorizados** (programa de bug bounty, contrato de
pentest ou laboratório próprio). Código e documentação originais: DragonJAR SAS,
licença Apache-2.0. Ver [`ATTRIBUTION.md`](ATTRIBUTION.md).
