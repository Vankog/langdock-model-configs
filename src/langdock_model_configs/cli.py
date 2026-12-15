# Copyright 2026 langdock-model-configs contributors
"""Command-line interface for langdock-model-configs."""

import argparse
import sys
from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path
from typing import TextIO, cast

from langdock_model_configs.catalog import (
    CatalogError,
    SkippedModel,
    load_catalog,
    select_chat_models,
)
from langdock_model_configs.vscode import (
    DEFAULT_BASE_URL,
    DEFAULT_GROUP_NAME,
    ConfigurationError,
    configuration_path,
    create_configuration,
    create_provider_group,
)


@dataclass
class _Arguments(argparse.Namespace):
    """Typed values populated by argparse for the offline command."""

    command: str | None = None
    catalog_file: Path | None = None
    profile_dir: Path | None = None
    group_name: str = DEFAULT_GROUP_NAME
    base_url: str = DEFAULT_BASE_URL
    dry_run: bool = False


def main() -> None:
    """Run the offline saved-catalog workflow or write help/version information."""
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
    commands = parser.add_subparsers(dest="command")
    sync = commands.add_parser(
        "sync",
        help="create a VS Code Provider Group from a saved Model Catalog",
        description=(
            "Read only the supplied saved Model Catalog. This first-run workflow "
            "uses no network access or credentials."
        ),
    )
    _ = sync.add_argument(
        "--catalog-file",
        type=Path,
        required=True,
        help="path to the saved Langdock Model Catalog response",
    )
    _ = sync.add_argument(
        "--profile-dir",
        type=Path,
        required=True,
        help="existing VS Code profile directory",
    )
    _ = sync.add_argument(
        "--group-name",
        default=DEFAULT_GROUP_NAME,
        help=f"new Provider Group name (default: {DEFAULT_GROUP_NAME})",
    )
    _ = sync.add_argument(
        "--base-url",
        default=DEFAULT_BASE_URL,
        help=f"Langdock gateway base URL (default: {DEFAULT_BASE_URL})",
    )
    _ = sync.add_argument(
        "--dry-run",
        action="store_true",
        help="show the planned first-run configuration without writing it",
    )
    arguments = parser.parse_args(namespace=_Arguments())
    if arguments.command is None:
        parser.print_help()
        return
    if arguments.catalog_file is None or arguments.profile_dir is None:
        parser.error("sync requires a catalog file and profile directory")

    _run_sync(
        arguments.catalog_file,
        arguments.profile_dir,
        arguments.group_name,
        arguments.base_url,
        dry_run=arguments.dry_run,
    )


def _run_sync(
    catalog_file: Path,
    profile_directory: Path,
    group_name: str,
    base_url: str,
    *,
    dry_run: bool,
) -> None:
    """Create one new Provider Group from the explicitly selected saved file."""
    try:
        catalog = load_catalog(catalog_file)
        selection = select_chat_models(catalog)
        group = create_provider_group(selection.eligible, group_name, base_url)
        destination = configuration_path(profile_directory)
        if dry_run:
            _print_plan(group_name, len(selection.eligible), len(selection.skipped))
            _print_skipped(selection.skipped)
            _write_line("Dry run: no configuration or backup was created.")
            return
        configuration = create_configuration(destination, group)
    except (CatalogError, ConfigurationError) as error:
        error_output = cast("TextIO", sys.stderr)
        _ = error_output.write(f"error: {error}\n")
        raise SystemExit(1) from error

    _write_line(f"Created VS Code configuration: {configuration}")
    _write_line("No previous configuration existed; no backup was created.")
    _print_plan(group_name, len(selection.eligible), len(selection.skipped))
    _print_skipped(selection.skipped)
    credential_instruction = "To add a credential, run "
    credential_instruction += "Chat: Manage Language Models, right-click the "
    credential_instruction += f"{group_name} group, and choose Update API Key."
    _write_line(credential_instruction)
    _write_line("Configuration creation does not verify authenticated model access.")


def _print_plan(group_name: str, added: int, skipped: int) -> None:
    """Report the first-run operation without exposing catalog values."""
    _write_line(f"Provider Group: {group_name}")
    _write_line(f"Added: {added}; Removed: 0; Changed: 0; Skipped: {skipped}")


def _print_skipped(selection: tuple[SkippedModel, ...]) -> None:
    """Explain skipped catalog records by their capability constraints."""
    for skipped in selection:
        _write_line(f"Skipped model {skipped.model.identifier}: {skipped.reason}.")


def _write_line(message: str) -> None:
    output = cast("TextIO", sys.stdout)
    _ = output.write(f"{message}\n")
