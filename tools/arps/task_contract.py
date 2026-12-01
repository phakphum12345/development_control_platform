"""Versioned ARPS task-contract validation; validation never grants authority."""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "arps-task-contract.schema.json"
_RFC3339_DATE_TIME = re.compile(
    r"^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}:\\d{2}(?:\\.\\d+)?(?:Z|[+-]\\d{2}:\\d{2})$"
)


class TaskContractValidationError(ValueError):
    """Raised when an ARPS task contract violates its schema."""


def _is_rfc3339_date_time(value: object) -> bool:
    """Validate RFC3339 timestamps even when optional jsonschema format extras are absent."""
    if not isinstance(value, str) or not _RFC3339_DATE_TIME.fullmatch(value):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


def load_task_contract_schema() -> dict[str, Any]:
    schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def validate_task_contract(contract: Any) -> dict[str, Any]:
    """Validate and return a contract without mutating it or authorizing actions."""
    formats = FormatChecker()
    formats.checks("date-time")(_is_rfc3339_date_time)
    validator = Draft202012Validator(load_task_contract_schema(), format_checker=formats)
    errors = sorted(validator.iter_errors(contract), key=lambda error: (list(error.absolute_path), error.message))
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise TaskContractValidationError(details)
    return contract
