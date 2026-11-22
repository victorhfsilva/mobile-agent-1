---
title: Validação, evidência e calibração de severidade
tags: [validacao, evidencia, falso-positivo, cvss, severidade]
---

# Validação e evidência

## 1. Antes de registrar um achado

Responda:

1. Qual é o ativo exato (URL, parâmetro, versão)?
2. Qual é o comportamento esperado e o observado?
3. Consigo reproduzir de forma determinística? (2–3 vezes)
4. Qual é o impacto real para o negócio, não teórico?
5. Existe explicação alternativa? (cache, WAF, dado público, feature)

Se faltar 1–4, é hipótese — não achado.

## 2. Controle e teste

Para qualquer falha baseada em diferença de comportamento, colete os dois:

- **Controle:** requisição legítima, com o próprio usuário/recurso.
- **Teste:** mesma requisição com o payload ou com o recurso de outro usuário.

Registre método, URL, headers relevantes, corpo, status e trecho da resposta.
Redija segredos e dados pessoais.

## 3. Falsos positivos comuns

| Sinal | Pode ser falso positivo porque |
| --- | --- |
| 200 em `/admin` | página de login ou SPA que devolve 200 sempre |
| 403 em todos os paths | WAF/genérico, não autorização real |
| Reflected XSS em JSON | content-type `application/json` não executa |
| CORS com `*` | não permite credenciais |
| SQLi com erro 500 | erro genérico, sem injeção |
| IDOR com dados públicos | recurso é público por design |

## 4. Severidade (CVSS 3.1, uso prático)

- **Crítica:** RCE, auth bypass total, acesso a dados de todos os tenants.
- **Alta:** IDOR com dados sensíveis, SQLi com leitura ampla, SSRF com
  credencial de nuvem, privesc horizontal/vertical consistente.
- **Média:** XSS armazenado em área autenticada, CSRF com efeito relevante,
  IDOR limitado, vazamento de informação sensível.
- **Baixa:** XSS refletido sem contexto sensível, headers ausentes, enumeração.
- **Informativa:** boas práticas, versão exposta, introspecção GraphQL.

Ajuste pelos pré-requisitos: privilégio necessário, interação do usuário,
complexidade de ataque e escopo.

## 5. Redação do achado

```text
Título: IDOR permite ler faturas de outros clientes
Ativo: GET /api/v1/invoices/{id}
Pré-requisitos: usuário autenticado comum
Passos: 1) login como A; 2) GET /api/v1/invoices/1001; 3) resposta 200 com
        dados de B
Evidência: requisição/resposta (redigidas)
Impacto: exposição de dados financeiros entre tenants
Correção: validar tenant_id do recurso contra o token; usar IDs opacos
Confiança: alta
```

## 6. Limites

Se não foi possível testar algo (tempo, credencial, escopo), registre como
limitação. Ausência de achado não é prova de segurança.
