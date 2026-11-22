---
title: Estrutura de relatório e entrega
tags: [relatorio, documentacao, entrega, bugbounty]
---

# Relatório e entrega

O relatório precisa ser útil para quem vai corrigir e para quem vai validar o
pagamento (no caso de bug bounty).

## Estrutura mínima

1. **Sumário executivo** — 3 a 6 linhas, com o risco geral e os achados de
   maior severidade. Sem jargão desnecessário.
2. **Escopo e período** — o que foi testado, o que não foi, credenciais usadas.
3. **Achados** — ordenados por severidade. Cada um com:
   - título objetivo (o que + onde);
   - severidade e confiança;
   - ativo e pré-requisitos;
   - descrição técnica;
   - passos de reprodução numerados;
   - evidência literal (requisição/resposta, saída de ferramenta);
   - impacto demonstrado;
   - correção recomendada.
4. **Limitações** — o que não foi coberto.
5. **Próximos passos** — testes sugeridos para a próxima rodada.

## Boas práticas

- Um achado por seção; não agrupar vulnerabilidades diferentes.
- Evidência sem dados pessoais reais: mascare e-mail, CPF, telefone e tokens.
- Não use "crítico" para tudo: calibração gera confiança.
- Inclua o `curl` reproduzível quando possível.
- Para bug bounty, destaque o impacto no negócio e o caminho de exploração.
- Se o achado depende de configuração específica, diga qual.

## Checklist final

- [ ] Todo achado tem evidência e reprodução
- [ ] Severidades calibradas e justificadas
- [ ] Dados sensíveis redigidos
- [ ] Escopo e limitações declarados
- [ ] Correções acionáveis (não genéricas)
- [ ] Versões e endpoints exatos
