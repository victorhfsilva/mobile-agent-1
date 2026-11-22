---
title: "Exemplo fictício: JWT assinado com segredo fraco"
tags: [jwt, autenticacao, segredo-fraco, exemplo]
date: 2024-11-02
target: app-exemplo.test
severity: critical
---

> **Documento de exemplo, fictício.** Formato de writeup para a base de
> conhecimento.

## Contexto

Aplicação com login próprio, token JWT HS256 em `Authorization: Bearer`.
Sem refresh token. Claims: `sub`, `role`, `exp`, `iat`.

## Recon

O token decodificado mostrava `"alg":"HS256"` e `"role":"user"`. O segredo não
estava no frontend. A aplicação tinha uma página `/api/me` para validar o token.

## Testes realizados (em ordem de menor impacto)

1. `alg: none` com assinatura vazia → 401 (rejeitado).
2. `alg` trocado para `RS256` com chave pública → 401.
3. Segredo fraco: wordlist curta de senhas comuns e nome da empresa → **acerto**
   com `exemplo2024`.
4. Token reassinado com `"role":"admin"` e mesmo `sub` → `/api/admin/users` 200.

## Impacto

Escalada de privilégio para administrador e acesso a dados de todos os
usuários. Crítico: bypass de autorização sem interação.

## Correção

- Segredo aleatório de 256+ bits, rotacionável e fora do código.
- Migrar para chave assimétrica (RS256/ES256) com `kid` controlado.
- Validar `iss`, `aud` e `exp` no servidor.
- Rate limit em endpoints de autenticação.

## Lições

- `alg: none` raramente funciona hoje; segredo fraco ainda funciona muito.
- Testar segredo exige autorização explícita — wordlist curta e direcionada,
  nunca brute force pesado.
- Sempre verificar se o servidor usa `role` do token sem consultar o banco.

## Falso positivo a evitar

Um token aceito após alteração de claim sem reassinatura **não** prova nada se o
endpoint não usa aquele claim. Confirme o efeito em um endpoint protegido.
