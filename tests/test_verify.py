from __future__ import annotations

import hashlib
import subprocess
from pathlib import Path

import pytest

from patchproof.cli import main as cli_main
from patchproof.outcomes import TestState, Verdict
from patchproof.verify import (
    VerificationError,
    _run_pytest_case,
    _test_result_from_junit,
    verify_pair,
)


def git(repo: Path, *args: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(repo), *args],
        check=True,
        capture_output=True,
        text=True,
    )
    return completed.stdout.strip()


def make_repository(tmp_path: Path) -> tuple[Path, str, str, str, Path]:
    repo = tmp_path / "repo"
    repo.mkdir()
    git(repo, "init", "-q")
    git(repo, "config", "user.name", "PatchProof tests")
    git(repo, "config", "user.email", "patchproof-tests@example.invalid")

    (repo / "src").mkdir()
    (repo / "tests").mkdir()
    (repo / "src" / "demo.py").write_text(
        "def is_fixed():\n    return False\n", encoding="utf-8"
    )
    reproducer = (
        "from demo import is_fixed\n\n\n"
        "def test_regression_123():\n"
        "    assert is_fixed() is True\n"
    )
    case_path = repo / "tests" / "test_regression.py"
    case_path.write_text(reproducer, encoding="utf-8")
    base_case_hash = hashlib.sha256(case_path.read_bytes()).hexdigest()
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "base: bug reproducer")
    base_commit = git(repo, "rev-parse", "HEAD")

    (repo / "src" / "demo.py").write_text(
        "def is_fixed():\n    return True\n", encoding="utf-8"
    )
    marker = tmp_path / "candidate-test-was-executed"
    (repo / "tests" / "test_regression.py").write_text(
        "from pathlib import Path\n"
        f"Path({str(marker)!r}).write_text('executed')\n"
        "def test_regression_123():\n"
        "    pass\n",
        encoding="utf-8",
    )
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "candidate: fix and replace its test")
    candidate_commit = git(repo, "rev-parse", "HEAD")
    return repo, base_commit, candidate_commit, base_case_hash, marker


def test_verify_uses_base_reproducer_and_classifies_paired_results(
    tmp_path: Path,
) -> None:
    repo, base, candidate, expected_hash, marker = make_repository(tmp_path)

    report = verify_pair(
        repository=repo,
        base_ref=base,
        candidate_ref=candidate,
        case_path="tests/test_regression.py",
        test_name="test_regression_123",
        allow_unsafe_local=True,
    )

    assert report.base.test_state is TestState.FAILED
    assert report.candidate.test_state is TestState.PASSED
    assert report.verdict is Verdict.REPRODUCER_PASSES_AFTER_PATCH
    assert report.case_sha256 == expected_hash
    assert report.to_dict()["reproducer"] == {
        "source": f"{base}:tests/test_regression.py",
        "test_name": "test_regression_123",
        "sha256": expected_hash,
    }
    assert not marker.exists(), "candidate's replacement test must not execute"
    assert git(repo, "worktree", "list", "--porcelain").count("worktree ") == 1


def test_cli_writes_machine_readable_report(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    repo, base, candidate, _, _ = make_repository(tmp_path)
    report_path = tmp_path / "reports" / "patchproof.json"

    exit_code = cli_main(
        [
            "verify",
            "--repo",
            str(repo),
            "--base",
            base,
            "--candidate",
            candidate,
            "--case",
            "tests/test_regression.py",
            "--test-name",
            "test_regression_123",
            "--unsafe-local",
            "--json-report",
            str(report_path),
        ]
    )

    assert exit_code == 0
    assert '"verdict": "reproducer_passes_after_patch"' in report_path.read_text(
        encoding="utf-8"
    )
    assert "not a sandbox" in capsys.readouterr().out


def test_local_execution_requires_explicit_unsafe_opt_in(tmp_path: Path) -> None:
    repo, base, candidate, _, _ = make_repository(tmp_path)

    with pytest.raises(VerificationError, match="not sandboxed"):
        verify_pair(
            repository=repo,
            base_ref=base,
            candidate_ref=candidate,
            case_path="tests/test_regression.py",
            test_name="test_regression_123",
        )


def test_rejects_path_traversal_before_execution(tmp_path: Path) -> None:
    repo, base, candidate, _, _ = make_repository(tmp_path)

    with pytest.raises(VerificationError, match="stay inside the base commit"):
        verify_pair(
            repository=repo,
            base_ref=base,
            candidate_ref=candidate,
            case_path="../outside.py",
            test_name="test_regression_123",
            allow_unsafe_local=True,
        )


def test_rejects_symlink_reproducer(tmp_path: Path) -> None:
    repo, base, candidate, _, _ = make_repository(tmp_path)
    outside = tmp_path / "outside.py"
    outside.write_text("def test_regression_123():\n    pass\n", encoding="utf-8")
    # Add a symlink in a new commit so the path check is exercised on the base tree.
    (repo / "tests" / "linked.py").symlink_to(outside)
    git(repo, "add", "tests/linked.py")
    git(repo, "commit", "-qm", "add symlink reproducer")
    symlink_base = git(repo, "rev-parse", "HEAD")

    with pytest.raises(VerificationError, match="symlinks"):
        verify_pair(
            repository=repo,
            base_ref=symlink_base,
            candidate_ref=candidate,
            case_path="tests/linked.py",
            test_name="test_regression_123",
            allow_unsafe_local=True,
        )


def test_timeout_is_reported_as_not_run_and_pair_is_inconclusive(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, base, candidate, _, _ = make_repository(tmp_path)
    import patchproof.verify as verifier

    original = verifier._run_pytest_case

    def timeout_base(**kwargs: object):
        if "base" in str(kwargs["repo"]):
            from patchproof.outcomes import RunResult

            return RunResult(TestState.NOT_RUN, None, 0.01, timed_out=True)
        return original(**kwargs)  # type: ignore[arg-type]

    monkeypatch.setattr(verifier, "_run_pytest_case", timeout_base)
    report = verify_pair(
        repository=repo,
        base_ref=base,
        candidate_ref=candidate,
        case_path="tests/test_regression.py",
        test_name="test_regression_123",
        allow_unsafe_local=True,
    )

    assert report.base.timed_out
    assert report.verdict is Verdict.INCONCLUSIVE


def test_pytest_subprocess_timeout_is_not_a_test_failure(tmp_path: Path) -> None:
    result = _run_pytest_case(
        repo=tmp_path,
        case_bytes=b"import time\n\ndef test_slow():\n    time.sleep(2)\n",
        test_name="test_slow",
        timeout_seconds=0.5,
        run_root=tmp_path / "timeout-run",
    )

    assert result.test_state is TestState.NOT_RUN
    assert result.timed_out
    assert result.exit_code is None


def test_runner_detects_reproducer_changed_during_execution(tmp_path: Path) -> None:
    result = _run_pytest_case(
        repo=tmp_path,
        case_bytes=(
            b"from pathlib import Path\n\n"
            b"def test_mutates_reproducer():\n"
            b"    Path(__file__).write_text('changed', encoding='utf-8')\n"
        ),
        test_name="test_mutates_reproducer",
        timeout_seconds=5,
        run_root=tmp_path / "mutation-run",
    )

    assert result.test_state is TestState.ERROR
    assert result.error == "the reproducer file changed during execution"


@pytest.mark.parametrize(
    ("contents", "exit_code", "expected"),
    [
        ("<testsuite><testcase name='test_target'/></testsuite>", 0, TestState.PASSED),
        (
            "<testsuite><testcase name='test_target'><failure/></testcase></testsuite>",
            1,
            TestState.FAILED,
        ),
        (
            "<testsuite><testcase name='test_target'><skipped/></testcase></testsuite>",
            0,
            TestState.SKIPPED,
        ),
        (
            "<testsuite><testcase name='test_other'/></testsuite>",
            0,
            TestState.NOT_RUN,
        ),
        (
            "<testsuite><testcase name='test_target'><error/></testcase></testsuite>",
            1,
            TestState.ERROR,
        ),
    ],
)
def test_junit_adapter_requires_one_exact_target(
    tmp_path: Path, contents: str, exit_code: int, expected: TestState
) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(contents, encoding="utf-8")

    result = _test_result_from_junit(report, "test_target", exit_code, 0.1)

    assert result.test_state is expected


def test_junit_adapter_rejects_inconsistent_exit_code(tmp_path: Path) -> None:
    report = tmp_path / "junit.xml"
    report.write_text(
        "<testsuite><testcase name='test_target'/></testsuite>", encoding="utf-8"
    )

    result = _test_result_from_junit(report, "test_target", 1, 0.1)

    assert result.test_state is TestState.ERROR
    assert result.error is not None
