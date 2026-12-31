"""Local verifier for one maintainer-controlled pytest reproducer.

This module intentionally does not claim to sandbox the code under test.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import platform
import re
import site
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from xml.etree import ElementTree

from .outcomes import RunResult, TestState, Verdict, classify


class VerificationError(ValueError):
    """Raised when the requested comparison cannot be run safely or clearly."""


@dataclass(frozen=True, slots=True)
class PairReport:
    """Stable summary for the base-versus-candidate comparison."""

    created_at_utc: str
    repository: str
    base_ref: str
    base_commit: str
    candidate_ref: str
    candidate_commit: str
    case_path: str
    test_name: str
    case_sha256: str
    python_version: str
    pytest_version: str
    base: RunResult
    candidate: RunResult
    verdict: Verdict

    def to_dict(self) -> dict[str, object]:
        return {
            "schema_version": 1,
            "tool": "PatchProof",
            "created_at_utc": self.created_at_utc,
            "execution_mode": "local_unisolated",
            "repository": self.repository,
            "base": {
                "reference": self.base_ref,
                "commit": self.base_commit,
                "run": self.base.to_dict(),
            },
            "candidate": {
                "reference": self.candidate_ref,
                "commit": self.candidate_commit,
                "run": self.candidate.to_dict(),
            },
            "reproducer": {
                "source": f"{self.base_commit}:{self.case_path}",
                "test_name": self.test_name,
                "sha256": self.case_sha256,
            },
            "runtime": {
                "python": self.python_version,
                "pytest": self.pytest_version,
                "plugins_autoload": False,
                "conftest": False,
            },
            "verdict": self.verdict.value,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2, ensure_ascii=False) + "\n"


def _git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        check=False,
        text=True,
    )
    if completed.returncode != 0:
        operation = args[0] if args else "command"
        raise VerificationError(f"Git operation failed: {operation}")
    return completed.stdout.strip()


def _resolve_commit(repo: Path, reference: str) -> str:
    if not reference or reference.startswith("-"):
        raise VerificationError("Git references must be non-empty commit references")
    return _git(
        repo,
        "rev-parse",
        "--verify",
        "--end-of-options",
        f"{reference}^{{commit}}",
    )


def _safe_case_file(repo: Path, relative: str) -> Path:
    if not relative or "\\" in relative:
        raise VerificationError("The reproducer path must be a relative POSIX path")
    parsed = PurePosixPath(relative)
    if parsed.is_absolute() or not parsed.parts or ".." in parsed.parts:
        raise VerificationError("The reproducer path must stay inside the base commit")
    if not parsed.name.endswith(".py"):
        raise VerificationError("The first adapter accepts a Python reproducer file")

    root = repo.resolve()
    candidate = root.joinpath(*parsed.parts)
    current = root
    for part in parsed.parts:
        current = current / part
        if current.is_symlink():
            raise VerificationError("The reproducer path cannot contain symlinks")
    if not candidate.resolve().is_relative_to(root):
        raise VerificationError("The reproducer path must stay inside the base commit")
    if not candidate.is_file():
        raise VerificationError("The reproducer file does not exist in the base commit")
    return candidate


def _test_result_from_junit(
    report_path: Path,
    test_name: str,
    exit_code: int,
    duration: float,
) -> RunResult:
    if not report_path.is_file():
        return RunResult(
            TestState.ERROR,
            exit_code,
            duration,
            error="pytest did not produce a JUnit report",
        )
    try:
        root = ElementTree.parse(report_path).getroot()
    except (ElementTree.ParseError, OSError):
        return RunResult(
            TestState.ERROR,
            exit_code,
            duration,
            error="pytest produced an unreadable JUnit report",
        )

    cases = root.findall(".//testcase")
    if len(cases) != 1 or cases[0].get("name") != test_name:
        return RunResult(
            TestState.NOT_RUN,
            exit_code,
            duration,
            error="the exact requested test was not run once",
        )

    case = cases[0]
    if case.find("error") is not None:
        state = TestState.ERROR
        message = "the pytest target raised an execution error"
    elif case.find("skipped") is not None:
        state = TestState.SKIPPED
        message = None
    elif case.find("failure") is not None:
        state = TestState.FAILED
        message = None
    else:
        state = TestState.PASSED
        message = None

    if state is TestState.PASSED and exit_code != 0:
        state = TestState.ERROR
        message = (
            "pytest exited unsuccessfully although the target is reported as passed"
        )
    elif state is TestState.FAILED and exit_code == 0:
        state = TestState.ERROR
        message = "pytest exited successfully although the target is reported as failed"

    return RunResult(state, exit_code, duration, error=message)


def _run_pytest_case(
    *,
    repo: Path,
    case_bytes: bytes,
    test_name: str,
    timeout_seconds: float,
    run_root: Path,
) -> RunResult:
    run_root.mkdir(parents=True, exist_ok=False)
    case_file = run_root / "test_patchproof_reproducer.py"
    config_file = run_root / "pytest.ini"
    report_file = run_root / "junit.xml"
    case_file.write_bytes(case_bytes)
    config_file.write_text("[pytest]\n", encoding="utf-8")
    case_hash = hashlib.sha256(case_file.read_bytes()).hexdigest()

    installed_package_paths = [*site.getsitepackages(), site.getusersitepackages()]
    bootstrap = (
        "import sys\n"
        f"sys.path[:0] = {installed_package_paths!r}\n"
        "import pytest\n"
        f"sys.path.insert(0, {str(repo / 'src')!r})\n"
        f"sys.path.insert(0, {str(repo)!r})\n"
        "raise SystemExit(pytest.main(sys.argv[1:]))\n"
    )
    pytest_args = [
        "-q",
        "--noconftest",
        "-p",
        "no:cacheprovider",
        "-c",
        str(config_file),
        "--rootdir",
        str(run_root),
        f"--junitxml={report_file}",
        f"{case_file}::{test_name}",
    ]
    # -I omits ambient Python paths; bootstrap explicitly restores only the
    # interpreter's standard package directories so pytest remains available.
    command = [sys.executable, "-I", "-c", bootstrap, *pytest_args]
    home = run_root / "home"
    temp = run_root / "tmp"
    home.mkdir()
    temp.mkdir()
    env = {
        key: os.environ[key]
        for key in ("PATH", "SYSTEMROOT", "WINDIR", "PATHEXT", "COMSPEC")
        if key in os.environ
    }
    env.update(
        {
            "HOME": str(home),
            "USERPROFILE": str(home),
            "TMP": str(temp),
            "TEMP": str(temp),
            "TMPDIR": str(temp),
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
    )

    started = time.monotonic()
    try:
        completed = subprocess.run(
            command,
            cwd=run_root,
            env=env,
            capture_output=True,
            check=False,
            timeout=timeout_seconds,
            text=True,
        )
    except subprocess.TimeoutExpired:
        return RunResult(
            TestState.NOT_RUN,
            None,
            time.monotonic() - started,
            timed_out=True,
        )
    except OSError:
        return RunResult(
            TestState.ERROR,
            None,
            time.monotonic() - started,
            error="could not start the pytest process",
        )

    duration = time.monotonic() - started
    if hashlib.sha256(case_file.read_bytes()).hexdigest() != case_hash:
        return RunResult(
            TestState.ERROR,
            completed.returncode,
            duration,
            error="the reproducer file changed during execution",
        )
    return _test_result_from_junit(
        report_file,
        test_name,
        completed.returncode,
        duration,
    )


def _remove_worktree(repo: Path, path: Path) -> None:
    subprocess.run(
        ["git", "-C", str(repo), "worktree", "remove", "--force", str(path)],
        capture_output=True,
        check=False,
        text=True,
    )


def verify_pair(
    *,
    repository: str | Path,
    base_ref: str,
    candidate_ref: str,
    case_path: str,
    test_name: str,
    timeout_seconds: float = 60.0,
    allow_unsafe_local: bool = False,
) -> PairReport:
    """Run one base-controlled pytest case on two commits in local worktrees.

    This mode executes the project code on the current machine. The explicit
    opt-in prevents accidental execution, but it is not an isolation boundary.
    """
    if not allow_unsafe_local:
        raise VerificationError(
            "local execution is not sandboxed; pass allow_unsafe_local=True only "
            "for code you trust"
        )
    if not re.fullmatch(r"test_[A-Za-z0-9_]+", test_name):
        raise VerificationError(
            "test_name must be one non-parameterized pytest function"
        )
    if not 0 < timeout_seconds <= 3600:
        raise VerificationError(
            "timeout_seconds must be greater than 0 and at most 3600"
        )

    start_path = Path(repository).resolve()
    repo_root = Path(_git(start_path, "rev-parse", "--show-toplevel")).resolve()
    base_commit = _resolve_commit(repo_root, base_ref)
    candidate_commit = _resolve_commit(repo_root, candidate_ref)
    try:
        pytest_version = importlib.metadata.version("pytest")
    except importlib.metadata.PackageNotFoundError as exc:
        raise VerificationError(
            "pytest must be installed in the active Python environment"
        ) from exc

    with tempfile.TemporaryDirectory(prefix="patchproof-") as temporary:
        temp_root = Path(temporary)
        base_worktree = temp_root / "base"
        candidate_worktree = temp_root / "candidate"
        added: list[Path] = []
        try:
            _git(
                repo_root,
                "worktree",
                "add",
                "--detach",
                str(base_worktree),
                base_commit,
            )
            added.append(base_worktree)
            _git(
                repo_root,
                "worktree",
                "add",
                "--detach",
                str(candidate_worktree),
                candidate_commit,
            )
            added.append(candidate_worktree)

            source = _safe_case_file(base_worktree, case_path)
            case_bytes = source.read_bytes()
            if not case_bytes.strip():
                raise VerificationError("the reproducer file cannot be empty")
            case_hash = hashlib.sha256(case_bytes).hexdigest()

            base_result = _run_pytest_case(
                repo=base_worktree,
                case_bytes=case_bytes,
                test_name=test_name,
                timeout_seconds=timeout_seconds,
                run_root=temp_root / "run-base",
            )
            candidate_result = _run_pytest_case(
                repo=candidate_worktree,
                case_bytes=case_bytes,
                test_name=test_name,
                timeout_seconds=timeout_seconds,
                run_root=temp_root / "run-candidate",
            )
            verdict = classify(base_result, candidate_result)
        finally:
            for worktree in reversed(added):
                _remove_worktree(repo_root, worktree)

    return PairReport(
        created_at_utc=datetime.now(UTC).isoformat(),
        repository=str(repo_root),
        base_ref=base_ref,
        base_commit=base_commit,
        candidate_ref=candidate_ref,
        candidate_commit=candidate_commit,
        case_path=case_path,
        test_name=test_name,
        case_sha256=case_hash,
        python_version=platform.python_version(),
        pytest_version=pytest_version,
        base=base_result,
        candidate=candidate_result,
        verdict=verdict,
    )
