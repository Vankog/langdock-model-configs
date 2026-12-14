# Copyright 2026 langdock-model-configs contributors
"""Command-line interface for langdock-model-configs."""

import argparse
from importlib.metadata import version


def main() -> None:
    """Parse the command line, writing help or the installed version on request."""
    distribution = "langdock-model-configs"
    parser = argparse.ArgumentParser(
        prog=distribution,
        description="A command-line tool for Langdock model configurations in VS Code.",
    )
    _ = parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version(distribution)}",
    )
    _ = parser.parse_args()
