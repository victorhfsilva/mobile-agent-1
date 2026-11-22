---
title: Reconhecimento e mapeamento de superfície
tags: [recon, subdomain, portscan, fingerprint, crawling]
---

# Reconhecimento e mapeamento

Objetivo: transformar um host em uma lista priorizada de superfícies testáveis.

## 1. Identidade e DNS

```bash
dig +short A alvo.com; dig +short AAAA alvo.com
dig +short MX alvo.com; dig +short TXT alvo.com
dig +short NS alvo.com
whois alvo.com | head -40
```

- TXT pode revelar SPF, serviços de e-mail, verificações de SaaS e até chaves.
- CNAMEs apontando para SaaS são candidatos a subdomain takeover.
- Registre IPs e ranges; não escaneie ranges fora do escopo.

## 2. Subdomínios (só quando o escopo cobre o domínio)

```bash
subfinder -d alvo.com -silent -all | sort -u > subs.txt
httpx -l subs.txt -silent -status-code -title -tech-detect -o http.txt
```

Sem subfinder, use fontes passivas: crt.sh, VirusTotal (API), dnsdumpster.
Valide cada host com resolução DNS antes de testar.

## 3. Portas e serviços

```bash
nmap -Pn -sT --top-ports 1000 --open -oN nmap-top.txt alvo
nmap -Pn -sV -sC -p 22,80,443,8080,8443 -oN nmap-detalhado.txt alvo
```

- `-sS` exige privilégio; em container sem CAP_NET_RAW use `-sT`.
- `--top-ports 1000` é um bom equilíbrio; evite `-p-` sem necessidade.
- Serviços que aparecem no scan mas não no escopo (ex.: CDN de terceiro) não
  devem ser atacados.

## 4. Fingerprint HTTP

```bash
whatweb -a 3 https://alvo
curl -sI https://alvo
curl -s https://alvo/robots.txt
curl -s https://alvo/sitemap.xml | head -50
```

Verifique: `Server`, `X-Powered-By`, `Via`, `X-Cache`, cookies (nome e flags),
CSP, HSTS, `X-Frame-Options`, mensagens de erro e headers de debug.

## 5. Descoberta de conteúdo

```bash
ffuf -u https://alvo/FUZZ -w /usr/share/seclists/Discovery/Web-Content/common.txt \
     -mc 200,204,301,302,401,403 -fs 0 -t 20 -o ffuf-common.json
```

- Ajuste `-fs` para o tamanho da página 404 e reduzir ruído.
- Teste extensões coerentes com a stack: `.php`, `.aspx`, `.jsp`, `.json`, `.bak`.
- Procure `/api`, `/graphql`, `/swagger`, `/openapi.json`, `/.env`, `/.git/HEAD`,
  `/actuator`, `/debug`, `/admin`, `/backup`, `/.well-known/`.

## 6. JavaScript e APIs escondidas

```bash
katana -u https://alvo -d 2 -jc -silent -o urls.txt
grep -Eo '"/[a-zA-Z0-9_./-]+"' urls.txt | sort -u | head -100
```

Em arquivos JS, procure: `fetch(`, `axios.`, `/api/`, `Authorization`,
`api_key`, `token`, `graphql`, endpoints versionados e feature flags.

## 7. Priorização

1. Superfícies autenticadas (mais lógica de negócio, mais IDOR).
2. Endpoints que recebem arquivo, URL, XML, template ou comando.
3. Administração e debug expostos.
4. APIs antigas (`/v1`) ainda ativas.
5. Formulários públicos com efeito colateral (e-mail, convite, reset).
