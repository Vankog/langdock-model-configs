"""Command-line interface for langdock-model-configs."""

import argparse
from importlib.metadata import version


def main() -> None:
    distribution = "langdock-model-configs"
    parser = argparse.ArgumentParser(
        prog=distribution,
        description="A command-line tool for Langdock model configurations in VS Code.",
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {version(distribution)}",
    )
    parser.parse_args()
