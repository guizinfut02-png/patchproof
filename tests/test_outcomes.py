import math

import pytest

from patchproof import RunResult, TestState, Verdict, classify


def run(
    test_state: TestState,
    exit_code: int | None,
    *,
    timed_out: bool = False,
    error: str | None = None,
) -> RunResult:
    return RunResult(
        test_state=test_state,
        exit_code=exit_code,
        duration_seconds=0.25,
        timed_out=timed_out,
        error=error,
    )


@pytest.mark.parametrize(
    ("base", "candidate", "expected"),
    [
        (
            run(TestState.FAILED, 1),
            run(TestState.PASSED, 0),
            Verdict.REPRODUCER_PASSES_AFTER_PATCH,
        ),
        (
            run(TestState.PASSED, 0),
            run(TestState.PASSED, 0),
            Verdict.REPRODUCER_PASSES_ON_BOTH,
        ),
        (
            run(TestState.FAILED, 1),
            run(TestState.FAILED, 1),
            Verdict.REPRODUCER_FAILS_ON_BOTH,
        ),
        (
            run(TestState.PASSED, 0),
            run(TestState.FAILED, 1),
            Verdict.PATCH_INTRODUCES_FAILURE,
        ),
    ],
)
def test_classifies_specific_test_outcomes(
    base: RunResult,
    candidate: RunResult,
    expected: Verdict,
) -> None:
    assert classify(base, candidate) is expected


@pytest.mark.parametrize(
    "result",
    [
        run(TestState.SKIPPED, 0),
        run(TestState.NOT_RUN, 5, error="test was not collected"),
        run(TestState.ERROR, 1, error="pytest setup failed"),
        run(TestState.NOT_RUN, None, timed_out=True),
        run(TestState.PASSED, 1, error="pytest exit code disagrees with JUnit"),
    ],
)
def test_ambiguous_or_non_test_results_are_inconclusive(result: RunResult) -> None:
    assert classify(result, run(TestState.PASSED, 0)) is Verdict.INCONCLUSIVE


@pytest.mark.parametrize("duration", [-0.1, math.nan, math.inf, -math.inf])
def test_rejects_invalid_durations(duration: float) -> None:
    with pytest.raises(ValueError, match="finite and non-negative"):
        RunResult(TestState.PASSED, 0, duration)


def test_rejects_boolean_as_exit_code() -> None:
    with pytest.raises(TypeError, match="exit_code"):
        RunResult(TestState.PASSED, True, 0.1)


def test_rejects_empty_error_message() -> None:
    with pytest.raises(ValueError, match="non-empty"):
        RunResult(TestState.ERROR, None, 0.1, error="")
