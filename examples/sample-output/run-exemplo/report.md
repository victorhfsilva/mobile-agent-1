---
target: "http://127.0.0.1:33197"
status: completed
generated_at: 2026-11-16T13:33:02+00:00
provider: openai-like
model: "mock-model"
findings: 1
---

# Relatório de teste de intrusão — 127.0.0.1

| Campo | Valor |
| --- | --- |
| Alvo | `http://127.0.0.1:33197` |
| Escopo | 127.0.0.1 |
| Data | 2026-11-16 13:33 UTC |
| Provedor / modelo | openai-like / `mock-model` |
| Status | **Concluído** |
| Duração | 0s |
| Ciclos de raciocínio | 4 |
| Chamadas de ferramenta | 4 |
| Requisições HTTP | 1 |
| Achados | 1 |
| Diretório | `examples/sample-output/run-exemplo` |

## 1. Sumário executivo

O endpoint /user responde a requisições anônimas com dados pessoais (HTTP 200), caracterizando falta de autenticação. Achado de severidade alta registrado com requisição e resposta literais; nenhuma outra superfície foi testada nesta execução de demonstração.

**Achados confirmados:** 1 (1 alta).

## 2. Escopo e metodologia

- Alvo autorizado: `http://127.0.0.1:33197`
- Hosts permitidos: 127.0.0.1
- Fora do escopo: qualquer outro host; requisições externas são bloqueadas na ferramenta.
- Objetivo: Demonstração de execução contra um alvo local falso.
- Base de conhecimento: 6 skill(s) e 3 writeup(s) indexados

Cada achado abaixo foi registrado durante a execução a partir de evidência coletada contra o alvo; hipóteses não confirmadas não foram promovidas a achados. A profundidade de cada fase (reconhecimento, mapeamento, análise, validação e documentação) depende dos limites configurados e das ferramentas disponíveis.

## 3. Achados

### 3.1 Distribuição por severidade

| Severidade | Quantidade |
| --- | --- |
| Alta | 1 |
| **Total** | **1** |

### 3.2 Resumo

| ID | Severidade | Confiança | Título | Ativo |
| --- | --- | --- | --- | --- |
| F-001 | Alta | alta | Endpoint /user expõe dados de usuário sem autenticação | GET http://127.0.0.1:33197/user |

### 3.3 Detalhamento

#### F-001 — Endpoint /user expõe dados de usuário sem autenticação

- **Severidade:** Alta
- **Confiança:** alta
- **Ativo:** `GET http://127.0.0.1:33197/user`
- **CWE:** CWE-306

**Descrição**

O endpoint GET /user devolve os dados do usuário (incluindo e-mail) sem exigir sessão ou token. Qualquer requisição anônima recebe HTTP 200 com o objeto completo.

**Impacto**

Exposição de dados pessoais de usuários sem autenticação, permitindo enumeração e coleta em massa.

**Evidência**

```text
GET http://127.0.0.1:33197/user HTTP/1.1
Host: 127.0.0.1

HTTP/1.1 200 OK
Content-Type: application/json

{"id": 1, "email": "vazou@exemplo.com", "role": "user"}
```

**Reprodução**

1. Faça uma requisição anônima: curl -i http://127.0.0.1:33197/user
2. Observe o status 200 e o corpo com e-mail e papel do usuário.
3. Repita sem cookies: o resultado é idêntico.

**Remediação**

Exigir autenticação no endpoint e derivar o usuário do token de sessão, nunca de um identificador previsível na URL.

---

## 4. Atividade da execução

Total de 4 chamadas de ferramenta registradas no transcript.

| # | Ferramenta | Resultado | Duração | Resumo |
| --- | --- | --- | --- | --- |
| 1 | `search_knowledge` | ok | 2 ms | Resultados para 'idor controle de acesso multi-tenant' (2): [1] score=20.0 ### [skill] 03… |
| 2 | `http_request` | ok | 8 ms | GET http://127.0.0.1:33197/user -> HTTP 200 Headers relevantes: content-type: application… |
| 3 | `record_finding` | ok | 0 ms | Achado registrado: F-001 \| HIGH \| Endpoint /user expõe dados de usuário sem autenticaçã… |
| 4 | `finish` | ok | 0 ms | Execução encerrada com status 'completed'. Relatório será gerado. |

## 5. Limitações e próximos passos

- A cobertura reflete as superfícies efetivamente testadas: 4 chamada(s) de ferramenta e 1 requisição(ões) HTTP. Superfícies não exploradas não foram avaliadas e podem conter vulnerabilidades.

**Próximos passos recomendados:**

1. Aplicar autenticação obrigatória em /user.
2. Revisar os demais endpoints da API quanto à mesma falha.

## 6. Apêndice

| Arquivo | Conteúdo |
| --- | --- |
| `report.md` | Este relatório |
| `findings.json` | Achados estruturados |
| `findings.csv` | Achados em formato de planilha |
| `findings.jsonl` | Registro incremental dos achados |
| `transcript.jsonl` | Histórico completo de mensagens e ferramentas |
| `agent.log` | Log de execução |
| `run.json` | Metadados da execução |
| `system_prompt.md` | Prompt de sistema usado |

### Consumo de tokens

| Entrada | Saída | Total |
| --- | --- | --- |
| 44 | 28 | 72 |

### Parâmetros da execução

| Parâmetro | Valor |
| --- | --- |
| Provedor | `openai-like` |
| Modelo | `mock-model` |
| Base URL | `http://127.0.0.1:34749/v1` |
| Temperatura | `0.2` |
| Máx. tokens/resposta | `4096` |
| Máx. ciclos | `8` |
| Máx. ferramentas | `120` |
| Máx. requisições HTTP | `300` |
| Intervalo entre requisições | `0.0s` |
| Shell habilitado | `False` |
| Fora do escopo permitido | `False` |
| Comandos destrutivos permitidos | `False` |

### Base de conhecimento indexada

- `2025-06-exemplo-ssrf-interno.md` — Exemplo fictício: SSRF com acesso a painel interno
- `2024-11-exemplo-jwt-chave-fraca.md` — Exemplo fictício: JWT assinado com segredo fraco
- `2025-03-exemplo-idor-faturas.md` — Exemplo fictício: IDOR em faturas de um SaaS B2B
- `04-api-e-logica.md` — APIs, GraphQL e lógica de negócio
- `05-validacao-e-evidencia.md` — Validação, evidência e calibração de severidade
- `06-relatorio-e-entrega.md` — Estrutura de relatório e entrega
- `03-controle-de-acesso-e-auth.md` — Controle de acesso, autenticação e sessão
- `02-injecao-web.md` — Injeção em aplicações web (SQLi, NoSQL, comando, SSTI, XXE, LFI)
- `01-recon-mapeamento.md` — Reconhecimento e mapeamento de superfície

---

_Relatório gerado automaticamente por pentest-agent. Todo teste foi executado dentro do escopo declarado; revise os achados antes de reportá-los a terceiros._
