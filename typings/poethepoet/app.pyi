# Copyright 2026 langdock-model-configs contributors
from collections.abc import Sequence
from io import IOBase
from pathlib import Path
from typing import TextIO

class PoeThePoet:
    def __init__(
        self,
        cwd: Path | str | None = ...,
        output: TextIO | IOBase = ...,
    ) -> None: ...
    def __call__(
        self,
        cli_args: Sequence[str],
        internal: bool = ...,
    ) -> int: ...
