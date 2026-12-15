# Copyright 2026 langdock-model-configs contributors
"""Interpret saved Langdock Model Catalogs independently of VS Code."""

from __future__ import annotations

import json
from dataclasses import dataclass
from enum import Enum
from typing import TYPE_CHECKING, ClassVar, cast

if TYPE_CHECKING:
    from pathlib import Path


class CatalogProblem(Enum):
    """Stable failure categories rendered by CatalogError."""

    CANNOT_READ = "cannot_read"
    INVALID_JSON = "invalid_json"
    OBJECT_EXPECTED = "object_expected"
    DATA_ARRAY_EXPECTED = "data_array_expected"
    RECORD_EXPECTED = "record_expected"
    DUPLICATE_ID = "duplicate_id"
    MISSING_STRING = "missing_string"
    INVALID_OPTIONAL_STRING = "invalid_optional_string"
    BOOLEAN_EXPECTED = "boolean_expected"
    INTEGER_EXPECTED = "integer_expected"
    STRING_LIST_EXPECTED = "string_list_expected"
    INVALID_STRING_LIST = "invalid_string_list"
    NO_ELIGIBLE = "no_eligible"


class CatalogError(ValueError):
    """A saved response is not a usable Model Catalog."""

    _MESSAGES: ClassVar[dict[CatalogProblem, str]] = {
        CatalogProblem.CANNOT_READ: "cannot read the saved Model Catalog file",
        CatalogProblem.INVALID_JSON: (
            "saved Model Catalog is not valid JSON at line {line}, column {column}"
        ),
        CatalogProblem.OBJECT_EXPECTED: "saved Model Catalog must be a JSON object",
        CatalogProblem.DATA_ARRAY_EXPECTED: (
            "saved Model Catalog must contain a data array"
        ),
        CatalogProblem.RECORD_EXPECTED: "catalog record {record} must be a JSON object",
        CatalogProblem.DUPLICATE_ID: "duplicate model ID in catalog record {record}",
        CatalogProblem.MISSING_STRING: (
            "catalog record {record} requires a non-empty {field}"
        ),
        CatalogProblem.INVALID_OPTIONAL_STRING: (
            "catalog record {record} has an invalid {field}"
        ),
        CatalogProblem.BOOLEAN_EXPECTED: (
            "catalog record {record} requires a boolean {field}"
        ),
        CatalogProblem.INTEGER_EXPECTED: (
            "catalog record {record} requires a non-negative {field}"
        ),
        CatalogProblem.STRING_LIST_EXPECTED: (
            "catalog record {record} requires a list of {field}"
        ),
        CatalogProblem.INVALID_STRING_LIST: (
            "catalog record {record} has an invalid {field}"
        ),
        CatalogProblem.NO_ELIGIBLE: (
            "the saved Model Catalog has no eligible Chat Models"
        ),
    }

    def __init__(
        self,
        problem: CatalogProblem,
        *,
        record: int = 0,
        field: str = "",
        line: int = 0,
        column: int = 0,
    ) -> None:
        """Format one stable catalog validation problem."""
        message = self._MESSAGES[problem].format(
            record=record,
            field=field,
            line=line,
            column=column,
        )
        super().__init__(message)


@dataclass(frozen=True, slots=True)
class CatalogModel:
    """Allowlisted capability facts needed to project one Model Entry."""

    identifier: str
    owner: str
    operations: tuple[str, ...]
    supports_tools: bool
    supports_vision: bool
    supports_reasoning: bool
    reasoning_efforts: tuple[str, ...] | None
    default_reasoning_effort: str | None
    context_window: int
    max_input_tokens: int
    max_output_tokens: int
    transports: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SkippedModel:
    """A valid catalog model that cannot become a VS Code Model Entry."""

    model: CatalogModel
    reason: str


@dataclass(frozen=True, slots=True)
class CatalogSelection:
    """Eligible Chat Models and the valid records excluded by capability."""

    eligible: tuple[CatalogModel, ...]
    skipped: tuple[SkippedModel, ...]


def load_catalog(path: Path) -> tuple[CatalogModel, ...]:
    """Read only the supplied JSON response and retain required catalog facts."""
    try:
        raw = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        raise CatalogError(CatalogProblem.CANNOT_READ) from error
    try:
        parsed = cast("object", json.loads(raw))
    except json.JSONDecodeError as error:
        raise CatalogError(
            CatalogProblem.INVALID_JSON,
            line=error.lineno,
            column=error.colno,
        ) from error

    response = _string_mapping(parsed)
    if response is None:
        raise CatalogError(CatalogProblem.OBJECT_EXPECTED)
    records = _object_list(response.get("data"))
    if records is None:
        raise CatalogError(CatalogProblem.DATA_ARRAY_EXPECTED)

    models: list[CatalogModel] = []
    seen: set[str] = set()
    for index, record in enumerate(records, start=1):
        record_fields = _string_mapping(record)
        if record_fields is None:
            raise CatalogError(CatalogProblem.RECORD_EXPECTED, record=index)
        model = _read_model(record_fields, index)
        if model.identifier in seen:
            raise CatalogError(CatalogProblem.DUPLICATE_ID, record=index)
        seen.add(model.identifier)
        models.append(model)
    return tuple(sorted(models, key=_model_sort_key))


def _model_sort_key(model: CatalogModel) -> tuple[str, str]:
    return model.owner, model.identifier


def select_chat_models(models: tuple[CatalogModel, ...]) -> CatalogSelection:
    """Select tool-capable Chat Models with usable explicit token budgets."""
    eligible: list[CatalogModel] = []
    skipped: list[SkippedModel] = []
    for model in models:
        operations = {operation.casefold() for operation in model.operations}
        if not {"responses", "messages"}.intersection(operations):
            if any("image" in operation for operation in operations):
                reason = "no chat operation; image-generation-only capability"
            elif any("embed" in operation for operation in operations):
                reason = "no chat operation; embedding-only capability"
            else:
                reason = "no chat operation (responses or messages)"
            skipped.append(SkippedModel(model, reason))
        elif not model.supports_tools:
            skipped.append(SkippedModel(model, "tool calling is unsupported"))
        elif (
            min(
                model.context_window,
                model.max_input_tokens,
                model.max_output_tokens,
            )
            <= 0
        ):
            skipped.append(SkippedModel(model, "token limits must be positive"))
        elif model.context_window <= model.max_input_tokens:
            skipped.append(SkippedModel(model, "no context remains for output"))
        elif (
            min(
                model.max_output_tokens,
                model.context_window - model.max_input_tokens,
            )
            <= 0
        ):
            skipped.append(SkippedModel(model, "no positive output budget"))
        else:
            eligible.append(model)
    if not eligible:
        raise CatalogError(CatalogProblem.NO_ELIGIBLE)
    return CatalogSelection(tuple(eligible), tuple(skipped))


def _read_model(record: dict[str, object], index: int) -> CatalogModel:
    """Validate one record without coercing malformed capability values."""
    reasoning_efforts = _optional_strings(record, "allowed_reasoning_efforts", index)
    default_effort = _optional_string(record, "default_reasoning_effort", index)
    return CatalogModel(
        identifier=_required_string(record, "id", index),
        owner=_required_string(record, "owned_by", index),
        operations=_required_strings(record, "operations", index),
        supports_tools=_required_boolean(record, "supports_tools", index),
        supports_vision=_required_boolean(record, "supports_vision", index),
        supports_reasoning=_required_boolean(record, "supports_reasoning", index),
        reasoning_efforts=reasoning_efforts,
        default_reasoning_effort=default_effort,
        context_window=_required_integer(record, "context_window", index),
        max_input_tokens=_required_integer(record, "max_input_tokens", index),
        max_output_tokens=_required_integer(record, "max_output_tokens", index),
        transports=_required_strings(record, "transports", index),
    )


def _string_mapping(value: object) -> dict[str, object] | None:
    if not isinstance(value, dict):
        return None
    mapping = cast("dict[object, object]", value)
    if not all(isinstance(key, str) for key in mapping):
        return None
    return {key: mapping[key] for key in mapping if isinstance(key, str)}


def _required_string(record: dict[str, object], field: str, index: int) -> str:
    value = record.get(field)
    if not isinstance(value, str) or not value.strip():
        raise CatalogError(CatalogProblem.MISSING_STRING, record=index, field=field)
    return value


def _optional_string(record: dict[str, object], field: str, index: int) -> str | None:
    value = record.get(field)
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        raise CatalogError(
            CatalogProblem.INVALID_OPTIONAL_STRING,
            record=index,
            field=field,
        )
    return value


def _required_boolean(record: dict[str, object], field: str, index: int) -> bool:
    value = record.get(field)
    if not isinstance(value, bool):
        raise CatalogError(CatalogProblem.BOOLEAN_EXPECTED, record=index, field=field)
    return value


def _required_integer(record: dict[str, object], field: str, index: int) -> int:
    value = record.get(field)
    if not isinstance(value, int) or isinstance(value, bool) or value < 0:
        raise CatalogError(CatalogProblem.INTEGER_EXPECTED, record=index, field=field)
    return value


def _required_strings(
    record: dict[str, object],
    field: str,
    index: int,
) -> tuple[str, ...]:
    return _string_list(
        record.get(field),
        CatalogProblem.STRING_LIST_EXPECTED,
        field,
        index,
    )


def _optional_strings(
    record: dict[str, object],
    field: str,
    index: int,
) -> tuple[str, ...] | None:
    value = record.get(field)
    if value is None:
        return None
    return _string_list(value, CatalogProblem.INVALID_STRING_LIST, field, index)


def _string_list(
    value: object,
    problem: CatalogProblem,
    field: str,
    index: int,
) -> tuple[str, ...]:
    values = _object_list(value)
    if values is None:
        raise CatalogError(
            problem,
            record=index,
            field=field,
        )
    strings: list[str] = []
    for item in values:
        if not isinstance(item, str) or not item:
            raise CatalogError(
                problem,
                record=index,
                field=field,
            )
        strings.append(item)
    return tuple(strings)


def _object_list(value: object) -> list[object] | None:
    if not isinstance(value, list):
        return None
    return cast("list[object]", value)
