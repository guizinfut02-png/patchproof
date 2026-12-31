# Plano técnico do PatchProof

[English](PROJECT.en.md) · [README](../README.md)

PatchProof registra uma comparação controlada: o mesmo teste de regressão, lido de um commit-base, falha naquele commit e passa em um commit candidato. O resultado é evidência para um caso específico. Não é prova formal de correção geral.

## Problema que o projeto resolve

Um teste verde não mostra necessariamente que um bug relatado foi reproduzido. Um agente de programação também pode modificar o teste junto com o código. A ferramenta precisa vincular o resultado a uma entrada de teste que o candidato não escolheu nem alterou.

O caso de teste é escolhido e mantido por uma pessoa responsável pelo repositório. PatchProof copia os bytes do arquivo a partir do commit-base e calcula o SHA-256. A mesma cópia é usada para testar a base e o candidato.

## Usuários e casos de uso

- Mantenedores que revisam correções de bugs em bibliotecas e aplicações.
- Contribuidores que querem anexar uma reprodução verificável a uma mudança.
- Autores de ferramentas de programação que precisam comparar uma saída de agente com um teste explícito.

PatchProof é independente de modelo e não julga como o patch foi escrito. Uma pessoa continua responsável por revisar o código e decidir se a alteração deve ser aceita.

## Fluxo implementado

1. O usuário aponta para um repositório Git e informa duas referências.
2. PatchProof resolve as referências para SHAs completos.
3. O arquivo de teste é lido do worktree do commit-base. Caminhos absolutos, travessia de diretório, links simbólicos e arquivos fora do tipo esperado são recusados.
4. Dois worktrees temporários e dois diretórios de execução separados são criados.
5. Os mesmos bytes do teste são executados uma vez em cada commit por meio de pytest e JUnit XML.
6. O adaptador aceita somente um resultado para o nome exato da função solicitado.
7. Os resultados consistentes de PASS/FAIL são classificados. Ausência, coleta incorreta, skip, erro, timeout ou inconsistência produzem resultado não conclusivo.
8. Os worktrees temporários são removidos. O relatório JSON registra referências, commits, estado, versões, duração e hash do teste, sem saída bruta.
9. A pessoa revisa a evidência e decide os próximos passos.

```mermaid
flowchart LR
    A[Commit-base confiável] --> B[Arquivo do reproducer]
    B --> C[Bytes idênticos + SHA-256]
    C --> D[Execução no worktree base]
    C --> E[Execução no worktree candidato]
    D --> F[JUnit + estado explícito]
    E --> G[JUnit + estado explícito]
    F --> H[Classificador conservador]
    G --> H
    H --> I[JSON reproduzível para revisão humana]
```

## Vereditos

| Resultado na base | Resultado no candidato | Veredito | Leitura simples |
|---|---|---|---|
| Falha | Passa | `reproducer_passes_after_patch` | O caso falhou antes e passou depois. |
| Passa | Passa | `reproducer_passes_on_both` | O caso não reproduziu o defeito na base. |
| Falha | Falha | `reproducer_fails_on_both` | O caso continua falhando nas duas versões. |
| Passa | Falha | `patch_introduces_failure` | O caso passou na base e falhou no candidato. |
| Skip, ausência, timeout ou erro | Qualquer | `inconclusive` | Não há resultado confiável para classificar. |

O classificador não usa somente o código de saída do processo. A adaptação JUnit exige exatamente um `testcase` com o nome pedido e confere se o código de saída concorda com o estado.

## Componentes atuais

- `outcomes.py`: estados de teste, resultados imutáveis e classificador de pares.
- `verify.py`: resolução de commits, validação do caminho, worktrees, execução pytest/JUnit, hash e relatório.
- `cli.py`: comando `patchproof verify`, confirmação explícita `--unsafe-local` e saída opcional JSON.
- `tests/`: testes unitários e integração com repositório Git temporário.
- `.github/workflows/ci.yml`: testes e lint em `push` para `main` e execução manual, com permissão de conteúdo somente leitura. Não roda em `pull_request`.

## Limites de segurança do modo local

O executor local **não é sandbox**. O teste e os módulos importados do projeto rodam com os privilégios do usuário atual. O processo ainda pode acessar arquivos permitidos ao usuário e a rede. O ambiente de execução é reduzido, o autocarregamento de plugins pytest é desativado e `conftest.py` é ignorado, mas isso não cria uma fronteira de isolamento.

Use somente com código confiável. Não execute branches de terceiros, pull requests externos ou repositórios que você não revisou. `--unsafe-local` torna a intenção explícita; não reduz as capacidades do código executado. A documentação detalhada está em [Segurança](SECURITY.md).

## Escopo de `0.1.0`

Inclui Python 3.11+, um teste pytest não parametrizado, commits Git locais ou já buscados, comparação por worktrees, teste-fonte do commit-base, timeout por execução, estados explícitos, hash SHA-256 e JSON sem stdout/stderr brutos.

Ficam fora do escopo: execução em pull requests, sandbox, isolamento de sistema operacional, preparação ou instalação de dependências por commit, imagens de ambiente fixadas, suporte a outros frameworks, rede bloqueada, limites de memória/CPU, aprovação/merge automáticos, geração automática de testes e garantia formal.

## Roadmap e critérios de aceitação

### 1. Contrato de caso declarativo

Definir um formato versionado para apontar o reproducer e seus parâmetros. A fonte do contrato deve ser escolhida pelo mantenedor e não pelo candidato. Rejeitar nomes de teste parametrizados ou ambiguidades até que o adaptador tenha uma regra explícita.

### 2. Ambiente reproduzível

Descrever dependências e versões de forma explícita e produzir metadados suficientes para repetir a execução. Nenhum pacote deve ser instalado silenciosamente a partir de configuração candidata não confiável.

### 3. Executor isolado

Antes de executar código externo, projetar uma fronteira de isolamento que limite arquivos, rede, segredos, CPU, memória e duração. Testar a fronteira contra escapes conhecidos. Uma flag ou worktree não substitui sandbox.

### 4. Integração segura

Somente depois de existir isolamento real, avaliar integração opcional de CI para pull requests. O fluxo deverá ler a configuração confiável da base, usar permissões mínimas, não receber segredos e nunca aprovar nem mesclar automaticamente.

### 5. Adaptadores e evidência

Adicionar outros frameworks somente com critérios de seleção de teste e interpretação de resultados definidos. Preservar relatório determinístico e separar resultado de teste de erro de infraestrutura.

### Critérios do protótipo atual

- O mesmo hash do teste de base é usado nos dois lados.
- A versão candidata não pode substituir o arquivo que será executado.
- O nome exato do teste deve aparecer uma vez no JUnit.
- Skip, timeout, ausência, falha de coleta e contradição com o código de saída não contam como correção.
- Caminhos fora do repositório e links simbólicos são recusados.
- Worktrees temporários são removidos após execução normal ou erro.
- A interface declara claramente a execução local não isolada.
- CI testa o próprio projeto sem rodar eventos `pull_request`.

## Como avaliar impacto

Medir adoção por repositórios que executam a ferramenta, reproduções usadas em revisões, correções aceitas após validação e tempo de revisão poupado. Estrelas e downloads são sinais de alcance, não substituem evidência de uso. O projeto não reivindica impacto ainda não medido.