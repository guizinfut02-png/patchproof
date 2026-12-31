# Contributing

[Português (Brasil)](CONTRIBUTING.md) · [README](../README.en.md)

Thank you for helping make fix verification more reproducible. PatchProof is a prototype. Small, tested changes with clear limits are more useful than broad claims.

## Set up

Requires Python 3.11+, Git, and pytest. In a clone of the project:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
pytest -q
ruff check .
ruff format --check .
```

The local runner is not a sandbox. Do not use its verification command on contributor code you have not reviewed.

## Useful changes

- Add tests for PASS, FAIL, SKIP, missing, timeout, and error states.
- Preserve the rule that both commits use the same reproducer bytes.
- Treat missing evidence as inconclusive.
- Avoid storing raw process output in reports.
- Update Portuguese and English documentation when behavior or limits change.
- Explain what is not isolated. Do not describe the local runner as a sandbox.

## Pull requests

Describe the problem, the change, tests run, and remaining risks. Include small deterministic examples when possible. Do not include credentials, environment dumps, or private data.

CI does not run on `pull_request` events. This is intentional: local execution cannot be used as a sandbox for external code. Contributors can run tests in their own copy, but maintainers should review code before running it in environments with sensitive data.

## Conduct

Keep discussion technical, respectful, and focused on project behavior. Do not publish exploitable vulnerabilities or sensitive data in public issues; see [Security](SECURITY.en.md).