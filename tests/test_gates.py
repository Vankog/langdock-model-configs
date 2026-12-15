# Copyright 2026 langdock-model-configs contributors
"""Exercise contributor gates with controlled, offline external commands."""

import os
import subprocess
import sys
from pathlib import Path

import pytest

TOOL_FAILURE = 31


@pytest.mark.parametrize(
    ("gate", "failing_tool"),
    [("static", "ty"), ("test", "pytest")],
)
def test_tool_failure_blocks_the_gate(
    tmp_path: Path,
    gate: str,
    failing_tool: str,
) -> None:
    """A contributor sees the failing tool's diagnostic and a rejected gate."""
    for tool in (
        "ruff",
        "mypy",
        "ty",
        "basedpyright",
        "typos",
        "rumdl",
        "validate-pyproject",
        "yamllint",
        "pytest",
    ):
        status = TOOL_FAILURE if tool == failing_tool else 0
        if os.name == "nt":
            stub = tmp_path / f"{tool}.cmd"
            body = f"@echo diagnostic-from-{tool}\n@exit /b {status}\n"
        else:
            stub = tmp_path / tool
            body = f"#!/bin/sh\necho diagnostic-from-{tool}\nexit {status}\n"
        _ = stub.write_text(body, encoding="utf-8")
        stub.chmod(0o755)
    result = subprocess.run(  # noqa: S603 - Current Python, fixed module and test gates.
        [sys.executable, "-m", "poethepoet", gate],
        cwd=Path(__file__).resolve().parents[1],
        env={
            **{k: v for k, v in os.environ.items() if k in {"SYSTEMROOT", "PATHEXT"}},
            "PATH": str(tmp_path),
        },
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert f"diagnostic-from-{failing_tool}" in result.stdout + result.stderr
    assert result.returncode == TOOL_FAILURE
