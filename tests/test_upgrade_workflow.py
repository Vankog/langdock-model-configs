# Copyright 2026 langdock-model-configs contributors
"""Verify the dependency-upgrade workflow through its command interface."""

from __future__ import annotations

import os
import re
from datetime import date, timedelta
from io import StringIO
from pathlib import Path

import pytest
from poethepoet.app import PoeThePoet

from scripts.upgrade_policy import main as policy_main

PROJECT_ROOT = Path(__file__).resolve().parents[1]
POLICY_PENDING = 2
CONTROLLED_FAILURE = 31
APPROVAL_REFERENCE = (
    "https://github.com/Vankog/langdock-model-configs/issues/6#issuecomment-123"
)


def _selection_date_for_configured_cutoff() -> str:
    configuration = (PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    cutoff_match = re.search(
        r'(?m)^exclude-newer\s*=\s*"(\d{4}-\d{2}-\d{2})T00:00:00Z"$',
        configuration,
    )
    assert cutoff_match is not None
    cutoff = date.fromisoformat(cutoff_match.group(1))
    return (cutoff + timedelta(days=4)).isoformat()


def test_policy_approval_requires_public_reference(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """A missing approval reference cannot complete the policy decision."""
    result = policy_main([])
    captured = capsys.readouterr()

    assert result == POLICY_PENDING
    assert "approval reference" in captured.err


def test_policy_help_describes_operator_attestation(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """CLI help makes clear what the approval reference does and does not prove."""
    with pytest.raises(SystemExit) as result:
        _ = policy_main(["--help"])
    assert result.value.code == 0
    help_text = capsys.readouterr().out.lower()

    assert "operator attestation" in help_text
    assert "manually verified by the operator" in help_text
    assert "does not verify the comment's existence, author, or content" in help_text


def test_documented_resolution_command_uses_frozen_lock_mode() -> None:
    """Deliberate resolution bypasses stale-lock checks, while review stays locked."""
    contributor_guide = (PROJECT_ROOT / "CONTRIBUTING.md").read_text(encoding="utf-8")
    resolve_commands = [
        line
        for line in contributor_guide.splitlines()
        if line.startswith("uv run ") and "poe upgrade-resolve --date " in line
    ]

    assert len(resolve_commands) == 1
    assert resolve_commands[0].startswith(
        "uv run --frozen --exact poe upgrade-resolve --date "
    )
    assert "uv run --locked poe upgrade-review" in contributor_guide


def _review_task(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    uv_exit_code: int,
    arguments: list[str],
) -> tuple[int, str]:
    tools = tmp_path / "tools"
    tools.mkdir()
    executables = (
        "uv",
        "ruff",
        "mypy",
        "ty",
        "basedpyright",
        "typos",
        "rumdl",
        "validate-pyproject",
        "yamllint",
        "pytest",
        "pip-audit",
    )
    for executable in executables:
        exit_code = uv_exit_code if executable == "uv" else 0
        if os.name == "nt":
            path = tools / f"{executable}.cmd"
            content = f"@echo off\necho controlled-{executable}\nexit /b {exit_code}\n"
        else:
            path = tools / executable
            content = (
                f"#!/bin/sh\nprintf '%s\\n' controlled-{executable}\nexit {exit_code}\n"
            )
        _ = path.write_text(content, encoding="utf-8", newline="\n")
        if os.name != "nt":
            path.chmod(0o755)

    monkeypatch.setenv(
        "PATH",
        os.pathsep.join((str(tools), os.environ["PATH"])),
    )
    output = StringIO()
    poe = PoeThePoet(cwd=PROJECT_ROOT, output=output)
    return poe(["upgrade-review", *arguments]), output.getvalue()


def _resolve_task(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    uv_exit_code: int,
    selection_date: str,
) -> tuple[int, str]:
    tools = tmp_path / "tools"
    tools.mkdir()
    if os.name == "nt":
        uv = tools / "uv.cmd"
        content = f"@echo off\necho controlled-uv\nexit /b {uv_exit_code}\n"
    else:
        uv = tools / "uv"
        content = f"#!/bin/sh\nprintf '%s\\n' controlled-uv\nexit {uv_exit_code}\n"
    _ = uv.write_text(content, encoding="utf-8", newline="\n")
    if os.name != "nt":
        uv.chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join((str(tools), os.environ["PATH"])))
    output = StringIO()
    poe = PoeThePoet(cwd=PROJECT_ROOT, output=output)
    return (
        poe(["upgrade-resolve", "--date", selection_date]),
        output.getvalue(),
    )


def test_resolve_runs_uv_after_the_cutoff_matches(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """A changed configured cutoff still reaches uv with a matching date."""
    status, output = _resolve_task(
        tmp_path,
        monkeypatch,
        uv_exit_code=0,
        selection_date=_selection_date_for_configured_cutoff(),
    )
    captured = capfd.readouterr()

    assert status == 0, output
    assert "controlled-uv" in output + captured.out


def test_resolve_propagates_uv_failure(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """A failed uv resolution is not presented as a completed upgrade."""
    status, output = _resolve_task(
        tmp_path,
        monkeypatch,
        uv_exit_code=CONTROLLED_FAILURE,
        selection_date=_selection_date_for_configured_cutoff(),
    )
    captured = capfd.readouterr()

    assert status == CONTROLLED_FAILURE
    assert "controlled-uv" in output + captured.out
    assert "resolved successfully" not in output + captured.out


def test_review_succeeds_after_checks_and_public_approval(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Only the fully verified and explicitly approved review completes."""
    status, output = _review_task(
        tmp_path,
        monkeypatch,
        uv_exit_code=0,
        arguments=["--approval-reference", APPROVAL_REFERENCE],
    )
    captured = capfd.readouterr()

    assert status == 0
    attestation = output + captured.out
    assert "Operator attestation" in attestation
    assert "manually verified" in attestation
    assert (
        "This tool does not verify the comment's existence, author, or content"
        in attestation
    )
    assert "controlled-uv" in captured.out
    assert "controlled-pip-audit" in captured.out


def test_review_propagates_a_failed_external_check(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """A failed lock check stops the review before policy approval can pass."""
    status, output = _review_task(
        tmp_path,
        monkeypatch,
        uv_exit_code=CONTROLLED_FAILURE,
        arguments=["--approval-reference", APPROVAL_REFERENCE],
    )
    captured = capfd.readouterr()

    assert status == CONTROLLED_FAILURE
    assert "controlled-uv" in output + captured.out
    assert "Maintainer approval acknowledged" not in output + captured.out


def test_review_stays_pending_without_maintainer_approval(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
) -> None:
    """Passing checks alone cannot turn an unapproved policy into success."""
    status, output = _review_task(
        tmp_path,
        monkeypatch,
        uv_exit_code=0,
        arguments=[],
    )
    captured = capfd.readouterr()

    assert status == POLICY_PENDING
    assert "Policy decision pending" in output + captured.err
    assert "Maintainer approval acknowledged" not in output + captured.out
