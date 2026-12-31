"""PatchProof: reproducible evidence for software fixes."""

from .outcomes import RunResult, TestState, Verdict, classify
from .verify import PairReport, VerificationError, verify_pair

__all__ = [
    "PairReport",
    "RunResult",
    "TestState",
    "Verdict",
    "VerificationError",
    "classify",
    "verify_pair",
]
