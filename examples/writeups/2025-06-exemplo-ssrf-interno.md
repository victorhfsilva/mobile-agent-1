---
title: "Exemplo fictício: SSRF com acesso a painel interno"
tags: [ssrf, metadados, rede-interna, exemplo]
date: 2025-06-21
target: cms-exemplo.test
severity: high
---

> **Documento de exemplo, fictício.**

## Contexto

CMS com funcionalidade "importar imagem por URL". O backend baixava a URL e
salvava o arquivo.

## Recon

```http
POST /api/media/import HTTP/1.1
Content-Type: application/json

{"url":"https://cdn.exemplo.test/img.png"}
```

Resposta: `201` com o caminho salvo. Erro de URL inválida revelava
`java.net.UnknownHostException`, indicando Java e resolução server-side.

## Validação (mínimo impacto)

1. URL externa controlada (interactsh) → callback recebido: SSRF confirmado.
2. `http://127.0.0.1:8080/actuator/health` → `200 {"status":"UP"}`.
3. `http://169.254.169.254/latest/meta-data/` → bloqueado por IMDSv2
   (`401`), sem credencial. Registrado como limitação, não como impacto.

Não foram feitas varreduras da rede interna.

## Impacto

Requisições arbitrárias a partir do servidor, incluindo loopback e rede
interna. Acesso a um painel de administração interno não autenticado
(actuator). Severidade alta: acesso a serviço interno; não foi possível obter
credencial de nuvem.

## Correção

- Allowlist de domínios e esquemas.
- Bloquear IPs privados/loopback/link-local após resolução DNS (e revalidar
  em cada redirect).
- Não seguir redirecionamentos; limitar tamanho e tempo.
- Exigir IMDSv2 e least privilege na role da instância.

## Lições

- Sempre testar redirect: um allowlist que valida só a URL inicial pode ser
  contornado com `302` para `http://127.0.0.1`.
- Callback OOB é a prova mais limpa de SSRF cego.
- Metadados bloqueados não invalidam o SSRF; mudam o impacto.
