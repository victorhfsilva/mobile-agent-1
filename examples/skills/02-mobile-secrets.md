---
title: Segredos hardcoded e endpoints internos
tags: [mobile, apk, secrets, secrets-scan, api-key, firebase, jwt]
---

# Segredos e endpoints

Procure em DEX/smali, assets, resources, `res/raw`, XML, JSON, properties e
bibliotecas nativas:

- chaves de API (`AIza`, `sk-`, `AKIA`, `ghp_`, `xoxb-`), tokens, senhas;
- JWTs (`eyJ...`), private keys (`BEGIN ... PRIVATE KEY`), keystores;
- URLs/endpoints internos, hosts de staging, buckets S3/GCS/Azure;
- configuração Firebase, Google Maps, OAuth client secrets;
- credenciais de banco, SMTP, painéis e webhooks.

Fluxo:

1. `apk_search` com padrões específicos (`AIza[0-9A-Za-z_-]{20,}`,
   `eyJ[A-Za-z0-9_-]+\.`, `-----BEGIN`).
2. Confirme o contexto com `read_file` ou `shell` (`grep -RIn`).
3. Classifique: segredo de produção válido > segredo de teste > placeholder.
   Nunca use o segredo além do mínimo para provar validade; redija no relatório.
4. Registre arquivo:linha e trecho literal em `record_finding`.

Falsos positivos comuns: chaves públicas do Google/Firebase (não são segredo
por si só), strings de exemplo, chaves expiradas e valores de build.
