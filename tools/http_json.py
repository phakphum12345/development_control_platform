"""Strict JSON request-body decoding shared by the Gateway and Local Auth Proxy."""
from __future__ import annotations

import json
import math
from typing import Any


class StrictJSONError(ValueError):
    """Request JSON is malformed, ambiguous, or not a JSON object."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise StrictJSONError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_non_finite(value: str) -> None:
    raise StrictJSONError("Non-finite JSON number is not permitted")


def _finite_float(value: str) -> float:
    number = float(value)
    if not math.isfinite(number):
        raise StrictJSONError("JSON number is outside the finite range")
    return number


MAX_JSON_NESTING_DEPTH = 64


def _enforce_nesting_limit(decoded: str) -> None:
    """Reject structural nesting beyond the limit without recursive parsing."""
    depth = 0
    in_string = False
    escaped = False
    for char in decoded:
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char in "[{":
            depth += 1
            if depth > MAX_JSON_NESTING_DEPTH:
                raise StrictJSONError("JSON nesting exceeds the maximum depth")
        elif char in "]}":
            depth -= 1


def strict_json_object(raw: bytes) -> dict[str, Any]:
    """Decode one UTF-8 JSON object; reject duplicate keys and NaN/Infinity.

    The object-pairs hook is applied recursively, so duplicate keys in nested
    objects are rejected as well. This function performs no I/O and does not
    mutate the supplied bytes.
    """
    if not isinstance(raw, bytes):
        raise StrictJSONError("Request body must be bytes")
    try:
        decoded = raw.decode("utf-8")
        _enforce_nesting_limit(decoded)
        value = json.loads(
            decoded,
            object_pairs_hook=_unique_object,
            parse_float=_finite_float,
            parse_constant=_reject_non_finite,
        )
    except StrictJSONError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError) as exc:
        raise StrictJSONError("Request body must be unambiguous UTF-8 JSON") from exc
    if not isinstance(value, dict):
        raise StrictJSONError("Request body must be a JSON object")
    return value
