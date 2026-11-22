---
title: Controle de acesso, autenticação e sessão
tags: [idor, bola, bfla, jwt, oauth, session, auth, privilege-escalation]
---

# Controle de acesso e autenticação

É a classe com maior retorno em bug bounty: barata de testar e quase sempre
inexplorada o suficiente.

## 1. IDOR / BOLA

1. Crie dois usuários (A e B) no mesmo tenant, se possível em tenants distintos.
2. Com o token de A, acesse um objeto de B: `/api/users/{id}`, `/invoices/{id}`,
   `/files/{uuid}`, `/messages/{id}`.
3. Compare: A acessando o próprio recurso (controle) x A acessando o de B (teste).
4. Teste também métodos de escrita: `PATCH`, `PUT`, `DELETE`.
5. Troque IDs numéricos, UUIDs, slugs e identificadores compostos
   (`tenant_id` + `user_id`).

Evite alterar dados reais: use `PATCH` com um campo inofensivo ou um registro
criado por você.

## 2. BFLA (função administrativa)

- Usuário comum chamando `/api/admin/*`, `/internal/*`, `/v1/admin/users`.
- Troca de papel no corpo: `{"role":"admin"}`, `{"is_admin":true}` (mass assignment).
- Métodos alternativos: `GET` permitido onde `POST` é bloqueado, e vice-versa.
- Bypass de path: `/admin/../admin`, `/admin%2f`, `/Admin`, `//admin`, `/admin/`.

## 3. JWT

```bash
python3 - <<'PY'
import base64, json, sys
t = sys.argv[1] if len(sys.argv) > 1 else ""
h, p, _ = t.split(".")
print(json.loads(base64.urlsafe_b64decode(h + "==")))
print(json.loads(base64.urlsafe_b64decode(p + "==")))
PY
```

Teste, em ordem de menor impacto:

1. `alg: none` com assinatura vazia (quando aceito, é crítico).
2. Confusão de algoritmo RS256 → HS256 usando a chave pública como segredo.
3. Assinatura com segredo fraco (wordlist pequena, autorizada).
4. Claims: `role`, `is_admin`, `tenant_id`, `sub`, `exp`, `aud`, `iss`.
5. `kid` com path traversal ou SQLi no header.

Nunca use tokens de produção de terceiros; use contas de teste do engajamento.

## 4. OAuth / OIDC

- `redirect_uri` aberto: `?redirect_uri=https://atacante.tld/cb`.
- Falta de `state` (CSRF em login) e de PKCE em clients públicos.
- Reuso de `code` e troca de `client_id`.
- Escopos excessivos e consentimento implícito.

## 5. Reset de senha e MFA

- Token previsível, curto, reutilizável ou vazado em Referer.
- Host header injection no link de reset (`X-Forwarded-Host`).
- Enumeração de usuários por mensagem/tempo de resposta.
- Bypass de MFA: resposta `200` sem segundo fator, código reutilizável,
  troca de `mfa_token`, ausência de rate limit.

## 6. Sessão

- Cookies sem `HttpOnly`/`Secure`/`SameSite`.
- Fixação de sessão: defina um cookie antes do login e veja se ele sobrevive.
- Logout que não invalida o token no servidor.
- Tokens em localStorage (impacto de XSS amplificado).

## 7. Evidência mínima

Para IDOR, guarde: requisição de A no próprio recurso, requisição de A no
recurso de B, e a prova de que B é de outro usuário (sem expor dados
sensíveis — redija e-mail/documento).
