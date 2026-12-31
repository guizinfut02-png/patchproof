# PatchProof security

[Português (Brasil)](SECURITY.md) · [README](../README.en.md)

## Main warning

The `patchproof verify` runner executes code on the current computer. **It is not a sandbox and must not be used with untrusted code.** This includes external pull requests, third-party branches, and repositories you have not reviewed.

`--unsafe-local` is an explicit acknowledgment of intent. It does not reduce privileges or restrict the process.

## What the process can do

The test and modules imported from the base and candidate commits run as the current user. They can read and modify files available to that user and use the network. A malicious test can try to access tokens, home directories, local services, or system resources. The runner does not block these actions.

The tool uses separate Git worktrees, temporary run directories, a temporary `HOME`, a per-run timeout, a reduced environment, disabled pytest plugin autoload, and `--noconftest`. These measures organize execution and reduce some accidental configuration sources. **They are not a security boundary.** A process can still access resources available to the user and may outlive the timeout if it creates child processes.

## Recommended use

- Run only code you reviewed and trust.
- Use a disposable environment without credentials or sensitive files.
- Do not run the prototype on a work machine with available tokens.
- Review local paths in JSON reports before sharing them.
- Do not publish logs that may contain environment data.
- Do not add an Action that runs external pull request code with this runner.

A container alone is not an automatic isolation guarantee. A future external-code runner needs explicit controls for filesystem access, networking, credentials, resources, child processes, and runtime configuration, plus tests of its isolation boundary.

## Results and data

PatchProof writes categorized results, commits, versions, durations, and the test hash to the report. It does not persist raw stdout/stderr. This reduces the chance of storing sensitive logs accidentally, but it does not stop a test from writing data to other locations it can access.

## Repository CI

The project workflow runs on pushes to `main` and on manual dispatch. It has `contents: read` permission and does not run on `pull_request`. This avoids using the local runner to execute external PR code. The project's own tests create a temporary repository controlled by the test suite.

## Reporting vulnerabilities

Do not open a public issue with a working exploit or sensitive data. Use GitHub's private vulnerability reporting channel if it is enabled for this repository. If that channel is unavailable, contact the maintainer through the public GitHub profile before disclosing technical details.