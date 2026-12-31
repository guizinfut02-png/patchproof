# Como contribuir

[English](CONTRIBUTING.en.md) · [README](../README.md)

Obrigado por ajudar a tornar a verificação de correções mais reproduzível. PatchProof está em protótipo. Mudanças pequenas, testadas e descritas com limites claros são mais úteis do que promessas amplas.

## Preparar o ambiente

Requer Python 3.11+, Git e pytest. Em um clone do projeto:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
pytest -q
ruff check .
ruff format --check .
```

O executor local não é uma sandbox. Não use os comandos de verificação com código de contribuidor que você ainda não revisou.

## Mudanças que ajudam

- Adicione testes para estados PASS, FAIL, SKIP, ausente, timeout e erro.
- Preserve a regra de usar os mesmos bytes de reproducer nos dois commits.
- Trate falta de evidência como inconclusiva.
- Evite gravar a saída bruta de processos no relatório.
- Atualize a documentação em português e inglês quando alterar comportamento ou limites.
- Explique o que ainda não está isolado. Não descreva o executor local como sandbox.

## Pull requests

Descreva o problema, a mudança, os testes executados e os riscos restantes. Inclua exemplos pequenos e determinísticos quando possível. Não inclua credenciais, dumps de ambiente ou dados privados.

O workflow de CI não roda em eventos `pull_request`. Isso é intencional: a execução local não pode ser usada como sandbox de código externo. Contribuidores podem executar os testes em sua própria cópia, mas o maintainer deve revisar o código antes de rodá-lo em ambientes com dados sensíveis.

## Conduta

Mantenha a conversa técnica, respeitosa e focada no comportamento do projeto. Não publique vulnerabilidades exploráveis ou dados sensíveis em issues públicos; veja [Segurança](SECURITY.md).