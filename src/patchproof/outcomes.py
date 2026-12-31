"""Classification rules for paired, specifically identified test runs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum


class TestState(StrEnum):
    """Outcome parsed for the one maintainer-selected test case."""

    __test__ = False

    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    NOT_RUN = "not_run"
    ERROR = "error"


class Verdict(StrEnum):
    """Observed result of running the same reproducer on two revisions."""

    REPRODUCER_PASSES_AFTER_PATCH = "reproducer_passes_after_patch"
    REPRODUCER_PASSES_ON_BOTH = "reproducer_passes_on_both"
    REPRODUCER_FAILS_ON_BOTH = "reproducer_fails_on_both"
    PATCH_INTRODUCES_FAILURE = "patch_introduces_failure"
    INCONCLUSIVE = "inconclusive"


@dataclass(frozen=True, slots=True)
class RunResult:
    """Result metadata; raw test output is deliberately not persisted."""

    test_state: TestState
    exit_code: int | None
    duration_seconds: float
    timed_out: bool = False
    error: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.test_state, TestState):
            raise TypeError("test_state must be a TestState")
        if self.exit_code is not None and type(self.exit_code) is not int:
            raise TypeError("exit_code must be an integer or None")
        if not math.isfinite(self.duration_seconds) or self.duration_seconds < 0:
            raise ValueError("duration_seconds must be finite and non-negative")
        if type(self.timed_out) is not bool:
            raise TypeError("timed_out must be a bool")
        if self.error is not None and not isinstance(self.error, str):
            raise TypeError("error must be a string or None")
        if self.error == "":
            raise ValueError("error must be non-empty when provided")

    @property
    def is_reliable_test_result(self) -> bool:
        """Return whether the selected test has a consistent pass/fail result."""
        if self.timed_out or self.error is not None or self.exit_code is None:
            return False
        if self.test_state is TestState.PASSED:
            return self.exit_code == 0
        if self.test_state is TestState.FAILED:
            return self.exit_code != 0
        return False

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-safe representation without raw process output."""
        return {
            "test_state": self.test_state.value,
            "exit_code": self.exit_code,
            "duration_seconds": round(self.duration_seconds, 4),
            "timed_out": self.timed_out,
            "error": self.error,
        }


def classify(base: RunResult, candidate: RunResult) -> Verdict:
    """Classify explicit results for the same test, never raw exit codes alone."""
    if not base.is_reliable_test_result or not candidate.is_reliable_test_result:
        return Verdict.INCONCLUSIVE

    base_passed = base.test_state is TestState.PASSED
    candidate_passed = candidate.test_state is TestState.PASSED

    if base_passed and candidate_passed:
        return Verdict.REPRODUCER_PASSES_ON_BOTH
    if not base_passed and candidate_passed:
        return Verdict.REPRODUCER_PASSES_AFTER_PATCH
    if not base_passed and not candidate_passed:
        return Verdict.REPRODUCER_FAILS_ON_BOTH
    return Verdict.PATCH_INTRODUCES_FAILURE
