# Exemplo de saída

Este diretório contém uma execução real do `pentest-agent` contra um **alvo
local falso** (servidores HTTP de teste embutidos na suíte), usada apenas para
demonstrar o formato dos artefatos gerados.

- `run-exemplo/report.md` — relatório final
- `run-exemplo/findings.json` / `.csv` — achados estruturados
- `run-exemplo/transcript.jsonl` — histórico completo (mensagens + ferramentas)
- `run-exemplo/run.json` — metadados, escopo e configuração (segredos mascarados)
- `run-exemplo/system_prompt.md` — prompt de sistema usado
- `run-exemplo/agent.log` — log

O provedor de IA foi um mock compatível com OpenAI, por isso o modelo aparece
como `mock-model` e o alvo como `127.0.0.1`. Nenhum teste real foi executado
nesta pasta.
