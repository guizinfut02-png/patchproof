# PatchProof

**Reproducible evidence that a bug reproducer passed after a fix.**

[Português (Brasil)](README.md) · [Technical plan](docs/PROJECT.en.md) · [Security](docs/SECURITY.en.md) · [Contributing](docs/CONTRIBUTING.en.md)

![AI-generated editorial illustration for PatchProof: test results before and after a fix](assets/ai/patchproof-en.jpg)

*AI-generated editorial illustration for this page. The panels are conceptual and are not a product screenshot.*

[![CI](https://github.com/guizinfut02-png/patchproof/actions/workflows/ci.yml/badge.svg)](https://github.com/guizinfut02-png/patchproof/actions/workflows/ci.yml) [![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue)](https://www.python.org/) [![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

PatchProof compares **the same regression test, read from the base commit**, against two versions of a project. The test runs once against the base code and once against the candidate code. The expected positive signal is: **fails on the base, passes on the candidate**.

That result documents one specific case. It does not prove that all software is correct or that every bug is fixed. PatchProof does not approve or merge changes.

## Why it exists

A green test suite does not, by itself, show that a reported bug was reproduced. A test may miss the defect, select the wrong case, or pass without the fix. PatchProof records what happened to a maintainer-selected reproducer so another person can repeat the comparison.

The project is model-agnostic. It can evaluate a change written by a person, Claude Code, or another tool, as long as a trusted reproducer is available.

## Prototype status

Version `0.1.0` is a **local** tool for one non-parameterized Python/pytest test. It resolves the commits, creates two temporary Git worktrees, reads the reproducer file from the base commit, and runs the same bytes against both commits. Its JSON report records the SHAs, Python and pytest versions, test name, and SHA-256 hash of the reproducer. It does not pin the tested project's dependencies.

The adapter requires a JUnit result for exactly one test. Skipped, missing, uncollected, timed-out, errored, or inconsistent results do not count as a confirmed fix. The report does not save raw process output.

Local execution is not isolated. Use it only with code you trust. Read [Security](docs/SECURITY.en.md) before running the prototype.

## Install

Requires Python 3.11 or newer, Git, and pytest available in the active Python environment.

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
pytest -q
```

## Run a comparison

The file passed to `--case` must exist in the base commit. It must contain a test function whose name exactly matches `--test-name`. Install the tested project's dependencies in the active Python environment before running PatchProof.

```bash
patchproof verify \
  --repo /path/to/your/repository \
  --base origin/main \
  --candidate HEAD \
  --case tests/test_bug_123.py \
  --test-name test_bug_123 \
  --unsafe-local \
  --json-report patchproof-report.json
```

`--unsafe-local` is required. It confirms the intent to run code locally, but it does not create a sandbox. The runner does not install dependencies, pin an environment image, block network access, or limit memory or CPU. Clones and disposable environments can reduce operational impact. They still do not create a security boundary.

The command exits with code `0` when the reproducer fails on the base and passes on the candidate, `1` for another conclusive verdict, and `2` for refusal or an inconclusive result.

## Verdicts

| Base result | Candidate result | Verdict | Meaning |
|---|---|---|---|
| Fails | Passes | `reproducer_passes_after_patch` | The same case failed before and passed after. |
| Passes | Passes | `reproducer_passes_on_both` | The case did not reproduce the bug on the base. |
| Fails | Fails | `reproducer_fails_on_both` | The case still fails on both versions. |
| Passes | Fails | `patch_introduces_failure` | The case passed on the base and failed on the candidate. |
| Skipped, missing, timeout, or error | Any | `inconclusive` | There is no reliable result for this test. |

A nonzero exit code alone is not enough to say that the test failed. The adapter reads the JUnit report, checks the exact test name, and verifies consistency with pytest's exit code.

## What the report contains

The JSON includes the schema version, UTC timestamp, repository path, resolved references and SHAs, test results, durations, timeout status, Python and pytest versions, reproducer name, and SHA-256 of the bytes read from the base commit. Full process output is not stored. The JSON itself can reveal local path names, so review it before sharing.

## Limits and next steps

The prototype does not provide a sandbox, pull request integration, other test frameworks, per-commit dependency installation, or formal proof. This repository's Action tests PatchProof itself on pushes to `main` and on manual dispatch. It does not run code from `pull_request` events.

Next, prioritize a declarative case format, reproducible dependency environments, and genuinely isolated execution before considering pull request automation. See the [technical plan](docs/PROJECT.en.md) for scope and acceptance criteria.

## Images in this documentation

The cover above is an AI-generated editorial illustration localized for this page. It does not depict a real interface.

![Unsplash stock photograph of a person typing code on a laptop; not a PatchProof screenshot](assets/original/developer-at-work-unsplash.jpg)

*Stock photograph licensed from Unsplash. It does not show PatchProof or a real product session.* See [visual asset credits and licenses](docs/ASSETS.en.md).

## Contributing

Read [Contributing](docs/CONTRIBUTING.en.md) and [Security](docs/SECURITY.en.md). Run tests and Ruff locally before contributing code. The current CI does not run on pull requests because the local runner is not an appropriate sandbox for external code.
