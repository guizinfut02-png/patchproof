# PatchProof

**Evidência reproduzível de que um caso de bug passou depois de uma correção.**

[English](README.en.md) · [Plano técnico](docs/PROJECT.md) · [Segurança](docs/SECURITY.md) · [Como contribuir](docs/CONTRIBUTING.md)

![Ilustração editorial gerada por IA para PatchProof: resultados de testes antes e depois de uma correção](assets/ai/patchproof-pt-BR.jpg)

*Ilustração editorial gerada por IA para esta página. Os painéis são conceituais; não são uma captura de tela do produto.*

[![CI](https://github.com/guizinfut02-png/patchproof/actions/workflows/ci.yml/badge.svg)](https://github.com/guizinfut02-png/patchproof/actions/workflows/ci.yml) [![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

PatchProof compara **o mesmo teste de regressão, retirado do commit-base**, com duas versões de um projeto. O teste roda uma vez no código-base e outra no código candidato. O sinal positivo esperado é: **falha na base, passa no candidato**.

Esse resultado documenta um caso específico. Não prova que todo o software está correto nem que todos os bugs foram corrigidos. PatchProof não aprova nem mescla alterações.

## Por que existe

Um conjunto de testes verde não mostra, por si só, que o bug relatado foi reproduzido. O teste pode não cobrir o defeito, pode selecionar o caso errado ou pode passar sem a correção. PatchProof registra o que aconteceu com um caso escolhido pelo mantenedor para que outra pessoa possa repetir a comparação.

O projeto é independente de modelo. Pode avaliar uma alteração escrita por uma pessoa, por Claude Code ou por outra ferramenta, desde que exista um caso de reprodução confiável.

## Estado do protótipo

A versão `0.1.0` é uma ferramenta **local** para um único teste Python/pytest não parametrizado. Ela resolve os commits, cria dois Git worktrees temporários, lê o arquivo de reprodução do commit-base e executa os mesmos bytes nos dois commits. A saída JSON registra os SHAs, versões do Python e do pytest, nome do teste e hash SHA-256 do reproducer. Ela não fixa as dependências do projeto testado.

O adaptador exige um resultado JUnit para exatamente um teste. Testes ignorados, ausentes, não coletados, timeouts, erros e resultados inconsistentes não contam como correção confirmada. O relatório não salva a saída bruta do processo.

A execução local não é isolada. Use somente com código em que você confia. Consulte [Segurança](docs/SECURITY.md) antes de executar o protótipo.

## Instalação

Requer Python 3.11 ou superior, Git e pytest disponível no ambiente Python ativo.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
pytest -q
```

## Executar uma comparação

O arquivo apontado por `--case` precisa existir no commit-base. Ele deve conter uma função de teste cujo nome corresponda exatamente a `--test-name`. As dependências do projeto testado precisam estar instaladas no ambiente Python ativo antes da execução.

```bash
patchproof verify \
  --repo /caminho/para/seu-repositorio \
  --base origin/main \
  --candidate HEAD \
  --case tests/test_bug_123.py \
  --test-name test_bug_123 \
  --unsafe-local \
  --json-report patchproof-report.json
```

`--unsafe-local` é obrigatório. Ele confirma a intenção de rodar código localmente, mas não cria uma sandbox. O executor não instala dependências, não fixa uma imagem de ambiente, não bloqueia a rede e não limita memória ou CPU. Use clones e ambientes descartáveis se precisar reduzir o impacto operacional. Isso ainda não transforma a execução em uma fronteira de segurança.

O comando termina com código `0` quando o reproducer falha na base e passa no candidato, `1` para outro veredito conclusivo e `2` para recusa ou resultado inconclusivo.

## Como ler os vereditos

| Resultado na base | Resultado no candidato | Veredito | Interpretação |
|---|---|---|---|
| Falha | Passa | `reproducer_passes_after_patch` | O mesmo caso falhou antes e passou depois. |
| Passa | Passa | `reproducer_passes_on_both` | O caso não reproduziu o bug na base. |
| Falha | Falha | `reproducer_fails_on_both` | O caso ainda falha nas duas versões. |
| Passa | Falha | `patch_introduces_failure` | O caso passou na base e falhou no candidato. |
| Ignorado, ausente, timeout ou erro | Qualquer | `inconclusive` | Não há um resultado confiável para esse teste. |

Um código de saída diferente de zero não basta para dizer que o teste falhou. O adaptador usa o relatório JUnit, verifica o nome exato do teste e confere a consistência com o código de saída do pytest.

## O que vai no relatório

O JSON contém versão do esquema, data UTC, caminho do repositório, referências e SHAs resolvidos, resultados do teste, durações, timeout, versão do Python e do pytest, nome do reproducer e SHA-256 dos bytes obtidos do commit-base. A saída completa do processo não é gravada. O próprio arquivo JSON pode revelar nomes de caminhos locais; revise-o antes de compartilhar.

## Limites e próximos passos

O protótipo não oferece sandbox, integração com pull requests, suporte a outros frameworks, instalação de dependências por commit ou prova formal. A Action deste repositório testa o próprio PatchProof em `push` para `main` e execução manual. Ela não executa código vindo de eventos `pull_request`.

O próximo trabalho deve priorizar um formato declarativo de caso, ambientes de dependências reproduzíveis e uma execução realmente isolada antes de considerar automação de PR. Consulte [o plano técnico](docs/PROJECT.md) para o escopo e os critérios de aceitação.

## Imagens desta documentação

A capa acima é uma ilustração editorial gerada por IA e localizada para esta página. Ela não representa uma interface real.

![Fotografia de stock do Unsplash: pessoa digitando código em um laptop; não é uma captura do PatchProof](assets/original/developer-at-work-unsplash.jpg)

*Fotografia de stock licenciada pelo Unsplash. Não mostra o PatchProof nem uma sessão real do produto.* Veja [créditos e licenças dos recursos visuais](docs/ASSETS.md).

## Contribuir

Leia [Como contribuir](docs/CONTRIBUTING.md) e [Segurança](docs/SECURITY.md). Para contribuir com código, rode os testes e o Ruff localmente. O CI atual não executa workflows em pull requests porque o executor local não é uma sandbox adequada para código externo.
