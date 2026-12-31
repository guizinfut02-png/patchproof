# Changelog

Mudanças relevantes do PatchProof são registradas aqui.

## 0.1.0 — protótipo inicial

- Classificação conservadora dos resultados PASS/FAIL para um teste identificado.
- Verificador local com Git worktrees e reproducer obtido do commit-base.
- Adaptador pytest/JUnit para exigir um único teste exato e detectar resultado ausente, skip, erro ou contradição.
- Hash SHA-256 e relatório JSON sem saída bruta do processo.
- CLI com confirmação obrigatória `--unsafe-local`.
- Testes unitários e de integração em repositório Git temporário.
- Documentação em português e inglês, política de segurança e créditos das imagens.
- CI de push/manual para testar o próprio projeto, sem evento `pull_request`.