# Copyright 2026 langdock-model-configs contributors
"""Run the documented user commands from outside the distribution."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path
from typing import TYPE_CHECKING, Protocol, cast
from zipfile import ZipFile

import pytest

if TYPE_CHECKING:
    from collections.abc import Sequence

SOURCE = Path(__file__).resolve().parents[1]
HAS_CHECKOUT = (SOURCE / ".git").exists()
COMMAND = "langdock-model-configs"
type TestJson = (
    bool | int | float | str | list[str] | list[TestJson] | dict[str, TestJson] | None
)
ELIGIBLE_MODEL_COUNT = 34
SKIPPED_MODEL_COUNT = 6
IMAGE_ONLY_MODEL_COUNT = 5
EMBEDDING_ONLY_MODEL_COUNT = 1


class Invoke(Protocol):
    """Run the documented command with its arguments."""

    def __call__(self, *args: str) -> subprocess.CompletedProcess[str]:
        """Return the command result."""
        ...


pytestmark = pytest.mark.parametrize(
    "source_form",
    ["checkout", "ZIP"] if HAS_CHECKOUT else ["ZIP"],
    scope="session",
)


@pytest.fixture(scope="session")
def source(source_form: str, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Exercise each available distribution without copying untracked files."""
    if source_form == "checkout" or not HAS_CHECKOUT:
        return SOURCE

    # Use the working contents of tracked files, not a possibly older HEAD.
    git = shutil.which("git")
    if git is None:
        pytest.fail("A contributor checkout needs Git on PATH", pytrace=False)
    tracked = subprocess.check_output(  # noqa: S603 - Resolved Git, fixed arguments.
        [git, "ls-files", "-z"],
        cwd=SOURCE,
    )
    work = tmp_path_factory.mktemp("source distribution")
    archive = work / "source.zip"
    with ZipFile(archive, "w") as zipped:
        for encoded in tracked.split(b"\0"):
            if encoded and (file := SOURCE / os.fsdecode(encoded)).is_file():
                zipped.write(file, file.relative_to(SOURCE))
    with ZipFile(archive) as zipped:
        zipped.extractall(work / "extracted")
    return work / "extracted"


@pytest.fixture(scope="session")
def invoke(source: Path, tmp_path_factory: pytest.TempPathFactory) -> Invoke:
    """Prepare a separate end-user environment without access to service credentials."""
    outside = tmp_path_factory.mktemp("caller")
    uv = shutil.which("uv")
    if uv is None:
        pytest.fail("Install uv on PATH to run the documented commands", pytrace=False)

    # Keep OS and uv storage locations, not credentials or installed CLI tools.
    keep = {
        "APPDATA",
        "HOME",
        "LOCALAPPDATA",
        "SYSTEMROOT",
        "TEMP",
        "TMP",
        "TMPDIR",
        "USERPROFILE",
        "UV_CACHE_DIR",
        "UV_PYTHON_INSTALL_DIR",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
    }
    env = {key: value for key, value in os.environ.items() if key in keep}
    env.update(
        PATH="",
        UV_PROJECT_ENVIRONMENT=str(outside / "venv"),
        UV_PYTHON=sys.executable,
    )

    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(  # noqa: S603 - Resolved uv, test options and paths.
            [uv, *args],
            cwd=outside,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )

    setup = run("sync", "--offline", "--locked", "--no-dev", "--project", str(source))
    if setup.returncode != 0:
        pytest.fail(
            f"uv sync exited {setup.returncode}:\n{setup.stderr}",
            pytrace=False,
        )

    def command(*args: str) -> subprocess.CompletedProcess[str]:
        return run(
            "run",
            "--offline",
            "--frozen",
            "--no-dev",
            "--project",
            str(source),
            COMMAND,
            *args,
        )

    return command


def read_configuration(path: Path) -> list[dict[str, TestJson]]:
    """Read the generated JSON as data without coupling tests to source layout."""
    parsed = cast("TestJson", json.loads(path.read_text(encoding="utf-8")))
    values = object_list(parsed)
    assert values is not None
    groups: list[dict[str, TestJson]] = []
    for value in values:
        group = string_mapping(value)
        assert group is not None
        groups.append(group)
    return groups


def object_list(value: TestJson) -> Sequence[TestJson] | None:
    """Narrow a decoded JSON array to values without introducing Any."""
    return value if isinstance(value, list) else None


def string_mapping(value: TestJson) -> dict[str, TestJson] | None:
    """Narrow a decoded JSON object to string-keyed values."""
    return value if isinstance(value, dict) else None


def read_models(group: dict[str, TestJson]) -> list[dict[str, TestJson]]:
    """Return generated Model Entries from one decoded Provider Group."""
    values = object_list(group.get("models"))
    assert values is not None
    models: list[dict[str, TestJson]] = []
    for value in values:
        model = string_mapping(value)
        assert model is not None
        models.append(model)
    return models


def make_catalog_model(
    identifier: str,
    owner: str,
    operations: list[str],
    *,
    supports_reasoning: bool = True,
) -> dict[str, TestJson]:
    """Build an independent capability record for CLI acceptance scenarios."""
    model: dict[str, TestJson] = {
        "id": identifier,
        "owned_by": owner,
        "operations": operations,
        "supports_tools": True,
        "supports_vision": False,
        "supports_reasoning": supports_reasoning,
        "context_window": 100_000,
        "max_input_tokens": 80_000,
        "max_output_tokens": 30_000,
        "transports": ["sse"],
    }
    if supports_reasoning:
        model["allowed_reasoning_efforts"] = ["low", "medium", "high"]
        model["default_reasoning_effort"] = "medium"
    return model


def write_catalog(path: Path, models: list[dict[str, TestJson]]) -> None:
    """Write a synthetic saved Model Catalog for one command invocation."""
    records = cast("list[TestJson]", list(models))
    payload: TestJson = {"data": records}
    _ = path.write_text(json.dumps(payload), encoding="utf-8")


def test_help_identifies_the_command_and_its_purpose(invoke: Invoke) -> None:
    """Help tells the caller which tool they are running and what it works with."""
    help_text = invoke("--help")
    assert help_text.returncode == 0, help_text.stderr
    assert COMMAND in help_text.stdout
    assert "VS Code" in help_text.stdout


def test_sync_help_explains_the_offline_first_run_options(invoke: Invoke) -> None:
    """Sync help describes the saved file, existing profile and dry run."""
    help_text = invoke("sync", "--help")
    normalized_help = " ".join(help_text.stdout.split())
    assert help_text.returncode == 0, help_text.stderr
    assert "--catalog-file" in help_text.stdout
    assert "--profile-dir" in help_text.stdout
    assert "--group-name" in help_text.stdout
    assert "--base-url" in help_text.stdout
    assert "--dry-run" in help_text.stdout
    assert "no network access or credentials" in normalized_help


def test_version_identifies_the_installed_distribution(invoke: Invoke) -> None:
    """The CLI reports the same version as the installed distribution."""
    result = invoke("--version")
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == f"{COMMAND} {version(COMMAND)}"


def test_saved_catalog_creates_a_keyless_provider_group(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """A saved catalog creates a keyless custom endpoint in an existing profile."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    write_catalog(
        catalog,
        [
            {
                "id": "gpt-4o",
                "owned_by": "OpenAI",
                "operations": ["responses"],
                "supports_tools": True,
                "supports_vision": True,
                "supports_reasoning": True,
                "allowed_reasoning_efforts": ["low", "medium", "high"],
                "default_reasoning_effort": "medium",
                "context_window": 300_000,
                "max_input_tokens": 224_000,
                "max_output_tokens": 128_000,
                "transports": ["sse"],
            }
        ],
    )

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
    )

    configuration = profile / "chatLanguageModels.json"
    assert result.returncode == 0, result.stderr
    assert configuration.is_file()
    groups = read_configuration(configuration)
    assert len(groups) == 1
    group = groups[0]
    assert list(group) == ["name", "vendor", "apiType", "models"]
    assert group["name"] == "Langdock"
    assert group["vendor"] == "customendpoint"
    assert group["apiType"] == "chat-completions"
    models = read_models(group)
    assert len(models) == 1
    model = models[0]
    assert list(model) == [
        "id",
        "name",
        "contextWindow",
        "defaultReasoningEffort",
        "maxInputTokens",
        "maxOutputTokens",
        "streaming",
        "supportsReasoningEffort",
        "thinking",
        "toolCalling",
        "url",
        "vision",
    ]
    assert model == {
        "id": "gpt-4o",
        "name": "OpenAI - GPT-4o",
        "contextWindow": 300_000,
        "defaultReasoningEffort": "medium",
        "maxInputTokens": 224_000,
        "maxOutputTokens": 76_000,
        "streaming": True,
        "supportsReasoningEffort": ["low", "medium", "high"],
        "thinking": True,
        "toolCalling": True,
        "url": "https://gateway.langdock.com/v1/copilot/chat/completions",
        "vision": True,
    }
    assert "apiKey" not in group
    assert "apiKey" not in model
    assert "Created" in result.stdout
    assert "No previous configuration existed" in result.stdout
    assert "Update API Key" in result.stdout
    assert "Added: 1" in result.stdout
    assert "Removed: 0" in result.stdout
    assert "Changed: 0" in result.stdout
    assert "Skipped: 0" in result.stdout


def test_dry_run_reports_the_plan_without_writing_a_configuration(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """Dry run reports the added Model Entry without creating files."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    write_catalog(
        catalog,
        [
            {
                "id": "claude-sonnet-5-5",
                "owned_by": "Anthropic",
                "operations": ["messages"],
                "supports_tools": True,
                "supports_vision": False,
                "supports_reasoning": True,
                "allowed_reasoning_efforts": ["low", "medium", "high"],
                "default_reasoning_effort": "high",
                "context_window": 200_000,
                "max_input_tokens": 150_000,
                "max_output_tokens": 64_000,
                "transports": ["sse"],
            }
        ],
    )

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
        "--group-name",
        "Work Models",
        "--dry-run",
    )

    assert result.returncode == 0, result.stderr
    assert "Provider Group: Work Models" in result.stdout
    assert "Added: 1; Removed: 0; Changed: 0; Skipped: 0" in result.stdout
    assert "Dry run: no configuration or backup was created." in result.stdout
    assert not (profile / "chatLanguageModels.json").exists()
    assert not list(profile.glob("*.bak*"))


def test_sanitized_catalog_creates_every_eligible_model_and_explains_skips(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """A reviewed 40-record catalog yields 34 entries and capability reasons."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()

    result = invoke(
        "sync",
        "--catalog-file",
        str(SOURCE / "tests" / "fixtures" / "saved_catalog.json"),
        "--profile-dir",
        str(profile),
    )

    assert result.returncode == 0, result.stderr
    groups = read_configuration(profile / "chatLanguageModels.json")
    models = read_models(groups[0])
    assert len(models) == ELIGIBLE_MODEL_COUNT
    assert (
        f"Added: {ELIGIBLE_MODEL_COUNT}; Removed: 0; Changed: 0; "
        f"Skipped: {SKIPPED_MODEL_COUNT}"
    ) in result.stdout
    skipped = [
        line for line in result.stdout.splitlines() if line.startswith("Skipped model ")
    ]
    assert len(skipped) == SKIPPED_MODEL_COUNT
    assert (
        sum("image-generation-only" in line for line in skipped)
        == IMAGE_ONLY_MODEL_COUNT
    )
    assert (
        sum("embedding-only" in line for line in skipped) == EMBEDDING_ONLY_MODEL_COUNT
    )


def test_display_names_and_custom_endpoint_are_derived_from_catalog(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """Readable names preserve acronym/version style and configurable endpoints."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    write_catalog(
        catalog,
        [
            make_catalog_model(
                "gemini-2-5-pro",
                "Google",
                ["responses"],
                supports_reasoning=False,
            ),
            make_catalog_model(
                "claude-sonnet-5-5",
                "Anthropic",
                ["messages"],
            ),
        ],
    )

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
        "--group-name",
        "Work Models",
        "--base-url",
        "https://gateway.example/",
    )

    assert result.returncode == 0, result.stderr
    groups = read_configuration(profile / "chatLanguageModels.json")
    group = groups[0]
    assert group["name"] == "Work Models"
    models = read_models(group)
    assert [model["id"] for model in models] == [
        "claude-sonnet-5-5",
        "gemini-2-5-pro",
    ]
    assert [model["name"] for model in models] == [
        "Anthropic - Claude Sonnet 5.5",
        "Google - Gemini 2.5 Pro",
    ]
    assert all(
        model["url"] == "https://gateway.example/v1/copilot/chat/completions"
        for model in models
    )
    assert "defaultReasoningEffort" not in models[1]
    assert "supportsReasoningEffort" not in models[1]
    assert models[1]["thinking"] is False


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        ("malformed", "not valid JSON"),
        ("duplicate", "duplicate model ID"),
        ("zero-eligible", "no eligible Chat Models"),
    ],
)
def test_invalid_catalogs_fail_without_creating_configuration(
    invoke: Invoke,
    tmp_path: Path,
    failure: str,
    message: str,
) -> None:
    """Malformed, duplicate and incompatible inputs never create the file."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    valid_model = make_catalog_model("gpt-4o", "OpenAI", ["responses"])
    if failure == "malformed":
        _ = catalog.write_text('{"data": [}', encoding="utf-8")
    elif failure == "duplicate":
        write_catalog(
            catalog,
            [
                valid_model,
                make_catalog_model("gpt-4o", "Other Owner", ["messages"]),
            ],
        )
    else:
        write_catalog(
            catalog,
            [make_catalog_model("embedding-1", "OpenAI", ["embeddings"])],
        )

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
    )

    assert result.returncode == 1
    assert "error:" in result.stderr
    assert message in result.stderr
    assert not (profile / "chatLanguageModels.json").exists()


def test_invalid_utf8_catalog_reports_a_catalog_error(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """Unreadable UTF-8 is reported as a catalog error, not a traceback."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    _ = catalog.write_bytes(b'{"data": []}\xff')

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
    )

    assert result.returncode == 1
    assert "cannot read the saved Model Catalog file" in result.stderr
    assert "Traceback" not in result.stderr
    assert not (profile / "chatLanguageModels.json").exists()


def test_unencodable_catalog_value_fails_before_creating_configuration(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """A lone surrogate produces a configuration error without an empty file."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    model = make_catalog_model(
        "model-" + chr(0xD800),
        "Synthetic",
        ["responses"],
    )
    write_catalog(catalog, [model])

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
    )

    assert result.returncode == 1
    assert "could not create the VS Code configuration" in result.stderr
    assert "Traceback" not in result.stderr
    assert not (profile / "chatLanguageModels.json").exists()


def test_missing_profile_directory_is_not_created(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """A first-run sync refuses a missing profile instead of creating it."""
    profile = tmp_path / "missing-profile"
    catalog = tmp_path / "saved-catalog.json"
    write_catalog(catalog, [make_catalog_model("gpt-4o", "OpenAI", ["responses"])])

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
    )

    assert result.returncode == 1
    assert "selected profile directory does not exist" in result.stderr
    assert not profile.exists()


def test_existing_configuration_is_preserved_by_first_run_sync(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """The first-run command refuses to overwrite an existing VS Code file."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    configuration = profile / "chatLanguageModels.json"
    original = b'[\n  {"name": "Unrelated"}\n]\n'
    _ = configuration.write_bytes(original)
    catalog = tmp_path / "saved-catalog.json"
    write_catalog(catalog, [make_catalog_model("gpt-4o", "OpenAI", ["responses"])])

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
    )

    assert result.returncode == 1
    assert "target configuration already exists" in result.stderr
    assert configuration.read_bytes() == original


def test_invalid_base_url_fails_before_creating_configuration(
    invoke: Invoke,
    tmp_path: Path,
) -> None:
    """A malformed endpoint never produces a misleading Provider Group."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    write_catalog(catalog, [make_catalog_model("gpt-4o", "OpenAI", ["responses"])])

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
        "--base-url",
        "not-a-url",
    )

    assert result.returncode == 1
    assert "base URL" in result.stderr
    assert not (profile / "chatLanguageModels.json").exists()


@pytest.mark.parametrize(
    "base_url",
    ["https://gateway.example?", "https://gateway.example#"],
)
def test_base_url_with_bare_query_or_fragment_is_rejected(
    invoke: Invoke,
    tmp_path: Path,
    base_url: str,
) -> None:
    """Bare delimiters cannot move the appended endpoint into query or fragment."""
    profile = tmp_path / "existing-profile"
    profile.mkdir()
    catalog = tmp_path / "saved-catalog.json"
    write_catalog(catalog, [make_catalog_model("gpt-4o", "OpenAI", ["responses"])])

    result = invoke(
        "sync",
        "--catalog-file",
        str(catalog),
        "--profile-dir",
        str(profile),
        "--base-url",
        base_url,
    )

    assert result.returncode == 1
    assert "base URL" in result.stderr
    assert not (profile / "chatLanguageModels.json").exists()
