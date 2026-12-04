---
title: Armazenamento, criptografia, WebView e tráfego
tags: [mobile, android, apk, storage, crypto, webview, tls, network]
---

# Armazenamento e criptografia

- **SharedPreferences/SQLite/arquivos**: dados sensíveis em texto claro,
  `MODE_WORLD_READABLE/WRITABLE`, backups, logs (`Log.d`) com tokens/PII,
  cache e arquivos temporários.
- **Keystore**: chaves exportáveis, IV fixo, modo ECB, MD5/SHA-1 para senhas,
  `SecureRandom` mal usado, chave/segredo hardcoded.
- **Ofuscação**: strings cifradas com chave no próprio app, AES com chave
  derivada de constante.

# WebView e tráfego

- `setJavaScriptEnabled(true)` com conteúdo não confiável;
- `addJavascriptInterface` expondo objetos sensíveis;
- `setAllowFileAccess`/`setAllowUniversalAccessFromFileURLs`;
- `onReceivedSslError` chamando `proceed()`;
- `WebViewClient` sem validação de host;
- certificate pinning fraco ou inexistente;
- `usesCleartextTraffic="true"` e `network_security_config` permissivo.

Valide com evidência estática (trecho de smali/XML) e, se houver host
autorizado, com `http_request` para confirmar o comportamento do backend.
