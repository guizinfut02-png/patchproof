# PatchProof technical plan

[Português (Brasil)](PROJECT.md) · [README](../README.en.md)

PatchProof records a controlled comparison: the same regression test, read from a base commit, fails on that commit and passes on a candidate commit. The result is evidence for one specific case. It is not formal proof of general correctness.

## Problem

A green test suite does not necessarily show that a reported bug was reproduced. A coding agent can also modify a test along with the code. The result must be tied to a test input that the candidate did not choose or change.

A repository maintainer selects and owns the reproducer. PatchProof copies the file bytes from the base commit and calculates their SHA-256 hash. The same copy is used to test the base and candidate.

## Users and use cases

- Maintainers reviewing bug fixes in libraries and applications.
- Contributors attaching a verifiable reproducer to a change.
- Authors of coding tools comparing an agent's output with an explicit test.

PatchProof is model-agnostic and does not judge how a patch was written. A person remains responsible for reviewing the code and deciding whether to accept it.

## Implemented flow

1. The user provides a Git repository and two references.
2. PatchProof resolves both references to full SHAs.
3. The test file is read from the base commit worktree. Absolute paths, directory traversal, symlinks, and unsupported file types are rejected.
4. Two temporary worktrees and two separate run directories are created.
5. The same test bytes are run once on each commit through pytest and JUnit XML.
6. The adapter accepts only one result with the exact requested function name.
7. Consistent PASS/FAIL results are classified. Missing, incorrectly collected, skipped, errored, timed-out, or inconsistent runs are inconclusive.
8. Temporary worktrees are removed. The JSON report records references, commits, state, versions, duration, and test hash, without raw output.
9. A person reviews the evidence and decides what to do next.

```mermaid
flowchart LR
    A[Trusted base commit] --> B[Reproducer file]
    B --> C[Identical bytes + SHA-256]
    C --> D[Run on base worktree]
    C --> E[Run on candidate worktree]
    D --> F[JUnit + explicit state]
    E --> G[JUnit + explicit state]
    F --> H[Conservative classifier]
    G --> H
    H --> I[Reproducible JSON for human review]
```

## Verdicts

| Base result | Candidate result | Verdict | Plain meaning |
|---|---|---|---|
| Fails | Passes | `reproducer_passes_after_patch` | The case failed before and passed after. |
| Passes | Passes | `reproducer_passes_on_both` | The case did not reproduce the bug on the base. |
| Fails | Fails | `reproducer_fails_on_both` | The case still fails on both versions. |
| Passes | Fails | `patch_introduces_failure` | The case passed on the base and failed on the candidate. |
| Skipped, missing, timeout, or error | Any | `inconclusive` | There is no reliable result to classify. |

The classifier does not rely on the process exit code alone. The JUnit adapter requires exactly one `testcase` with the requested name and checks that its state agrees with pytest's exit code.

## Current components

- `outcomes.py`: test states, immutable results, and pair classifier.
- `verify.py`: commit resolution, path validation, worktrees, pytest/JUnit execution, hash, and report.
- `cli.py`: `patchproof verify`, explicit `--unsafe-local` acknowledgment, and optional JSON output.
- `tests/`: unit tests and integration tests using a temporary Git repository.
- `.github/workflows/ci.yml`: tests and lint on pushes to `main` and manual dispatch, with read-only contents permission. It does not run on `pull_request`.

## Local mode security limits

The local runner is **not a sandbox**. The test and imported project modules run with the current user's privileges. The process can still access files available to that user and the network. The execution environment is reduced, pytest plugin autoload is disabled, and `conftest.py` is ignored, but these measures do not create an isolation boundary.

Use it only with trusted code. Do not run third-party branches, external pull requests, or repositories you have not reviewed. `--unsafe-local` makes intent explicit; it does not restrict the executed code. See [Security](SECURITY.en.md) for details.

## Version `0.1.0` scope

Includes Python 3.11+, one non-parameterized pytest test, local or already-fetched Git commits, worktree comparison, base-commit test source, per-run timeout, explicit states, SHA-256 hash, and JSON without raw stdout/stderr.

Out of scope: pull request execution, sandboxing, operating-system isolation, per-commit dependency setup, pinned environment images, other frameworks, network blocking, memory/CPU limits, automatic approval or merging, automatic test generation, and formal guarantees.

## Roadmap and acceptance criteria

### 1. Declarative case contract

Define a versioned format for selecting a reproducer and its parameters. The maintainer, not the candidate, must select the trusted contract. Reject parameterized names or ambiguity until the adapter has an explicit rule.

### 2. Reproducible environment

Describe dependencies and versions explicitly and produce enough metadata to repeat a run. Do not silently install packages from untrusted candidate configuration.

### 3. Isolated executor

Before running external code, design an isolation boundary that limits files, network, secrets, CPU, memory, and duration. Test the boundary against known escape techniques. A flag or worktree is not a sandbox.

### 4. Safe integration

Only after genuine isolation exists, evaluate optional pull request CI. It must read trusted configuration from the base, use minimal permissions, receive no secrets, and never approve or merge automatically.

### 5. Adapters and evidence

Add other frameworks only with explicit test-selection and result-interpretation rules. Keep reports deterministic and distinguish test outcomes from infrastructure errors.

### Current prototype acceptance criteria

- The same hash of the base test is used on both sides.
- The candidate cannot replace the file that is executed.
- The exact test name appears once in JUnit.
- Skip, timeout, absence, collection failure, and exit-code disagreement do not count as a fix.
- Paths outside the repository and symlinks are rejected.
- Temporary worktrees are removed after normal execution or errors.
- The interface clearly identifies unisolated local execution.
- CI tests the project without running on `pull_request` events.

## Measuring impact

Measure adoption by repositories running the tool, reproductions used in reviews, fixes accepted after validation, and review time saved. Stars and downloads signal reach, but do not replace evidence of use. The project makes no unmeasured impact claims.