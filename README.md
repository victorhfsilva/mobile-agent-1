# pentest-agent

Agente de IA multi-provedor para **pentest mobile e engenharia reversa de
aplicativos Android autorizados**. Você passa o caminho de um **APK**, ele
planeja a análise, extrai e descompila o artefato, executa ferramentas reais
(`apktool`, `jadx`, `apkanalyzer`, `strings`, `grep`, shell), consulta suas
skills e writeups, valida as hipóteses e entrega um relatório com evidências.
O modo web legado (URL) continua disponível para testar o backend do app.

```
                 ┌──────────────────────────────────────────────┐
   alvo ────────▶│  pentest-agent                               │
                 │                                              │
                 │  provedor de IA  ← openai / claude / verboo  │
                 │        │            deepseek / gemini / ...  │
                 │        ▼                                     │
                 │  laço de raciocínio ──▶ ferramentas           │
                 │        │                 ├── apk_info         │
                 │        │                 ├── extract_apk      │
                 │        │                 ├── apk_search       │
                 │        │                 ├── shell (jadx...)  │
                 │        │                 ├── http_request*    │
                 │        │                 └── conhecimento     │
                 │        ▼                                     │
                 │  relatório.md + findings.json + transcript   │
                 └──────────────────────────────────────────────┘
```

## Destaques

- **Multi-provedor**: OpenAI, Anthropic/Claude, Verboo Code, DeepSeek,
  OpenRouter, Groq, Mistral, Together, Fireworks, xAI, Perplexity, Gemini,
  Cerebras, Moonshot, Zhipu, Qwen, Cohere, NVIDIA, Ollama, LM Studio, vLLM,
  llama.cpp, Azure OpenAI e qualquer endpoint `openai-like`.
- **Skills e writeups**: pastas opcionais (núcleo, classes e writeups), por CLI
  ou configuração, com índice + busca sob demanda (sem despejar tudo no prompt).
- **Pasta de trabalho persistente**: `--workspace-dir` é entrada e saída —
  recupera o contexto da aplicação (relatórios, achados e saídas de ferramentas
  como nmap/nuclei/ffuf) e complementa os achados anteriores sem apagá-los.
- **Foco por classe**: `--focus idor` testa uma classe por vez, injeta o
  playbook, limita o orçamento e exige a matriz de testes do manifesto.
- **Foco em APK**: inventário do ZIP/manifesto, extração segura, busca de
  segredos e endpoints, análise de DEX/smali, assets, bibliotecas nativas e
  componentes exportados.
- **Rede opt-in**: o backend do app só é testado quando você declara
  `--allow-host`; hosts fora do escopo e metadados de nuvem são bloqueados.
- **Evidência obrigatória**: o agente só registra achado com material literal
  (requisição/resposta ou saída de ferramenta); pode conferir a evidência
  contra o transcript e exigir controle + teste.
- **Cobertura e revisão**: ledger de testes (`coverage.json`) e passada de
  validação opcional que rejeita ou rebaixa achados frágeis.
- **Relatório pronto para entregar**: Markdown, JSON e CSV, com severidade,
  reprodução, impacto, correção e limitações.
- **Tudo auditável**: transcript JSONL, log, prompt de sistema e metadados da
  execução ficam gravados no diretório do run.

## Requisitos

- Python **3.10+** e PyYAML (única dependência obrigatória).
- Opcional, para análise mobile mais profunda: `jadx`, `apktool`,
  `apkanalyzer`/`aapt2`, `unzip`, `strings`, `grep`, `file`, `xxd`, `python3`.
- Opcional, para testar o backend do app: `curl`, `nmap`, `nuclei`, `ffuf`.
- Chave de API do provedor escolhido — ou um modelo local via Ollama/vLLM.

## Instalação

```bash
# do checkout, sem instalar
./bin/pentest-agent --help

# instalação isolada (recomendado)
pipx install .

# ou no ambiente atual
python3 -m pip install .
```

O `pip install` cria o comando `pentest-agent` no PATH. O script
`bin/pentest-agent` roda direto do repositório e respeita a variável `PYTHON`.

## Início rápido

```bash
export VERBOO_API_KEY="sua-chave"

./bin/pentest-agent ./app.apk \
  --skills-dir ./examples/skills \
  --reports-dir ./examples/writeups
```

Claude:

```bash
export ANTHROPIC_API_KEY="sua-chave"
./bin/pentest-agent ./app.apk \
  --provider claude --model claude-sonnet-4-5
```

Modelo local compatível com OpenAI (vLLM, LM Studio, llama.cpp, LiteLLM):

```bash
./bin/pentest-agent ./app.apk \
  --provider openai-like \
  --base-url http://127.0.0.1:8000/v1 \
  --api-key local --model qwen2.5-coder-32b
```

Ollama:

```bash
./bin/pentest-agent ./app.apk --provider ollama --model qwen2.5-coder
```

Antes de gastar tokens, confira o que será enviado:

```bash
./bin/pentest-agent ./app.apk --dry-run --yes
```

Em execução não interativa (CI, script), confirme a autorização com `--yes`.

## Provedores

| Provedor | `--provider` | Variável da chave | Modelo padrão |
| --- | --- | --- | --- |
| OpenAI | `openai` / `gpt` | `OPENAI_API_KEY` | `gpt-4.1` |
| Anthropic | `anthropic` / `claude` | `ANTHROPIC_API_KEY` | `claude-sonnet-4-5` |
| Verboo Code | `verboo` | `VERBOO_API_KEY` | descoberto via `/models` |
| DeepSeek | `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` |
| OpenRouter | `openrouter` | `OPENROUTER_API_KEY` | `openrouter/auto` |
| Groq | `groq` | `GROQ_API_KEY` | `llama-3.3-70b-versatile` |
| Mistral | `mistral` | `MISTRAL_API_KEY` | `mistral-large-latest` |
| Together | `together` | `TOGETHER_API_KEY` | Llama 3.3 70B Turbo |
| Fireworks | `fireworks` | `FIREWORKS_API_KEY` | Llama 3.3 70B Instruct |
| xAI | `xai` / `grok` | `XAI_API_KEY` | descoberto via `/models` |
| Perplexity | `perplexity` | `PERPLEXITY_API_KEY` | `sonar-pro` |
| Google Gemini | `gemini` / `google` | `GEMINI_API_KEY` | `gemini-2.5-pro` |
| Cerebras | `cerebras` | `CEREBRAS_API_KEY` | `llama-3.3-70b` |
| Moonshot | `moonshot` | `MOONSHOT_API_KEY` | descoberto |
| Zhipu | `zhipu` | `ZHIPUAI_API_KEY` | descoberto |
| Qwen/DashScope | `qwen` | `DASHSCOPE_API_KEY` | `qwen-max` |
| Cohere | `cohere` | `COHERE_API_KEY` | descoberto |
| NVIDIA NIM | `nvidia` | `NVIDIA_API_KEY` | descoberto |
| Ollama (local) | `ollama` / `local` | — | descoberto |
| LM Studio | `lmstudio` | — | descoberto |
| vLLM | `vllm` | — | descoberto |
| llama.cpp | `llamacpp` | — | descoberto |
| Azure OpenAI | `azure-openai` / `azure` | `AZURE_OPENAI_API_KEY` | seu deployment |
| Qualquer API | `openai-like` | `OPENAI_API_KEY` | você define |

Liste com `pentest-agent providers`, e consulte os modelos da sua conta com:

```bash
pentest-agent models --provider verboo
```

**Modelo padrão**: se `--model` não for informado e o preset não tiver um
padrão, o agente consulta `GET /models` e escolhe o primeiro modelo de chat.
Para produção, fixe o modelo explicitamente.

### Credenciais do opencode

Se você já usa o [opencode](https://opencode.ai), as chaves dos provedores
provavelmente já estão configuradas lá. O agente reaproveita essas credenciais
como *fallback*, sem duplicar segredos no ambiente ou no YAML.

Fontes lidas, nesta ordem (todas opcionais):

1. `--opencode-config <arquivo|diretório>` ou `$OPENCODE_CONFIG`;
2. `opencode.json` / `opencode.jsonc` do projeto (`./`, `./.opencode/`);
3. `$XDG_CONFIG_HOME/opencode/opencode.json[c]` (`~/.config/opencode`);
4. `$XDG_DATA_HOME/opencode/auth.json` (`~/.local/share/opencode/auth.json`),
   onde o `opencode auth login` guarda as chaves.

O formato do opencode é lido como está: `provider.<nome>.options.apiKey`,
`options.baseURL`, `models`, `npm` (para inferir a API). O `auth.json` preenche
chaves que a configuração não declarar.

Precedência da chave:

```text
--api-key  >  providers.<nome>.api_key  >  api_key global  >  variável de ambiente  >  opencode
```

Ou seja: o opencode é só um *fallback*. Se o operador definir a chave em
qualquer outra fonte, ela vence. Para desligar:

```bash
pentest-agent ./app.apk --no-opencode-config --yes
# ou, no YAML:  opencode_config: off
# ou:           PENTEST_AGENT_OPENCODE_CONFIG=off
```

Se houver **exatamente um** provedor com chave no opencode e nem `provider` nem
`model` forem informados, o agente usa esse provedor (e o primeiro modelo
declarado). Com vários provedores ele não adivinha.

```bash
pentest-agent providers                 # mostra quais provedores têm chave no opencode
pentest-agent config show               # credenciais do opencode com a chave mascarada
```

O banner da execução mostra a origem da credencial (`opencode (...)`,
`ambiente (...)`) sem revelar o valor. Nada é escrito nas fontes do opencode.

### Provedores customizados

Qualquer endpoint pode ser declarado no arquivo de configuração — inclusive
proxies, gateways internos e Azure:

```yaml
providers:
  lab-gateway:
    api: openai              # openai | anthropic
    base_url: https://llm.interno.local/v1
    api_key_env: LAB_GATEWAY_KEY
    model: qwen2.5-72b-instruct
    auth_header: bearer       # bearer | api-key | x-api-key | none

  azure:
    api: openai
    base_url: https://meurecurso.openai.azure.com/openai/deployments/meu-deployment
    api_key_env: AZURE_OPENAI_API_KEY
    auth_header: api-key
    query_params:
      api-version: "2024-10-21"
    model: meu-deployment
```

Depois: `pentest-agent ./app.apk --provider lab-gateway`.

## Configuração

Precedência (maior vence):

1. argumentos de linha de comando;
2. variáveis `PENTEST_AGENT_*`;
3. arquivo YAML;
4. padrões embutidos.

O arquivo é procurado em `./pentest-agent.yaml`, `./pentest_agent.yaml`,
`~/.config/pentest-agent/config.yaml`, `~/.pentest-agent.yaml` e
`/etc/pentest-agent/config.yaml` — ou informe `--config` / `$PENTEST_AGENT_CONFIG`.

```bash
pentest-agent config init          # cria pentest-agent.yaml de exemplo
pentest-agent config show          # configuração resolvida (segredos mascarados)
pentest-agent config path          # qual arquivo seria usado
```

As pastas de conhecimento e a pasta de trabalho podem vir da CLI **ou** do arquivo:

```yaml
skills_dir: ./skills
reports_dir: ./writeups
workspace_dir: ./engajamentos/app-exemplo   # opcional (entrada + saída)
```

```bash
pentest-agent ./app.apk --skills-dir ./skills --reports-dir ./writeups
pentest-agent ./app.apk --workspace-dir ./engajamentos/app
```

Variáveis de ambiente mais usadas:

| Variável | Efeito |
| --- | --- |
| `PENTEST_AGENT_PROVIDER` | provedor |
| `PENTEST_AGENT_MODEL` | modelo |
| `PENTEST_AGENT_API_KEY` | chave (alternativa à variável do provedor) |
| `PENTEST_AGENT_BASE_URL` | base URL |
| `PENTEST_AGENT_SKILLS_DIR` | pasta de skills |
| `PENTEST_AGENT_CLASS_DIR` | pasta de skills por classe |
| `PENTEST_AGENT_REPORTS_DIR` | pasta de writeups |
| `PENTEST_AGENT_WORKSPACE_DIR` | pasta persistente do engajamento (entrada + saída) |
| `PENTEST_AGENT_OPENCODE_CONFIG` | `auto`/`off`/caminho das credenciais do opencode |
| `PENTEST_AGENT_FOCUS` | classe do foco (`idor`, `xss`, …) |
| `PENTEST_AGENT_FOCUS_MANIFEST` | manifesto de foco (YAML) |
| `PENTEST_AGENT_EVIDENCE_VERIFICATION` | `off`/`downgrade`/`reject` |
| `PENTEST_AGENT_VALIDATION_PASS` | `true` liga a passada de validação |
| `PENTEST_AGENT_OUTPUT_DIR` | pasta dos runs |
| `PENTEST_AGENT_MAX_ITERATIONS` | ciclos de raciocínio |
| `PENTEST_AGENT_MAX_TOOL_CALLS` | chamadas de ferramenta |
| `PENTEST_AGENT_MAX_RUNTIME_MINUTES` | tempo máximo |
| `PENTEST_AGENT_SHELL_ENABLED` | `false` desliga o shell |
| `PENTEST_AGENT_ALLOW_OUT_OF_SCOPE` | `true` desliga o escopo |
| `PENTEST_AGENT_LOG_LEVEL` | `DEBUG`, `INFO`, … |
| `PENTEST_AGENT_CONFIG` | caminho do arquivo de configuração |

O exemplo completo e comentado está em
[`examples/config.yaml`](examples/config.yaml).

### Autenticação no alvo

Para testar áreas autenticadas, envie headers padrão (aplicados a toda
requisição do agente):

```bash
pentest-agent ./app.apk \
  --allow-host api.exemplo.com \
  --header "Authorization: Bearer $TOKEN" \
  --header "X-Tenant: 42"
```

Ou no config:

```yaml
http_headers:
  Authorization: "Bearer ..."
  Cookie: "session=..."
```

Também é possível descrever credenciais e contas no `--objective` ou em um
arquivo de instruções (`--instructions-file`). O agente decide quando usá-las.

## Skills, writeups e pasta de trabalho

Três fontes alimentam o contexto:

| Pasta | Conteúdo | Uso |
| --- | --- | --- |
| `--skills-dir` | metodologias, checklists, playbooks (núcleo) | “como testar” |
| `--class-dir` | skills específicas de uma classe de vulnerabilidade | “como testar esta classe” |
| `--reports-dir` | relatórios e writeups anteriores | “o que já vimos” |
| `--workspace-dir` | pasta persistente do engajamento (entrada + saída) | “contexto desta aplicação” |

### Pasta de trabalho persistente (`--workspace-dir`)

`--workspace-dir PASTA` (alias `--context-dir`) transforma uma pasta em espaço
de **entrada e saída** do engajamento:

- **Entrada**: antes de cada execução a pasta é indexada como contexto da
  aplicação — relatórios, `findings.json`, cobertura, notas e artefatos do
  operador. Esses documentos aparecem como `[context]` no índice e são sempre
  carregados, independentemente de `--skills-include/exclude/tags`.
  Também entram as **saídas brutas de ferramentas** deixadas na pasta (`.xml`
  do nmap, `.jsonl` do nuclei/httpx, `.csv` do ffuf, `.har`/`.http` do Burp,
  `.html`, `.log`, `.txt`, …), que ficam pesquisáveis para as execuções
  seguintes. Binários (imagens, executáveis) são ignorados.
- **Saída**: os resultados são gravados na própria pasta (`report.md`,
  `findings.json`, `findings.csv`, `coverage.json`, `transcript.jsonl`,
  `run.json`, `agent.log`, `system_prompt.md`).
- **Cumulativa**: os achados de execuções anteriores são carregados e
  complementados, nunca apagados. Um achado repetido (mesmo título) tem a
  evidência anexada em vez de duplicar; o relatório final soma o histórico.
  Cada execução também é registrada em `runs.jsonl` (append-only).

```bash
pentest-agent ./app.apk --workspace-dir ./engajamentos/app
```

```yaml
workspace_dir: ./engajamentos/app-exemplo   # null = desligado
```

Formatos indexados:

- **Skills/writeups**: `.md`, `.markdown`, `.txt`, `.yaml`, `.yml`, `.json`.
- **Pasta de trabalho**: os mesmos formatos **mais** as saídas brutas de
  ferramentas — `.jsonl`, `.ndjson`, `.xml`, `.csv`, `.tsv`, `.log`, `.html`,
  `.htm`, `.har`, `.http`, `.conf`, `.ini`, `.sql`. Binários (imagens,
  executáveis) são ignorados e arquivos enormes são lidos só até
  `knowledge.max_file_chars`.

O frontmatter é opcional, mas ajuda o ranking **e a seleção por foco**:

```markdown
---
title: Teste de SQL Injection
tags: [sqli, injecao, union]
---
# SQL Injection
...
```

Como funciona:

1. na inicialização, todos os documentos são indexados (até `knowledge.max_files`);
2. o prompt recebe um **índice compacto** (caminho + título + tags);
3. o agente chama `search_knowledge` com palavras-chave e recebe os trechos
   mais relevantes (BM25 simplificado, sem acento, com bônus para writeups recentes);
4. `read_knowledge` abre um documento específico quando necessário.

Seleção de skills (glob/nome/tag), útil para isolar uma classe:

```bash
pentest-agent ./app.apk --skills-dir ./skills --skills-include hardcoded-secrets
pentest-agent ./app.apk --skills-dir ./skills --skills-exclude recon
pentest-agent ./app.apk --skills-dir ./skills --skills-tags apk,secrets
```

Exemplos prontos em [`examples/skills`](examples/skills) e
[`examples/writeups`](examples/writeups).

## Foco: uma classe por vez

Isolar o `--skills-dir` sozinho é apenas uma pista: o prompt genérico continua
mandando o modelo “considerar todas as classes”. O `--focus` transforma isso em
instrução de primeira classe.

```bash
# Só segredos hardcoded, com validação e playbook da classe
pentest-agent ./app.apk \
  --skills-dir ./skills \
  --focus hardcoded-secrets \
  --focus-manifest examples/focus/hardcoded-secrets.yaml \
  --validation-pass

# Só componentes exportados (análise estática, sem rede)
pentest-agent ./app.apk --skills-dir ./skills --focus exported-components
```

O que o foco faz:

- **Prompt**: insere `## FOCO DESTA EXECUÇÃO` com a classe e a proibição de
  testar outras classes;
- **Playbook**: injeta o **texto completo** das skills da classe (não só o
  índice) — desligue com `--no-must-read`. Se o manifesto declara `must_read`,
  essa lista é autoritativa: só ela entra no prompt e as demais skills ficam
  sob demanda via `read_knowledge` (evita estourar o playbook em classes com
  muitas skills);
- **Coerência**: avisa (ou falha, com `--focus-strict`) quando o foco não casa
  com nenhuma skill indexada (ex.: pasta errada);
- **Orçamento**: aplica o teto da classe (`max_tool_calls`, `max_http_requests`)
  sem nunca aumentar o orçamento do operador;
- **Shell**: com `--focus-disable-shell`, classes `http_only` desligam o shell;
- **Cobertura**: os testes obrigatórios do manifesto precisam ser registrados
  com `record_coverage` antes de um `finish` com status `completed`;
- **Evidência**: com `--evidence-verification downgrade|reject`, a evidência
  registrada precisa ter aparecido em alguma saída de ferramenta;
- **Controle**: com `--require-control` (ou `differential: true` no manifesto),
  o achado precisa de `control_evidence` (linha de base) além da exploração;
- **Validação**: com `--validation-pass`, um revisor cético relê os achados ao
  final e pode rejeitá-los ou rebaixá-los.

Classes reconhecidas: `idor`, `xss`, `sqli`, `nosqli`, `ssrf`, `xxe`, `ssti`,
`lfi`, `rce`, `csrf`, `cors`, `auth`, `jwt`, `race`, `business-logic`,
`graphql`, `open-redirect`, `host-header`, `cache-poison`, `http-smuggling`,
`file-upload`, `api-misconfig` (e sinônimos como `bola`, `authz`, `ato`).
O manifesto fica em `./<classe>.yaml` ou `./focus/<classe>.yaml` se não for
informado. Exemplos em [`examples/focus`](examples/focus).

## Como o agente trabalha

Cada ciclo: o modelo recebe o histórico + schemas das ferramentas, responde com
texto e/ou chamadas de ferramenta, o agente executa e devolve o resultado. O
laço termina com `finish`, com uma resposta final sem ferramentas ou com um
limite atingido.

| Ferramenta | Para quê |
| --- | --- |
| `apk_info` | inventário do APK: manifesto, DEX, ABIs, assets, assinatura |
| `extract_apk` | extração segura do ZIP para `apk_extracted/` |
| `apk_search` | busca de segredos/URLs/chaves no APK ou na árvore extraída |
| `shell` | jadx, apktool, apkanalyzer, aapt2, strings, grep, unzip, scripts |
| `http_request` | backend do app (somente com `--allow-host`) |
| `read_file` / `write_file` / `list_dir` | organizar payloads, wordlists e saídas |
| `search_knowledge` / `read_knowledge` | consultar skills e writeups |
| `record_finding` | registrar achado com evidência, controle, impacto e correção |
| `record_coverage` | registrar o resultado de cada teste (vulnerável/seguro/inconclusivo) |
| `finish` | encerrar e gerar o relatório |
| `rea_*` | ferramentas MCP do REA (descompilação, classes, recursos, Flutter, binários) |

Limites (todos configuráveis): ciclos de raciocínio, chamadas de ferramenta,
requisições HTTP, tempo total, timeout por comando, tamanho de saída por
ferramenta e tamanho do contexto enviado ao modelo (com compactação
automática do histórico).

## Integração com o REA (MCP)

O agente fala [MCP](https://modelcontextprotocol.io) com servidores locais. O
preset embutido integra o [REA](https://github.com/morluto/rea), que expõe
análise de APK/DEX via JADX, recursos com Apktool, classes e métodos, Flutter
AOT, ADB e binários nativos.

Requisitos: Node.js compatível com o REA (`>=22.23.4`, `>=24.22.1` ou
`>=26.12.1`). O agente não instala nada; ele inicia o comando configurado.

```bash
# habilita o REA com as famílias de pentest mobile
pentest-agent ./app.apk --mcp rea --yes

# restringe ainda mais o catálogo (menos schemas no contexto)
pentest-agent ./app.apk --mcp rea \
  --mcp-families android,apktool,session \
  --mcp-timeout 900 --yes
```

As ferramentas ficam disponíveis como `rea_inspect_android_package`,
`rea_search_android_classes`, `rea_decode_android_resources`, etc. O agente
escolhe entre as ferramentas nativas (`apk_info`, `extract_apk`, `apk_search`,
`shell`) e as do REA conforme a profundidade necessária.

Configuração (`pentest-agent.yaml`):

```yaml
mcp_servers:
  rea:
    command: npx
    args: ["-y", "rea-agents@7.0.0", "mcp"]
    env:
      REA_MCP_TOOL_FAMILIES: android,adb,apktool,flutter,session,application
    enabled: true          # ou use --mcp rea
    required: false        # true = aborta se o servidor não subir
    timeout: 600           # timeout por chamada
    include: []            # globs de ferramentas a expor
    exclude: []            # globs a ocultar
```

Observações:

- Se o servidor não subir (Node ausente, versão incompatível, `npx` sem rede),
  o agente registra um aviso e continua com as ferramentas nativas; use
  `required: true` para tornar a falha fatal.
- O catálogo do REA é grande. `REA_MCP_TOOL_FAMILIES` e `include`/`exclude`
  mantêm o contexto enxuto.
- Segredos do ambiente do operador não são repassados ao servidor; apenas o
  bloco `env` declarado para ele.

## Escopo e segurança

O agente roda com as suas permissões; os guardrails são para evitar acidentes,
não para substituir autorização.

- **Escopo APK**: o alvo é um arquivo local; comandos de análise são locais.
  Testes de rede só são liberados para hosts declarados em `--allow-host`
  (aceita `*.dominio`). Sem `--allow-host`, `http_request` fica indisponível.
- **Redirecionamentos**: cada salto é validado; um `302` para fora do escopo é
  bloqueado.
- **Metadados de nuvem**: `169.254.169.254`, `metadata.google.internal` e
  similares são bloqueados, salvo se forem o alvo explícito ou houver
  `--allow-metadata`.
- **Shell**: comandos locais (jadx, apktool, strings, grep) são permitidos;
  comandos remotos são recusados sem `--allow-host`. Padrões
  destrutivos no host do operador (`rm -rf /`, `mkfs`, `dd of=/dev/sdX`,
  `shutdown`…) são bloqueados por padrão; variáveis de ambiente com cara de
  segredo (`*_API_KEY`, `*_TOKEN`, `AWS_*`, `PENTEST_AGENT_*`) são removidas do
  subprocesso. Ferramentas que apenas escutam em loopback são permitidas.
- **Arquivos**: leitura restrita ao diretório do run e às pastas de
  conhecimento; escrita restrita ao diretório do run.
- **Confirmação**: exige `--yes` (ou resposta interativa) antes de iniciar.
- **Ritmo**: atraso entre requisições HTTP, orçamento total e timeout por
  comando. Em caso de `429`, reduza a intensidade.

Cuidados do operador:

- Rode em uma máquina/VM descartável quando o alvo puder ser hostil.
- Prefira chaves de API em variáveis de ambiente; se usar o arquivo, `chmod 600`.
- O transcript pode conter dados sensíveis do alvo — trate o diretório do run
  como material confidencial.
- `--allow-out-of-scope` e `--allow-destructive` existem para casos
  controlados; não são o padrão.

## Saída

Por padrão cada execução cria `runs/<data>-<host>/`:

```
runs/20261116-153000-app.exemplo.com/
├── report.md          # relatório legível
├── findings.json      # achados estruturados
├── findings.csv       # achados para planilha
├── findings.jsonl     # registro incremental
├── coverage.json      # cobertura de testes (quando registrada)
├── transcript.jsonl   # todas as mensagens e resultados de ferramentas
├── agent.log          # log da execução
├── run.json           # metadados, escopo, configuração (segredos mascarados)
└── system_prompt.md   # prompt de sistema usado
```

Com `--workspace-dir PASTA`, os mesmos arquivos são gravados diretamente na
pasta do engajamento, que também é lida antes da execução. Nesse modo:

- os achados anteriores são carregados e **complementados** (nada é apagado);
- `runs.jsonl` acumula um registro append-only de cada execução;
- `report.md`/`findings.json` passam a refletir o histórico completo do alvo.

O relatório traz sumário executivo, escopo, achados (tabela + detalhamento com
evidência, reprodução, impacto e remediação), atividade da execução,
limitações, próximos passos e apêndice com o consumo de tokens.

## Linha de comando

```
pentest-agent [run] ALVO [opções]    # executa o teste
pentest-agent providers              # lista provedores
pentest-agent models -p PROVEDOR     # lista modelos da conta
pentest-agent config show|init|path  # configuração
pentest-agent knowledge              # indexa skills/writeups e mostra o resultado
pentest-agent version
```

Opções principais do `run`:

| Opção | Descrição |
| --- | --- |
| `--objective`, `-o` | objetivo do teste (texto livre) |
| `--instructions-file` | arquivo com instruções adicionais |
| `--provider`, `-p` | provedor |
| `--model`, `-m` | modelo |
| `--api-key`, `--api-key-env`, `--base-url` | credenciais/endpoint |
| `--opencode-config`, `--no-opencode-config` | reaproveitar (ou não) credenciais do opencode |
| `--config`, `-c` | arquivo YAML |
| `--skills-dir`, `--reports-dir` | pastas de conhecimento |
| `--workspace-dir`, `--context-dir` | pasta persistente do engajamento (entrada + saída cumulativa) |
| `--class-dir` | skills específicas da classe de vulnerabilidade |
| `--skills-include`, `--skills-exclude`, `--skills-tags` | seleção de skills (repetível) |
| `--focus`, `--vuln-class` | classe a testar (ex.: `idor`, `xss`, `sqli`) |
| `--focus-manifest` | YAML com testes obrigatórios/orçamento da classe |
| `--focus-strict`, `--focus-disable-shell` | rigor do foco / desligar shell em classes HTTP |
| `--evidence-verification off\|downgrade\|reject` | conferir evidência contra o transcript |
| `--require-control` / `--no-require-control` | exigir controle + teste |
| `--validation-pass` / `--no-validation-pass` | passada de revisor cético |
| `--no-enforce-coverage` | permitir `finish` com testes obrigatórios em aberto |
| `--output-dir` | onde gravar os runs |
| `--header` | header HTTP padrão (repetível) |
| `--max-iterations` | ciclos de raciocínio (padrão 160) |
| `--max-tool-calls`, `--max-runtime` | limites |
| `--max-http-requests`, `--cmd-timeout` | limites |
| `--allow-host` | host extra autorizado (repetível) |
| `--allow-out-of-scope`, `--allow-metadata` | relaxam o escopo |
| `--no-shell`, `--allow-destructive` | controlam o shell |
| `--content-language` | idioma dos textos gerados (padrão `pt-BR`) |
| `--dry-run` | mostra configuração, escopo e índice, sem chamar a IA |
| `--json` | resultado final em JSON |
| `--yes`, `-y`, `--non-interactive` | confirmação |
| `--verbose`, `-v`, `--quiet`, `-q` | log |

### Códigos de saída

| Código | Significado |
| --- | --- |
| `0` | execução concluída (com ou sem achados) |
| `1` | erro inesperado |
| `2` | uso/configuração inválidos ou confirmação ausente |
| `3` | falha do provedor de IA (rede, 429, autenticação) |
| `4` | alvo inválido |
| `5` | operação recusada pelo escopo |
| `6` | falha de ferramenta |
| `130` | interrompido pelo operador |

## Estrutura do projeto

```
pentest-agent/
├── bin/pentest-agent          # launcher do checkout
├── pentest_agent/
│   ├── cli.py                 # CLI (run, providers, models, config…)
│   ├── config.py              # YAML + env + CLI, validação
│   ├── mobile.py              # alvo APK, hash e escopo mobile
│   ├── mcp.py                 # cliente MCP stdio (REA) e registro de ferramentas
│   ├── scope.py               # modo web legado: alvo, escopo, comandos
│   ├── types.py               # tipos neutros de mensagem/tool call
│   ├── errors.py
│   ├── providers/
│   │   ├── base.py            # retentativas, erros, normalização
│   │   ├── openai_compat.py   # OpenAI, Verboo, DeepSeek, Groq…
│   │   ├── anthropic.py       # Claude (Messages API)
│   │   ├── registry.py        # catálogo + fábrica
│   │   └── http.py            # cliente HTTP stdlib
│   └── agent/
│       ├── engine.py          # laço, limites, transcript
│       ├── tools.py           # ferramentas e guardrails
│       ├── knowledge.py       # índice/busca (BM25) + filtros de skills
│       ├── focus.py           # foco por classe, manifesto e coerência
│       ├── coverage.py        # ledger de cobertura de testes
│       ├── validate.py        # passada de revisor cético
│       ├── findings.py        # achados, dedupe, vereditos, JSON/CSV
│       ├── prompts.py         # prompt de sistema, foco e playbook
│       └── report.py          # relatório Markdown
├── examples/
│   ├── config.yaml
│   ├── focus/*.yaml
│   ├── skills/*.md
│   └── writeups/*.md
└── tests/                     # testes, inclui LLM e alvo falsos
```

## Desenvolvimento

```bash
python3 -m pip install -e ".[dev]"
python3 -m pytest -q
```

Os testes sobem um servidor compatível com OpenAI e um alvo HTTP locais; não
fazem chamadas externas nem gastam tokens. Cobrem configuração, escopo,
payloads dos provedores, retentativas, ferramentas (incluindo bloqueios),
motor, relatório e o fluxo completo pela CLI.

## Limitações

- A qualidade dos achados depende do modelo; modelos pequenos tendem a
  superficializar. Fixe um modelo forte para engajamentos reais.
- O agente não substitui teste manual: lógica de negócio complexa, cadeias
  multi-etapas e exploração criativa ainda pedem um humano.
- Não há sandbox de execução: o shell roda com as suas permissões.
- Não faz login sozinho; credenciais entram por header, objetivo ou
  instruções.
- Cobertura limitada pelos orçamentos configurados e pelas ferramentas
  instaladas.
- `report.md` usa template em português; `--content-language` controla o
  idioma dos textos produzidos pelo modelo.

## Uso responsável

Use somente em ativos que você possui ou tem autorização escrita para testar.
O agente aplica limites de escopo e de impacto, mas a responsabilidade pelo
engajamento é do operador. Ferramentas de terceiros executadas via shell seguem
suas próprias licenças e regras.

Licença: MIT.

---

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
