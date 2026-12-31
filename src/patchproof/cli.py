"""Command-line entry point for PatchProof."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .outcomes import TestState, Verdict
from .verify import VerificationError, verify_pair


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="patchproof",
        description="Compare one trusted pytest reproducer across two Git commits.",
    )
    parser.add_argument("--version", action="version", version="PatchProof 0.1.0")
    commands = parser.add_subparsers(dest="command", required=True)
    verify = commands.add_parser(
        "verify",
        help=(
            "run a maintainer-controlled pytest reproducer "
            "on base and candidate commits"
        ),
    )
    verify.add_argument("--repo", default=".", help="path to the Git repository")
    verify.add_argument("--base", required=True, help="base commit or reference")
    verify.add_argument(
        "--candidate", required=True, help="candidate commit or reference"
    )
    verify.add_argument(
        "--case",
        required=True,
        help="Python reproducer path from the base commit, relative to the repo",
    )
    verify.add_argument(
        "--test-name",
        required=True,
        help="one exact, non-parameterized pytest function name, such as test_bug_123",
    )
    verify.add_argument(
        "--timeout",
        type=float,
        default=60.0,
        help="timeout per run in seconds (default: 60; maximum: 3600)",
    )
    verify.add_argument(
        "--unsafe-local",
        action="store_true",
        help=(
            "explicitly allow project code to run on this machine; "
            "this is not a sandbox"
        ),
    )
    verify.add_argument(
        "--json-report",
        type=Path,
        help="write a machine-readable report without raw test output",
    )
    return parser


def _label(state: TestState, timed_out: bool) -> str:
    if timed_out:
        return "TIMEOUT"
    return state.value.upper()


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    if args.command != "verify":
        parser.error("unknown command")
    if not args.unsafe_local:
        parser.error(
            "refusing to execute project code without --unsafe-local; "
            "the local runner is not a sandbox"
        )

    try:
        report = verify_pair(
            repository=args.repo,
            base_ref=args.base,
            candidate_ref=args.candidate,
            case_path=args.case,
            test_name=args.test_name,
            timeout_seconds=args.timeout,
            allow_unsafe_local=True,
        )
    except VerificationError as exc:
        print(f"PatchProof: {exc}", file=sys.stderr)
        return 2

    print("PatchProof local mode — code runs on this machine; not a sandbox.")
    base_label = _label(report.base.test_state, report.base.timed_out)
    print(f"Base      {report.base_commit[:12]}  {base_label}")
    print(
        f"Candidate {report.candidate_commit[:12]}  "
        f"{_label(report.candidate.test_state, report.candidate.timed_out)}"
    )
    print(f"Verdict   {report.verdict.value}")
    print(f"Reproducer SHA-256  {report.case_sha256}")

    if args.json_report:
        args.json_report.parent.mkdir(parents=True, exist_ok=True)
        args.json_report.write_text(report.to_json(), encoding="utf-8")
        print(f"Report    {args.json_report}")

    if report.verdict is Verdict.REPRODUCER_PASSES_AFTER_PATCH:
        return 0
    if report.verdict is Verdict.INCONCLUSIVE:
        return 2
    return 1
