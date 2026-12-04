---
title: Reconhecimento e inventário de APK
tags: [mobile, apk, recon, inventory, android]
---

# Reconhecimento de APK

1. Registre nome, tamanho e SHA-256 do APK antes de qualquer análise.
2. Use `apk_info` para mapear:
   - presença de `AndroidManifest.xml`, `classes*.dex` e `resources.arsc`;
   - ABIs em `lib/<abi>/*.so`;
   - assets, `res/raw`, configurações e assinaturas em `META-INF/`.
3. Extraia com `extract_apk` e trabalhe sempre em cópias dentro do diretório
   da execução. Nunca altere o APK original.
4. Ferramentas úteis: `apkanalyzer`, `aapt2 dump badging`, `jadx`,
   `apktool`, `unzip -l`, `strings`, `file`, `readelf` (para `.so`).
5. Se uma ferramenta não existir, registre a limitação e siga com ZIP, DEX e
   strings.

Sinais de risco no inventário: `android:debuggable="true"`,
`android:allowBackup="true"`, `usesCleartextTraffic="true"`, componentes
exportados, permissões perigosas, bibliotecas nativas desconhecidas e
assinatura fraca (v1 apenas, chave de debug).
