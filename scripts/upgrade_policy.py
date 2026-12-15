# Copyright 2026 langdock-model-configs contributors
"""Require explicit maintainer approval after upgrade checks pass."""

import argparse
import os
import re
import sys

from .console import write_lines

PUBLIC_APPROVAL = re.compile(
    r"https://github\.com/Vankog/langdock-model-configs/issues/\d+#issuecomment-\d+"
)


class PolicyArguments(argparse.Namespace):
    """Arguments accepted by the policy decision gate."""

    def __init__(self) -> None:
        """Initialize the optional approval reference."""
        super().__init__()
        self.approval_reference: str | None = None


def main(argv: list[str] | None = None) -> int:
    """Require an operator-supplied attestation before reporting review completion."""
    approval_help = "Manually verified by the operator to record approval."
    parser = argparse.ArgumentParser(
        description="Accept a public-comment URL as an operator attestation.",
        epilog="This tool does not verify the comment's existence, author, or content.",
    )
    _ = parser.add_argument(
        "--approval-reference",
        default=os.environ.get("APPROVAL_REFERENCE"),
        help=approval_help,
    )
    arguments = parser.parse_args(argv, namespace=PolicyArguments())
    if (
        arguments.approval_reference is None
        or PUBLIC_APPROVAL.fullmatch(arguments.approval_reference) is None
    ):
        message = """Policy decision pending: do not report the review complete.
A public approval reference is required; rerun with --approval-reference."""
        write_lines(sys.stderr, (message, "\n"))
        return 2
    write_lines(
        sys.stdout,
        (
            "Operator attestation: I manually verified the linked comment.\n",
            "It records maintainer approval.\n",
            f"Approval comment: {arguments.approval_reference}\n",
            "This tool does not verify the comment's existence, author, or content.\n",
            "No policy changes were applied.\n",
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
