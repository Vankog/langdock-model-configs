# Copyright 2026 langdock-model-configs contributors
"""Make and verify release-note decisions at ticket handoff."""

from contextlib import redirect_stdout
from hashlib import sha256
from importlib.metadata import distribution
from io import StringIO
from pathlib import Path
from re import fullmatch
from typing import Protocol, cast, runtime_checkable

import click

_FRAGMENTS = Path("changes")
_RECORD_HEADING = "### Release note"
_PUBLIC_REPOSITORY = "Vankog/langdock-model-configs"
_ISSUE_LABEL_PATTERN = rf"\[{_PUBLIC_REPOSITORY}#([1-9][0-9]*)\]"
_ISSUE_URL_PATTERN = rf"\(https://github\.com/{_PUBLIC_REPOSITORY}/issues/\1\)"


@runtime_checkable
class _Command(Protocol):
    def main(self, args: tuple[str, ...], *, standalone_mode: bool) -> None: ...


def _towncrier(*arguments: str) -> str:
    entry_point = next(
        (
            candidate
            for candidate in distribution("towncrier").entry_points
            if candidate.group == "console_scripts" and candidate.name == "towncrier"
        ),
        None,
    )
    if entry_point is None:
        msg = "Prepare the locked development environment for Towncrier."
        raise click.ClickException(msg)
    command = cast(
        "object",
        entry_point.load(),
    )
    if not isinstance(command, _Command):
        msg = "Prepare the locked development environment for Towncrier."
        raise click.ClickException(msg)
    rendered = StringIO()
    with redirect_stdout(rendered):
        command.main(arguments, standalone_mode=False)
    output = rendered.getvalue()
    click.echo(output, nl=False)
    return output


def _issue_link(issue: int) -> str:
    return (
        f"[Vankog/langdock-model-configs#{issue}]"
        f"(https://github.com/Vankog/langdock-model-configs/issues/{issue})"
    )


def _digest(content: bytes) -> str:
    return sha256(content).hexdigest()


def _handoff_path(value: str) -> Path:
    return Path.cwd() / value


def _recordable(handoff: Path) -> None:
    if handoff.exists():
        with handoff.open(encoding="utf-8") as source:
            if _RECORD_HEADING in source.read():
                msg = f"{handoff} already contains a release-note decision."
                raise click.ClickException(msg)
    if not handoff.parent.is_dir():
        msg = f"Create the handoff directory before writing {handoff}."
        raise click.ClickException(msg)


def _append_record(handoff: Path, lines: list[str]) -> None:
    try:
        has_content = handoff.exists() and handoff.stat().st_size > 0
        with handoff.open("a", encoding="utf-8", newline="\n") as output:
            if has_content:
                _ = output.write("\n")
            _ = output.write(f"{_RECORD_HEADING}\n\n")
            _ = output.write("\n".join(lines))
            _ = output.write("\n")
    except OSError as error:
        msg = f"Could not record the handoff: {error}"
        raise click.ClickException(msg) from error


def _feature_fragments() -> list[Path]:
    return sorted(
        path
        for path in _FRAGMENTS.glob("*.feature.md")
        if fullmatch(r"[1-9][0-9]*\.feature\.md", path.name)
    )


def _prompt_content() -> str:
    content = click.prompt("Short capability-focused sentence").strip()
    if not content:
        msg = "A feature fragment must contain capability-focused prose."
        raise click.ClickException(msg)
    return content


def _add(handoff: Path, ticket: int) -> None:
    issue = click.prompt(
        "Leading feature/spec issue number",
        type=click.IntRange(min=1),
    )
    matches = sorted(_FRAGMENTS.glob(f"{issue}.*.md"))
    if matches:
        msg = (
            f"Issue #{issue} already has an unreleased feature fragment; choose "
            "update instead of creating another."
        )
        raise click.ClickException(msg)

    content = _prompt_content()
    fragment = _FRAGMENTS / f"{issue}.feature.md"
    try:
        _ = _towncrier(
            "create",
            "--no-edit",
            "--content",
            content,
            "--dir",
            str(_FRAGMENTS),
            fragment.name,
        )
        after = _digest(fragment.read_bytes())
        _append_record(
            handoff,
            [
                "Release note: add",
                f"Ticket: {_issue_link(ticket)}",
                f"Issue: {_issue_link(issue)}",
                f"Fragment: `{fragment.as_posix()}`",
                "Before SHA-256: `absent`",
                f"After SHA-256: `{after}`",
            ],
        )
    except OSError, click.ClickException:
        fragment.unlink(missing_ok=True)
        raise
    click.echo(f"Recorded add for {_issue_link(issue)} in `{fragment.as_posix()}`.")


def _update(handoff: Path, ticket: int) -> None:
    fragments = _feature_fragments()
    if not fragments:
        msg = "No unreleased feature fragment exists to update; choose add instead."
        raise click.ClickException(msg)

    for fragment in fragments:
        click.echo(f"{fragment.name}: {fragment.read_text(encoding='utf-8').strip()}")
    selected = click.prompt(
        "Feature fragment to update",
        type=click.Choice([fragment.name for fragment in fragments]),
    )
    fragment = _FRAGMENTS / selected
    before = fragment.read_bytes()
    content = _prompt_content()
    if content == before.decode("utf-8").strip():
        msg = "The new capability text must change the selected fragment."
        raise click.ClickException(msg)

    try:
        _ = fragment.write_text(f"{content}\n", encoding="utf-8", newline="\n")
        issue = int(fragment.name.split(".", maxsplit=1)[0])
        _append_record(
            handoff,
            [
                "Release note: update",
                f"Ticket: {_issue_link(ticket)}",
                f"Issue: {_issue_link(issue)}",
                f"Fragment: `{fragment.as_posix()}`",
                f"Before SHA-256: `{_digest(before)}`",
                f"After SHA-256: `{_digest(fragment.read_bytes())}`",
            ],
        )
    except OSError, click.ClickException:
        _ = fragment.write_bytes(before)
        raise
    click.echo(f"Recorded update for {_issue_link(issue)} in `{fragment.as_posix()}`.")


def _no_note(handoff: Path, ticket: int) -> None:
    reason = click.prompt(
        "Reason no release note is appropriate",
        default="",
        show_default=False,
    ).strip()
    if not reason:
        msg = "A no-note decision needs a reason in the ticket handoff."
        raise click.ClickException(msg)
    _append_record(
        handoff,
        [
            "Release note: no-note",
            f"Ticket: {_issue_link(ticket)}",
            f"Reason: {reason}",
        ],
    )
    click.echo(f"Recorded no-note for {_issue_link(ticket)}; no fragment was created.")


def _public_issue(value: str, expected: int) -> bool:
    return value == _issue_link(expected)


def _release_record(handoff: Path) -> dict[str, str]:
    if not handoff.is_file():
        msg = (
            f"No release-note evidence found in {handoff}. Run "
            "`uv run --locked python tools/notes.py guide HANDOFF.md --ticket N` "
            "at ticket handoff."
        )
        raise click.ClickException(msg)
    try:
        with handoff.open(encoding="utf-8") as source:
            lines = source.read().splitlines()
    except OSError as error:
        msg = f"Cannot read handoff evidence from {handoff}: {error}"
        raise click.ClickException(msg) from error

    starts = [index for index, line in enumerate(lines) if line == _RECORD_HEADING]
    if len(starts) != 1:
        msg = "The handoff must contain exactly one '### Release note' decision block."
        raise click.ClickException(msg)
    start = starts[0] + 1
    end = next(
        (
            index
            for index in range(start, len(lines))
            if fullmatch(r"#{1,3}(?:[ \t]+.*)?", lines[index])
        ),
        len(lines),
    )
    fields: dict[str, str] = {}
    for line in lines[start:end]:
        if ": " not in line:
            continue
        key, value = line.split(": ", maxsplit=1)
        if key in fields:
            msg = f"The release-note handoff repeats the {key} field."
            raise click.ClickException(msg)
        fields[key] = value
    return fields


def _validate_public_references(fields: dict[str, str], ticket: int) -> int:
    if not _public_issue(fields["Ticket"], ticket):
        msg = (
            "The handoff must link the current ticket as a fully qualified "
            "public issue."
        )
        raise click.ClickException(msg)
    issue_match = fullmatch(
        f"{_ISSUE_LABEL_PATTERN}{_ISSUE_URL_PATTERN}",
        fields["Issue"],
    )
    if issue_match is None:
        msg = "The handoff must include a fully qualified public issue link."
        raise click.ClickException(msg)
    return int(issue_match.group(1))


def _validate_fragment_evidence(
    fields: dict[str, str],
    issue: int,
    decision: str,
) -> tuple[Path, str]:
    expected_fragment = f"`changes/{issue}.feature.md`"
    if fields["Fragment"] != expected_fragment:
        msg = (
            "The feature fragment must be the single numbered .feature.md "
            "for its issue."
        )
        raise click.ClickException(msg)
    before = fields["Before SHA-256"]
    after = fields["After SHA-256"]
    if decision == "add" and before != "`absent`":
        msg = "An added fragment must record `absent` as its before evidence."
        raise click.ClickException(msg)
    if decision == "update" and (
        fullmatch(r"`[0-9a-f]{64}`", before) is None or before == after
    ):
        msg = "An updated fragment must show distinct before and after SHA-256 values."
        raise click.ClickException(msg)
    if fullmatch(r"`[0-9a-f]{64}`", after) is None:
        msg = "The handoff is missing a valid after SHA-256 value."
        raise click.ClickException(msg)
    return Path("changes") / f"{issue}.feature.md", after.strip("`")


def _verify_fragment(
    fields: dict[str, str],
    ticket: int,
    decision: str,
    draft: str,
) -> None:
    required = {
        "Release note",
        "Ticket",
        "Issue",
        "Fragment",
        "Before SHA-256",
        "After SHA-256",
    }
    if fields.keys() != required:
        msg = f"The {decision} decision is missing or has unexpected evidence fields."
        raise click.ClickException(msg)
    if fields["Release note"] != decision:
        msg = f"The recorded action must be {decision}."
        raise click.ClickException(msg)
    issue = _validate_public_references(fields, ticket)
    fragment, after = _validate_fragment_evidence(fields, issue, decision)
    if _issue_link(issue) not in draft:
        msg = "Towncrier did not render the fully qualified public issue link."
        raise click.ClickException(msg)

    matching = sorted(_FRAGMENTS.glob(f"{issue}.*.md"))
    if matching != [fragment] or not fragment.is_file():
        msg = f"Expected exactly one numbered feature fragment: {fragment.as_posix()}."
        raise click.ClickException(msg)
    if _digest(fragment.read_bytes()) != after:
        msg = (
            "The fragment no longer matches the recorded evidence: "
            f"{fragment.as_posix()}."
        )
        raise click.ClickException(msg)


def _verify_no_note(fields: dict[str, str], ticket: int) -> None:
    if fields.keys() != {"Release note", "Ticket", "Reason"}:
        msg = "The no-note decision must include its ticket and a reason only."
        raise click.ClickException(msg)
    if fields["Release note"] != "no-note":
        msg = "The recorded action must be no-note."
        raise click.ClickException(msg)
    if not _public_issue(fields["Ticket"], ticket):
        msg = (
            "The handoff must link the current ticket as a fully qualified "
            "public issue."
        )
        raise click.ClickException(msg)
    if not fields["Reason"].strip():
        msg = "Record a reason for omitting the release note in the ticket handoff."
        raise click.ClickException(msg)


@click.group()
def notes() -> None:
    """Decide once per ticket, not per commit."""


@click.command()
@click.argument("handoff")
@click.option("--ticket", type=click.IntRange(min=1), required=True)
def guide(handoff: str, ticket: int) -> None:
    """Guide one add/update/no-note choice and record its evidence."""
    handoff_path = _handoff_path(handoff)
    _recordable(handoff_path)
    _ = _towncrier("build", "--draft", "--version", "Unreleased")
    click.echo("Until 1.0.0, record only the main capability; omit maintenance.")
    decision = click.prompt(
        "Decision",
        type=click.Choice(["add", "update", "no-note"]),
    )
    if decision == "add":
        _add(handoff_path, ticket)
    elif decision == "update":
        _update(handoff_path, ticket)
    else:
        _no_note(handoff_path, ticket)


@click.command()
@click.argument("handoff")
@click.option("--ticket", type=click.IntRange(min=1), required=True)
def check(handoff: str, ticket: int) -> None:
    """Verify release-note evidence without prompting or writing files."""
    handoff_path = _handoff_path(handoff)
    draft = _towncrier("build", "--draft", "--version", "Unreleased")
    fields = _release_record(handoff_path)
    decision = fields.get("Release note")
    if decision in {"add", "update"}:
        _verify_fragment(fields, ticket, decision, draft)
    elif decision == "no-note":
        _verify_no_note(fields, ticket)
    else:
        msg = (
            "The handoff has no valid release-note decision. Run "
            "`uv run --locked python tools/notes.py guide HANDOFF.md --ticket N` "
            "at ticket handoff."
        )
        raise click.ClickException(msg)
    if decision == "no-note":
        click.echo(f"Reason: {fields['Reason']}")
    click.echo(f"Verified `{decision}` evidence for {_issue_link(ticket)}.")


notes.add_command(guide)
notes.add_command(check)

if __name__ == "__main__":
    notes()
