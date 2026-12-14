"""Typed access to the values that the json and tomllib modules return."""

from __future__ import annotations

import json
from typing import TypeAlias, cast

Scalar: TypeAlias = str | int | float | bool | None


def load_json(text: str) -> object:
    """Parse a JSON document, and raise ValueError when it is not valid."""
    document: object = json.loads(text)
    return document


def as_dict(value: object) -> dict[str, object] | None:
    """Return the value as a JSON object, or None when it is another type."""

    if isinstance(value, dict):
        return cast("dict[str, object]", value)

    return None


def as_list(value: object) -> list[object] | None:
    """Return the value as a JSON array, or None when it is another type."""

    if isinstance(value, list):
        return cast("list[object]", value)

    return None


def get_dict(mapping: dict[str, object], key: str) -> dict[str, object]:
    """Return the object at a key, or an empty object."""
    return as_dict(mapping.get(key)) or {}


def get_list(mapping: dict[str, object], key: str) -> list[object]:
    """Return the array at a key, or an empty array."""
    return as_list(mapping.get(key)) or []


def get_str(mapping: dict[str, object], key: str) -> str:
    """Return the string at a key, or an empty string."""
    value = mapping.get(key)
    return value if isinstance(value, str) else ""


def get_number(mapping: dict[str, object], key: str) -> float | None:
    """Return the number at a key, or None."""
    value = mapping.get(key)

    if isinstance(value, bool) or not isinstance(value, int | float):
        return None

    return float(value)


def to_scalar(value: object) -> Scalar:
    """Return a JSON scalar as it is, and any other value as its text."""

    if value is None or isinstance(value, str | int | float | bool):
        return value

    return str(value)
