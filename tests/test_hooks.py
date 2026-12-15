# Copyright 2026 langdock-model-configs contributors
"""Verify Git's opt-in hooks at the contributor command seam."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(not (ROOT / ".git").exists(), reason="Git hooks are clone-only")
@pytest.mark.parametrize(
    ("hook", "gate"),
    [("pre-commit", "test"), ("pre-push", "audit")],
)
def test_hook_rejects_bad_snapshot_even_if_working_copy_passes(
    tmp_path: Path,
    hook: str,
    gate: str,
) -> None:
    """A later working-copy fix must not certify different staged or pushed content."""
    git = shutil.which("git")
    if git is None:
        pytest.fail("A contributor checkout needs Git on PATH", pytrace=False)
    repo = tmp_path / "contributor clone"
    repo.mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    uv = tools / "uv"
    _ = uv.write_text(
        """#!/bin/sh
case "$*" in
    *"poe $REJECT_GATE") cat uv.lock; grep -q good uv.lock;;
    *) exit 0;;
esac
""",
        encoding="utf-8",
        newline="\n",
    )
    uv.chmod(0o755)
    env = {
        key: value
        for key, value in os.environ.items()
        if key in {"SYSTEMROOT", "PATH", "PATHEXT", "TEMP", "TMP", "TMPDIR"}
    }
    env.update(
        PATH=os.pathsep.join((str(tools), os.environ["PATH"])),
        HOME=str(tmp_path),
        GIT_CONFIG_NOSYSTEM="1",
        REJECT_GATE=gate,
    )

    def run(
        *args: str,
        check: bool = True,
    ) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 - Resolved Git, fixture commands and data.
            [git, *args],
            cwd=repo,
            env=env,
            stdin=subprocess.DEVNULL,
            check=check,
            capture_output=True,
            text=True,
            timeout=30,
        )

    _ = run("init", "--quiet")
    _ = run("config", "core.hooksPath", str(ROOT / ".githooks"))
    _ = run("config", "user.name", "Fixture")
    _ = run("config", "user.email", "fixture@example.invalid")

    def snapshot() -> str:
        tree = run("write-tree").stdout.strip()
        return run("commit-tree", tree, "-m", "Fixture").stdout.strip()

    old_tip = snapshot()
    lock = repo / "uv.lock"
    _ = lock.write_text("bad snapshot\n", encoding="utf-8")
    _ = run("add", "uv.lock")
    new_tip = snapshot()
    _ = lock.write_text("good working copy\n", encoding="utf-8")
    if hook == "pre-push":
        _ = run("add", "uv.lock")
    stdin = repo / "updates"
    _ = stdin.write_text(
        f"refs/heads/topic {new_tip} refs/heads/topic {old_tip}\n",
        encoding="utf-8",
    )
    args = ["--to-stdin", str(stdin)] if hook == "pre-push" else []
    result = run("hook", "run", *args, hook, check=False)
    assert "bad snapshot" in result.stdout + result.stderr
    assert result.returncode != 0
