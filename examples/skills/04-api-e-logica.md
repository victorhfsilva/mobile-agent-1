---
title: APIs, GraphQL e lógica de negócio
tags: [api, graphql, rest, mass-assignment, race-condition, cors, ssrf]
---

# APIs, GraphQL e lógica

## 1. Reconhecimento de API

- `/swagger`, `/swagger.json`, `/openapi.json`, `/api-docs`, `/redoc`
- `/graphql`, `/graphiql`, `/altair`, `/v1/graphql`
- Versões antigas: `/v1`, `/v2`, `/beta`, `/legacy`, `/internal`
- `OPTIONS` para descobrir métodos permitidos.

Compare o comportamento entre versões: correções costumam ser aplicadas só na
mais recente.

## 2. Mass assignment

Envie campos que não deveriam ser editáveis:

```json
{"nome":"Teste","role":"admin","tenant_id":"outro","saldo":9999,"verified":true}
```

Variações: campos aninhados (`{"user":{"role":"admin"}}`), `PATCH` parcial,
parâmetros duplicados (`role=user&role=admin`).

## 3. GraphQL

```graphql
{ __schema { types { name fields { name type { name kind } } } } }
```

- Introspecção habilitada em produção é um achado informativo, não crítico.
- Teste depth/batch abuse com cautela (sem DoS): 2–3 queries aninhadas.
- Verifique autorização por campo: um campo `adminOnly` acessível ao usuário comum.
- Aliases podem burlar rate limit (registre como risco, sem explorar em escala).

## 4. SSRF

```text
http://127.0.0.1:80
http://[::1]:80
http://169.254.169.254/latest/meta-data/
http://metadata.google.internal/computeMetadata/v1/
http://nome-interno:8080/
```

- Use um domínio controlado (interactsh) para provar OOB.
- Teste redirecionamento aberto no próprio alvo para alcançar IP interno.
- Endpoints de metadados são bloqueados pelo agente por padrão; se o alvo for
  o próprio serviço de metadados, isso precisa ser autorizado explicitamente.
- Impacto só é crítico com prova de acesso a credencial ou serviço interno.

## 5. CORS

```bash
curl -sI https://alvo/api/me -H "Origin: https://atacante.tld"
```

Vulnerável quando reflete a origem **e** envia
`Access-Control-Allow-Credentials: true`. `*` com credenciais não é válido por
spec. Prove lendo uma resposta autenticada a partir de uma origem controlada.

## 6. Lógica de negócio

- Quantidades negativas, zero, fracionárias, overflow.
- Cupom reutilizável, cumulativo ou aplicado a outro produto.
- Fluxo fora de ordem (pagamento antes do pedido, aprovação sem etapa).
- Race condition em resgate/transferência: dispare 5–10 requisições
  simultâneas, nunca centenas (evita impacto real).
- Limites por conta vs. por IP vs. por dispositivo.

## 7. Rate limit e abuso

Demonstre com 5–10 requisições e mostre que o limite não existe. Não faça
brute force pesado nem esgote recursos: descreva o risco e pare.
