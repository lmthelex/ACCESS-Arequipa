"""Replacement of identifiers and dates in paths and topics by placeholders."""

import re

_NUMBER = re.compile(r"^-?\d+$")
_HEXADECIMAL = re.compile(r"^[0-9A-Fa-f-]{16,}$")
_MIXED_IDENTIFIER = re.compile(r"^(?=(?:\D*\d){4})[\w.-]{6,}$")
_DASHED_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$|^\d{2}-\d{2}-\d{4}$")
_COMPACT_DATE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_FIRST_YEAR = 1990
_LAST_YEAR = 2100


def normalize_segment(segment: str) -> str:
    """Return a placeholder for an identifier or a date, or the segment itself."""

    if _is_date(segment):
        return "{date}"

    if (
        _NUMBER.match(segment)
        or _HEXADECIMAL.match(segment)
        or _MIXED_IDENTIFIER.match(segment)
    ):
        return "{id}"

    return segment


def normalize_path(path: str) -> str:
    """Replace the identifiers and dates in every segment of a path or topic."""
    return "/".join(normalize_segment(segment) for segment in path.split("/"))


def _is_date(segment: str) -> bool:
    if _DASHED_DATE.match(segment):
        return True

    compact = _COMPACT_DATE.match(segment)

    if compact is None:
        return False

    year, month, day = (int(part) for part in compact.groups())
    return _FIRST_YEAR <= year <= _LAST_YEAR and 1 <= month <= 12 and 1 <= day <= 31
