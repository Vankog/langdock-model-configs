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
    """Refuse successful completion until a maintainer decision is recorded."""
    parser = argparse.ArgumentParser(
        description="Record that a maintainer approved the reviewed tool policy."
    )
    _ = parser.add_argument(
        "--approval-reference",
        default=os.environ.get("APPROVAL_REFERENCE"),
        help="public issue-comment URL recording the maintainer's approval",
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
