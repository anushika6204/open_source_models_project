"""Step 5: strict JSON parsing and schema validation."""
from __future__ import annotations

import json
from typing import Any

from jsonschema import Draft202012Validator

from .step03_guardrails import ValidationFailed


def _no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("duplicate keys")
    return dict(pairs)


def _no_constants(name: str) -> None:
    raise ValueError(f"non-standard JSON constant {name}")


def parse_strict(raw: str, schema: dict[str, Any]) -> dict[str, Any]:
    """Accept only a bare JSON object matching the schema: no prose, no code fences."""
    try:
        data = json.loads(raw.strip(), object_pairs_hook=_no_duplicates,
                          parse_constant=_no_constants)
    except (ValueError, RecursionError) as exc:
        raise ValidationFailed(f"not valid JSON: {exc}") from exc
    errors = sorted(Draft202012Validator(schema).iter_errors(data), key=str)
    if errors:
        raise ValidationFailed(f"schema violation: {errors[0].message}")
    return data


ANSWER_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {"answer": {"type": "string", "minLength": 1},
                   "confidence": {"type": "number", "minimum": 0, "maximum": 1}},
    "required": ["answer", "confidence"],
    "additionalProperties": False,
}
