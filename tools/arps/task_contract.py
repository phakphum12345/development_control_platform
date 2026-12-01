"""Versioned ARPS task-contract validation; validation never grants authority."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker


_SCHEMA_PATH = Path(__file__).resolve().parents[2] / "schemas" / "arps-task-contract.schema.json"


class TaskContractValidationError(ValueError):
    """Raised when an ARPS task contract violates its schema."""


def load_task_contract_schema() -> dict[str, Any]:
    schema = json.loads(_SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return schema


def validate_task_contract(contract: Any) -> dict[str, Any]:
    """Validate and return a contract without mutating it or authorizing actions."""
    validator = Draft202012Validator(load_task_contract_schema(), format_checker=FormatChecker())
    errors = sorted(validator.iter_errors(contract), key=lambda error: (list(error.absolute_path), error.message))
    if errors:
        details = "; ".join(
            f"{'/'.join(str(part) for part in error.absolute_path) or '<root>'}: {error.message}"
            for error in errors
        )
        raise TaskContractValidationError(details)
    return contract
