# Segurança do PatchProof

[English](SECURITY.en.md) · [README](../README.md)

## Aviso principal

O executor `patchproof verify` roda código no computador atual. **Ele não é uma sandbox e não deve ser usado com código não confiável.** Isso inclui pull requests externos, branches de terceiros e repositórios que você ainda não revisou.

`--unsafe-local` é uma confirmação explícita de intenção. Não reduz privilégios nem restringe o processo.

## O que o processo pode fazer

O teste e os módulos importados do commit-base e do candidato são executados como o usuário atual. Eles podem ler e alterar arquivos aos quais esse usuário tem acesso e podem usar a rede. Um teste malicioso pode tentar acessar tokens, diretórios pessoais, serviços locais ou recursos do sistema. O executor não bloqueia essas ações.

A ferramenta usa Git worktrees separados, diretórios temporários, um `HOME` temporário, um timeout por execução, ambiente de variáveis reduzido, plugins pytest desativados e `--noconftest`. Essas medidas organizam a execução e reduzem algumas fontes acidentais de configuração. **Elas não formam uma fronteira de segurança.** Um processo pode continuar acessando recursos disponíveis ao usuário e pode sobreviver ao limite temporal se criar processos descendentes.

## Uso recomendado

- Rode somente código que você revisou e confia.
- Use um ambiente descartável, sem credenciais ou arquivos sensíveis.
- Não execute o protótipo em uma máquina de trabalho com tokens disponíveis.
- Não use a saída JSON sem revisar os caminhos locais que ela registra.
- Não publique logs que possam conter dados de ambiente.
- Não adicione uma Action que execute código de pull requests externos com este executor.

Um contêiner, por si só, também não é garantia automática de isolamento. Uma futura execução de código externo precisa de controles explícitos de sistema de arquivos, rede, credenciais, recursos, processos descendentes e configuração de runtime, além de testes da fronteira de isolamento.

## Tratamento de resultados e dados

PatchProof grava no relatório os resultados categorizados, commits, versões, durações e hash do teste. Ele não persiste stdout/stderr bruto. Isso reduz a chance de guardar acidentalmente logs sensíveis, mas não impede que um teste escreva dados em outros locais acessíveis.

## CI deste repositório

O workflow do projeto roda em `push` para `main` e por execução manual. Ele tem permissão `contents: read` e não roda em `pull_request`. Essa escolha evita usar este runner local para executar código externo de PR. Os testes próprios ainda criam um repositório temporário controlado pela suíte.

## Relato de vulnerabilidades

Não abra um issue público com um exploit funcional ou dados sensíveis. Use o canal privado de relato de vulnerabilidades do GitHub se estiver habilitado para este repositório. Se ele não estiver disponível, contate o mantenedor pelo perfil público do GitHub antes de divulgar detalhes técnicos.