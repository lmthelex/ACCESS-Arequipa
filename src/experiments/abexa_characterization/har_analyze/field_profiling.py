"""Profiles of the fields of a data source."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from abexa_characterization.common.json_access import Scalar
from abexa_characterization.common.source_grouping import DataSource
from abexa_characterization.har_analyze.timestamp_parsing import (
    TimestampFormat,
    detect_format,
)

_NUMERIC_TEXT = re.compile(r"^-?\d+([.,]\d+)?$")
_LETTERS = re.compile(r"[^\W\d_]+")
_DIGITS = re.compile(r"\d+")
_MAX_PATTERN = 40
_MAX_EXAMPLE = 30
_MAX_DISTINCT = 10_000
_SHORT_RUN = 4


@dataclass(frozen=True)
class FieldProfile:
    """The type, emptiness, pattern and timestamp format of one field."""

    group: str
    key: str
    records: int
    empty_share: float
    types: tuple[str, ...]
    pattern: str
    pattern_share: float
    timestamp_format: TimestampFormat | None
    example: str
    distinct_texts: tuple[str, ...]

    @property
    def name(self) -> str:
        """Return the field name, prefixed with the path of its group."""
        return f"{self.group}.{self.key}" if self.group else self.key


def profile_source(source: DataSource) -> list[FieldProfile]:
    """Profile every field of every group of records of a data source."""
    profiles: list[FieldProfile] = []

    for group, records in source.groups.items():
        values_by_key: dict[str, list[Scalar]] = {}

        for record in records:
            for key, value in record.values.items():
                values_by_key.setdefault(key, []).append(value)

        profiles.extend(
            _profile_field(group, key, values, len(records))
            for key, values in values_by_key.items()
        )

    return profiles


def _profile_field(
    group: str, key: str, values: list[Scalar], total: int
) -> FieldProfile:
    filled = [value for value in values if not _is_empty(value)]
    patterns = Counter(_pattern(value) for value in filled)
    pattern, pattern_count = patterns.most_common(1)[0] if patterns else ("", 0)
    distinct = dict.fromkeys(
        str(value)
        for value in filled
        if isinstance(value, str | int) and not isinstance(value, bool)
    )
    return FieldProfile(
        group=group,
        key=key,
        records=total,
        empty_share=1 - len(filled) / total if total else 0.0,
        types=tuple(sorted({_type_name(value) for value in filled})),
        pattern=pattern,
        pattern_share=pattern_count / len(filled) if filled else 0.0,
        timestamp_format=detect_format(filled, key),
        example=_example(filled),
        distinct_texts=tuple(list(distinct)[:_MAX_DISTINCT]),
    )


def _is_empty(value: Scalar) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _type_name(value: Scalar) -> str:
    if isinstance(value, bool):
        return "bool"

    if isinstance(value, int):
        return "int"

    if isinstance(value, float):
        return "float"

    return "numeric string" if _NUMERIC_TEXT.match(str(value)) else "string"


def _pattern(value: Scalar) -> str:
    if isinstance(value, bool):
        return "true or false"

    masked = _DIGITS.sub(_digit_run, _LETTERS.sub(_letter_run, str(value)))
    return masked if len(masked) <= _MAX_PATTERN else f"{masked[:_MAX_PATTERN]}..."


def _letter_run(match: re.Match[str]) -> str:
    return "a" if len(match.group()) == 1 else "A"


def _digit_run(match: re.Match[str]) -> str:
    length = len(match.group())
    return "9" * length if length <= _SHORT_RUN else f"9{{{length}}}"


def _example(filled: list[Scalar]) -> str:
    if not filled:
        return ""

    first = filled[0]
    text = str(first).lower() if isinstance(first, bool) else str(first)
    return text if len(text) <= _MAX_EXAMPLE else f"{text[:_MAX_EXAMPLE]}..."
