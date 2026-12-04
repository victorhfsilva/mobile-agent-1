---
title: Manifesto, componentes exportados e deep links
tags: [mobile, android, apk, manifest, exported, deeplink, intent]
---

# Manifesto e componentes

Analise o `AndroidManifest.xml` (decodificado com `apktool` ou `apkanalyzer`)
procurando:

- **Activities/Services/Receivers/Providers** com `android:exported="true"`.
  Verifique se há proteção por permissão, validação de caller ou se expõem
  dados/ações sensíveis.
- **Intent filters**: actions, categories, data schemes, hosts e paths.
  Deep links sem validação de parâmetros podem levar a WebView, mudança de
  estado, acesso a arquivos ou redirecionamento interno.
- **Providers**: `grantUriPermissions`, `android:authorities`,
  `exported=true` e paths configurados; teste leitura/escrita de URIs quando
  autorizado.
- **Permissões**: permissões perigosas, `sharedUserId`, `signatureOrSystem`.
- **Flags**: `debuggable`, `allowBackup`, `usesCleartextTraffic`,
  `networkSecurityConfig`, `requestLegacyExternalStorage`.

Evidência boa: trecho XML do componente + comando `adb shell am start` ou
`content query` quando aplicável. Não execute ações destrutivas nem altere
dados reais.
