# Atribuição e licença

Este pacote é uma **adaptação de formato** de:

- **Android-Pentesting-Skill** — https://github.com/DragonJAR/Android-Pentesting-Skill
  - Autor: DragonJAR SAS
  - Versão de origem: 1.9.0
  - Licença: Apache-2.0 (ver `mobile/android/LICENSE`)

O conteúdo de skills, scripts e recursos é de autoria de DragonJAR SAS e mantém
a licença Apache-2.0 da origem. A adaptação feita aqui consiste apenas em:

1. copiar a árvore do repositório para `mobile/android/` preservando caminhos
   relativos internos;
2. reescrever o frontmatter dos arquivos Markdown para o dialeto simples lido
   pelo `pentest-agent` / `mobile-agent` (`title`, `name`, `description`,
   `tags`, `kind`, `upstream`, `license`);
3. adicionar metadados do pacote (`.meta/MANIFEST.json`) e manifestos de foco
   Android (`.focus/*.yaml`).

Nenhum script, regra Semgrep, asset Frida ou benchmark foi modificado.

Uso somente em testes de segurança **autorizados**. Consulte o repositório
original antes de redistribuir.
