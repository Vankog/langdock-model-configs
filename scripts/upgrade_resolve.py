# Copyright 2026 langdock-model-configs contributors
"""Print the manually selected uv dependency cutoff without changing files."""

import argparse
import re
import sys
from datetime import date, timedelta
from pathlib import Path

from .console import write_lines

INVALID_DATE = "use YYYY-MM-DD"


class ResolveArguments(argparse.Namespace):
    """Arguments accepted by the cutoff resolver."""

    def __init__(self) -> None:
        """Initialize the optional manually selected date."""
        super().__init__()
        self.date: date | None = None


def _selection_date(value: str) -> date:
    """Parse an explicit ISO calendar date."""
    try:
        parsed = date.fromisoformat(value)
    except ValueError as error:
        message = INVALID_DATE
        raise argparse.ArgumentTypeError(message) from error
    if parsed.isoformat() != value:
        message = INVALID_DATE
        raise argparse.ArgumentTypeError(message)
    return parsed


def _configured_cutoff() -> str | None:
    """Read the uv cutoff from the project's `[tool.uv]` table."""
    project_file = Path(__file__).resolve().parents[1] / "pyproject.toml"
    in_uv_table = False
    for line in project_file.read_text(encoding="utf-8").splitlines():
        entry = line.strip()
        if entry.startswith("[") and entry.endswith("]"):
            in_uv_table = entry == "[tool.uv]"
        elif in_uv_table:
            match = re.fullmatch(
                r'exclude-newer\s*=\s*"([^"]+)"',
                entry,
            )
            if match is not None:
                return match.group(1)
    return None


def main(argv: list[str] | None = None) -> int:
    """Verify the manually selected cutoff before any version resolution."""
    parser = argparse.ArgumentParser(
        description=(
            "Check the fixed four-day cutoff before manually resolving versions."
        )
    )
    _ = parser.add_argument(
        "--date",
        required=True,
        type=_selection_date,
        metavar="YYYY-MM-DD",
        help="the maintainer-selected dependency version selection date",
    )
    arguments = parser.parse_args(argv, namespace=ResolveArguments())
    if arguments.date is None:
        parser.error("--date is required")
    cutoff = arguments.date - timedelta(days=4)
    expected = f"{cutoff.isoformat()}T00:00:00Z"
    configured = _configured_cutoff()
    if configured != expected:
        write_lines(sys.stdout, (f'exclude-newer = "{expected}"\n',))
        message = (
            "The cutoff is not set to this selection date. Update it manually, "
            "then rerun this command before `uv lock --upgrade`."
        )
        write_lines(sys.stderr, (message, "\n"))
        write_lines(
            sys.stdout, ("No project file or lockfile was changed; uv did not run.\n",)
        )
        return 2
    write_lines(
        sys.stdout,
        (
            f"Verified the four-day cutoff: {expected}.\n",
            "The next step runs `uv lock --upgrade`.\n",
        ),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
