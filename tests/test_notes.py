# Copyright 2026 langdock-model-configs contributors
"""Exercise the documented release-note handoff commands."""

from hashlib import sha256
from pathlib import Path

import pytest
from click.testing import CliRunner

from tools.notes import notes

HANDOFF = Path("handoff.md")
FRAGMENTS = Path("changes")
SYNC = FRAGMENTS / "2.feature.md"
ISSUE_LINK = (
    "[Vankog/langdock-model-configs#2]"
    "(https://github.com/Vankog/langdock-model-configs/issues/2)"
)
TICKET_LINK = (
    "[Vankog/langdock-model-configs#7]"
    "(https://github.com/Vankog/langdock-model-configs/issues/7)"
)


def _runner(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> CliRunner:
    """Use the project's Towncrier configuration with synthetic notes."""
    config = Path(__file__).resolve().parents[1] / "pyproject.toml"
    _ = (tmp_path / "pyproject.toml").write_bytes(config.read_bytes())
    (tmp_path / FRAGMENTS).mkdir()
    monkeypatch.chdir(tmp_path)
    return CliRunner(catch_exceptions=False)


def test_add_creates_one_feature_fragment_and_check_accepts_evidence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Add creates one canonical note whose rendered link passes the gate."""
    runner = _runner(tmp_path, monkeypatch)
    result = runner.invoke(
        notes,
        ["guide", str(HANDOFF), "--ticket", "7"],
        input="add\n2\nAdd a new capability.\n",
    )
    assert result.exit_code == 0, result.output
    assert (FRAGMENTS / "2.feature.md").read_text(encoding="utf-8").strip() == (
        "Add a new capability."
    )
    assert ISSUE_LINK in HANDOFF.read_text(encoding="utf-8")
    assert "Add a new capability." in result.output

    check = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert check.exit_code == 0, check.output
    assert ISSUE_LINK in check.output


@pytest.mark.parametrize("heading", ["# Validation", "## Validation", "### Validation"])
def test_check_stops_release_record_at_same_or_higher_heading(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    heading: str,
) -> None:
    """Later handoff sections do not become release-note evidence fields."""
    runner = _runner(tmp_path, monkeypatch)
    _ = SYNC.write_text("Add a Sync capability.\n", encoding="utf-8")
    evidence = sha256(SYNC.read_bytes()).hexdigest()
    _ = HANDOFF.write_text(
        "\n".join(
            [
                "### Release note",
                "",
                "Release note: add",
                f"Ticket: {TICKET_LINK}",
                f"Issue: {ISSUE_LINK}",
                "Fragment: `changes/2.feature.md`",
                "Before SHA-256: `absent`",
                f"After SHA-256: `{evidence}`",
                "",
                heading,
                "",
                "Command: `uv run --offline --locked poe test`",
                "",
            ],
        ),
        encoding="utf-8",
    )

    result = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert result.exit_code == 0, result.output
    assert "Verified `add` evidence" in result.output


def test_add_refuses_a_second_fragment_for_the_same_issue(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Add cannot create a duplicate when the issue already has a note."""
    runner = _runner(tmp_path, monkeypatch)
    _ = (FRAGMENTS / "2.feature.md").write_text(
        "Keep this existing capability.\n",
        encoding="utf-8",
    )

    result = runner.invoke(
        notes,
        ["guide", str(HANDOFF), "--ticket", "7"],
        input="add\n2\nAn accidental duplicate.\n",
    )

    assert result.exit_code != 0
    assert "already has an unreleased feature fragment" in result.output
    assert list(FRAGMENTS.iterdir()) == [FRAGMENTS / "2.feature.md"]
    assert "An accidental duplicate." not in (FRAGMENTS / "2.feature.md").read_text(
        encoding="utf-8"
    )


def test_add_works_before_the_first_changes_directory_exists(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The first feature fragment can bootstrap an empty release-note tree."""
    runner = _runner(tmp_path, monkeypatch)
    FRAGMENTS.rmdir()

    result = runner.invoke(
        notes,
        ["guide", str(HANDOFF), "--ticket", "7"],
        input="add\n2\nAdd a new capability.\n",
    )

    assert result.exit_code == 0, result.output
    assert (FRAGMENTS / "2.feature.md").is_file()


def test_update_rewrites_the_selected_fragment_in_place(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Update replaces the selected note and records before/after evidence."""
    runner = _runner(tmp_path, monkeypatch)
    _ = SYNC.write_text("Add the first Sync capability.\n", encoding="utf-8")
    before = sha256(SYNC.read_bytes()).hexdigest()

    result = runner.invoke(
        notes,
        ["guide", str(HANDOFF), "--ticket", "7"],
        input="update\n2.feature.md\nAdd the complete Sync capability.\n",
    )

    assert result.exit_code == 0, result.output
    assert list(FRAGMENTS.iterdir()) == [SYNC]
    assert SYNC.read_text(encoding="utf-8").strip() == (
        "Add the complete Sync capability."
    )
    handoff = HANDOFF.read_text(encoding="utf-8")
    assert ISSUE_LINK in handoff
    assert before in handoff
    assert sha256(SYNC.read_bytes()).hexdigest() in handoff

    check = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert check.exit_code == 0, check.output


def test_no_note_records_reason_without_creating_changelog_noise(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A justified omission is recorded in the handoff, not in changes/."""
    runner = _runner(tmp_path, monkeypatch)
    result = runner.invoke(
        notes,
        ["guide", str(HANDOFF), "--ticket", "7"],
        input="no-note\nContributor tooling only.\n",
    )

    assert result.exit_code == 0, result.output
    assert "Release note: no-note" in HANDOFF.read_text(encoding="utf-8")
    assert "Contributor tooling only." in HANDOFF.read_text(encoding="utf-8")
    assert list(FRAGMENTS.iterdir()) == []

    check = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert check.exit_code == 0, check.output
    assert "Contributor tooling only." in check.output


def test_no_note_requires_a_reason_before_recording_the_decision(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An empty omission reason cannot produce a handoff decision."""
    runner = _runner(tmp_path, monkeypatch)
    result = runner.invoke(
        notes,
        ["guide", str(HANDOFF), "--ticket", "7"],
        input="no-note\n\n",
    )

    assert result.exit_code != 0
    assert "A no-note decision needs a reason" in result.output
    assert not HANDOFF.exists()


def test_noninteractive_check_rejects_missing_handoff_evidence(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The completion gate fails with guidance and does not prompt."""
    runner = _runner(tmp_path, monkeypatch)
    result = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert result.exit_code != 0
    assert "Run `uv run --locked python tools/notes.py guide" in result.output


def test_gate_rejects_a_fragment_without_a_public_issue_reference(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fragment evidence without the canonical public issue link is rejected."""
    runner = _runner(tmp_path, monkeypatch)
    _ = SYNC.write_text("Add a Sync capability.\n", encoding="utf-8")
    _ = HANDOFF.write_text(
        "\n".join(
            [
                "### Release note",
                "",
                "Release note: add",
                f"Ticket: {TICKET_LINK}",
                "Issue: `2`",
                "Fragment: `changes/2.feature.md`",
                "Before SHA-256: `absent`",
                f"After SHA-256: `{sha256(SYNC.read_bytes()).hexdigest()}`",
                "",
            ],
        ),
        encoding="utf-8",
    )

    result = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert result.exit_code != 0
    assert "fully qualified public issue link" in result.output


def test_gate_rejects_a_towncrier_draft_without_a_public_issue_link(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The completion gate checks the link that Towncrier actually renders."""
    runner = _runner(tmp_path, monkeypatch)
    _ = SYNC.write_text("Add a Sync capability.\n", encoding="utf-8")
    evidence = sha256(SYNC.read_bytes()).hexdigest()
    _ = HANDOFF.write_text(
        "\n".join(
            [
                "### Release note",
                "",
                "Release note: add",
                f"Ticket: {TICKET_LINK}",
                f"Issue: {ISSUE_LINK}",
                "Fragment: `changes/2.feature.md`",
                "Before SHA-256: `absent`",
                f"After SHA-256: `{evidence}`",
                "",
            ],
        ),
        encoding="utf-8",
    )
    configuration = Path("pyproject.toml")
    content = configuration.read_text(encoding="utf-8")
    _ = configuration.write_text(
        content.replace(
            'issue_format = "',
            'issue_format = "#{issue}" # ',
            1,
        ),
        encoding="utf-8",
    )

    result = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert result.exit_code != 0
    assert "Towncrier did not render the fully qualified public issue link" in (
        result.output
    )


@pytest.mark.parametrize("filename", ["+orphan.feature.md", "2.misc.md"])
def test_gate_rejects_orphan_and_misc_fragments(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    filename: str,
) -> None:
    """Orphan or maintenance-only fragments are outside pre-1.0 policy."""
    runner = _runner(tmp_path, monkeypatch)
    _ = (FRAGMENTS / filename).write_text(
        "Not a numbered capability note.\n",
        encoding="utf-8",
    )
    _ = HANDOFF.write_text(
        "\n".join(
            [
                "### Release note",
                "",
                "Release note: no-note",
                f"Ticket: {TICKET_LINK}",
                "Reason: Contributor tooling only.",
                "",
            ],
        ),
        encoding="utf-8",
    )

    result = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert result.exit_code != 0
    assert filename.split(".", maxsplit=1)[0] in result.output


def test_gate_rejects_a_fragment_changed_after_evidence_was_recorded(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A stale fragment hash cannot satisfy the completion check."""
    runner = _runner(tmp_path, monkeypatch)
    _ = SYNC.write_text("Add a Sync capability.\n", encoding="utf-8")
    evidence = sha256(SYNC.read_bytes()).hexdigest()
    _ = SYNC.write_text("Change it after recording evidence.\n", encoding="utf-8")
    _ = HANDOFF.write_text(
        "\n".join(
            [
                "### Release note",
                "",
                "Release note: add",
                f"Ticket: {TICKET_LINK}",
                f"Issue: {ISSUE_LINK}",
                "Fragment: `changes/2.feature.md`",
                "Before SHA-256: `absent`",
                f"After SHA-256: `{evidence}`",
                "",
            ],
        ),
        encoding="utf-8",
    )

    result = runner.invoke(notes, ["check", str(HANDOFF), "--ticket", "7"], input="")

    assert result.exit_code != 0
    assert "no longer matches the recorded evidence" in result.output
