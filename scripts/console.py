# Copyright 2026 langdock-model-configs contributors
"""Console output for contributor command-line tools."""

from typing import TextIO


def write_lines(stream: TextIO, lines: tuple[str, ...]) -> None:
    """Write complete lines to a console stream."""
    for line in lines:
        _ = stream.write(line)
