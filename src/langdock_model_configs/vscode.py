# Copyright 2026 langdock-model-configs contributors
"""Project Model Catalog facts into a first-run VS Code Provider Group."""

from __future__ import annotations

import json
import os
from enum import Enum
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from pathlib import Path

    from langdock_model_configs.catalog import CatalogModel

DEFAULT_GROUP_NAME = "Langdock"
DEFAULT_BASE_URL = "https://gateway.langdock.com"
CONFIGURATION_FILENAME = "chatLanguageModels.json"

type JsonValue = (
    bool | int | float | str | list[JsonValue] | dict[str, JsonValue] | None
)


class ConfigurationError(ValueError):
    """The selected profile cannot safely receive a new configuration."""

    def __init__(self, problem: ConfigurationProblem) -> None:
        """Initialize a failure from the stable configuration error category."""
        super().__init__(problem.value)


class ConfigurationProblem(Enum):
    """Stable failure categories rendered by ConfigurationError."""

    TARGET_EXISTS = (
        "target configuration already exists; this first-run command "
        "creates only a missing file"
    )
    CREATE_FAILED = "could not create the VS Code configuration"
    PROFILE_MISSING = "selected profile directory does not exist"
    PROFILE_NOT_DIRECTORY = "selected profile path is not a directory"
    BASE_URL_INVALID = "base URL must be an absolute HTTP(S) URL"
    BASE_URL_HAS_CREDENTIALS = (
        "base URL must be an absolute HTTP(S) URL without credentials, "
        "query or fragment"
    )


def create_provider_group(
    models: tuple[CatalogModel, ...],
    group_name: str,
    base_url: str,
) -> dict[str, JsonValue]:
    """Return one keyless, deterministically ordered VS Code Provider Group."""
    endpoint = f"{_normalize_base_url(base_url)}/v1/copilot/chat/completions"
    entries: list[JsonValue] = []
    for model in models:
        remaining_context = model.context_window - model.max_input_tokens
        entry: dict[str, JsonValue] = {
            "id": model.identifier,
            "name": _display_name(model.owner, model.identifier),
        }
        entry_properties: dict[str, JsonValue] = {
            "contextWindow": model.context_window,
            "maxInputTokens": model.max_input_tokens,
            "maxOutputTokens": min(model.max_output_tokens, remaining_context),
            "streaming": "sse"
            in {transport.casefold() for transport in model.transports},
            "thinking": model.supports_reasoning,
            "toolCalling": model.supports_tools,
            "url": endpoint,
            "vision": model.supports_vision,
        }
        if model.supports_reasoning:
            if model.reasoning_efforts:
                entry_properties["supportsReasoningEffort"] = list(
                    model.reasoning_efforts
                )
            if model.default_reasoning_effort:
                entry_properties["defaultReasoningEffort"] = (
                    model.default_reasoning_effort
                )
        entry.update({key: entry_properties[key] for key in sorted(entry_properties)})
        entries.append(entry)
    return {
        "name": group_name,
        "vendor": "customendpoint",
        "apiType": "chat-completions",
        "models": entries,
    }


def create_configuration(
    destination: Path,
    provider_group: dict[str, JsonValue],
) -> Path:
    """Exclusively create the configuration in an existing profile directory."""
    try:
        provider_value: JsonValue = provider_group
        configuration_value: JsonValue = [provider_value]
        payload = json.dumps(configuration_value, ensure_ascii=False, indent=2) + "\n"
        encoded_payload = payload.encode("utf-8")
    except UnicodeError as error:
        raise ConfigurationError(ConfigurationProblem.CREATE_FAILED) from error

    try:
        with destination.open("xb") as output_file:
            _ = output_file.write(encoded_payload)
            output_file.flush()
            os.fsync(output_file.fileno())
    except FileExistsError as error:
        raise ConfigurationError(ConfigurationProblem.TARGET_EXISTS) from error
    except OSError as error:
        if destination.exists():
            destination.unlink(missing_ok=True)
        raise ConfigurationError(ConfigurationProblem.CREATE_FAILED) from error
    return destination


def configuration_path(profile_directory: Path) -> Path:
    """Validate a first-run profile target without creating or changing files."""
    try:
        resolved_directory = profile_directory.resolve(strict=True)
    except OSError as error:
        raise ConfigurationError(ConfigurationProblem.PROFILE_MISSING) from error
    if not resolved_directory.is_dir():
        raise ConfigurationError(ConfigurationProblem.PROFILE_NOT_DIRECTORY)
    destination = resolved_directory / CONFIGURATION_FILENAME
    if destination.exists():
        raise ConfigurationError(ConfigurationProblem.TARGET_EXISTS)
    return destination


def _display_name(owner: str, identifier: str) -> str:
    owner_name = _readable_word(owner)
    model_name = _readable_model_id(identifier)
    return f"{owner_name} - {model_name}"


def _readable_model_id(identifier: str) -> str:
    parts = identifier.split("-")
    acronym_prefix = parts[0].casefold() == "gpt"
    if acronym_prefix:
        parts = parts[1:]
    readable: list[str] = []
    index = 0
    while index < len(parts):
        current = parts[index]
        if (
            current.isdecimal()
            and index + 1 < len(parts)
            and parts[index + 1].isdecimal()
        ):
            readable.append(f"{current}.{parts[index + 1]}")
            index += 2
        else:
            readable.append(_readable_word(current))
            index += 1
    name = " ".join(readable)
    return f"GPT-{name}" if acronym_prefix else name


def _readable_word(word: str) -> str:
    if any(character.isupper() for character in word[1:]) or word.isupper():
        return word
    return word[:1].upper() + word[1:].lower()


def _normalize_base_url(base_url: str) -> str:
    if not base_url or any(character.isspace() for character in base_url):
        raise ConfigurationError(ConfigurationProblem.BASE_URL_INVALID)
    try:
        parsed = urlsplit(base_url)
        _ = parsed.port
    except ValueError as error:
        raise ConfigurationError(ConfigurationProblem.BASE_URL_INVALID) from error
    if (
        parsed.scheme.casefold() not in {"http", "https"}
        or parsed.hostname is None
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or base_url.endswith(("?", "#"))
    ):
        raise ConfigurationError(ConfigurationProblem.BASE_URL_HAS_CREDENTIALS)
    return base_url.rstrip("/")
