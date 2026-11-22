---
title: "Exemplo fictício: IDOR em faturas de um SaaS B2B"
tags: [idor, bola, multi-tenant, api, exemplo]
date: 2025-03-14
target: saas-exemplo.test
severity: high
---

> **Documento de exemplo, fictício.** Serve para demonstrar o formato de um
> writeup na base de conhecimento. Não descreve um alvo real.

## Contexto

SaaS B2B multi-tenant com API REST em `/api/v2`. Autenticação por JWT em
cookie `session`. O frontend lista faturas em `/billing/invoices`.

## Recon

O JavaScript do painel chamava:

```text
GET /api/v2/invoices?account_id=8842&limit=20
GET /api/v2/invoices/8842-000123.pdf
```

O `account_id` vinha do token, mas era aceito também na query.

## Hipótese

O backend confiava no `account_id` do request em vez de derivá-lo do token.

## Validação

1. Conta A (`account_id=8842`) acessando a própria fatura → 200.
2. Conta A trocando para `account_id=9001` → 200 com fatura de outro cliente.
3. Conta B confirmou que a fatura `9001-000777` era sua.

Requisição de teste (redigida):

```http
GET /api/v2/invoices/9001-000777.pdf HTTP/1.1
Host: saas-exemplo.test
Cookie: session=<redigido>
```

Resposta: `200 OK`, PDF com nome e endereço de cobrança do outro tenant.

## Impacto

Exposição de documentos financeiros entre clientes (nome, endereço, valores).
Severidade alta: leitura de dados sensíveis de outros tenants com um usuário
comum, sem interação.

## Causa provável

O handler usava `request.args["account_id"]` e o repositório não aplicava
filtro por tenant. O PDF era servido por um endpoint separado que só checava
`account_id` do path.

## Correção recomendada

- Derivar o tenant exclusivamente do token (nunca do request).
- Aplicar filtro obrigatório por tenant no repositório.
- Usar IDs opacos (UUID) para documentos.
- Teste automatizado cross-tenant no CI.

## Lições para próximos engajamentos

- Parâmetros de tenant no request são um cheiro forte de BOLA.
- Sempre testar o endpoint de download, não só o JSON de listagem.
- Dois usuários de tenants distintos são mais valiosos que dois do mesmo.
