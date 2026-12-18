"""Detection and parsing of the timestamp formats of field values."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from abexa_characterization.common.json_access import Scalar
from abexa_characterization.har_analyze.name_words import words_of

_ISO = re.compile(
    r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?$"
)
_SLASHED = re.compile(
    r"^(\d{1,2})/(\d{1,2})/(\d{4})"
    r"(?: (\d{1,2}):(\d{2})(?::(\d{2}))?(?: ?([AaPp])\.? ?[Mm]\.?)?)?$"
)
_DOTNET = re.compile(r"^/Date\((-?\d+)([+-]\d{4})?\)/$")
_DATE_ONLY = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
_TIME_ONLY = re.compile(r"^\d{1,2}:\d{2}(?::\d{2})?$")
_EPOCH_DIGITS = re.compile(r"^\d{10}(\d{3})?$")
_TIME_WORDS = frozenset(
    {"fecha", "hora", "time", "date", "stamp", "timestamp", "ts", "at", "created"}
)
_EPOCH_FIRST = 946_684_800
_EPOCH_LAST = 4_102_444_800
_MILLISECONDS = 1000
_MILLISECOND_DIGITS = 13
_MATCH_SHARE = 0.9
_LAST_MONTH = 12
_NOON = 12


@dataclass(frozen=True)
class TimestampFormat:
    """A timestamp format found in the values of a field."""

    label: str
    kind: str
    absolute: bool
    has_date: bool
    has_time: bool


def detect_format(values: list[Scalar], field_name: str) -> TimestampFormat | None:
    """Return the timestamp format of most values of a field, or None."""
    texts = [
        str(value).strip()
        for value in values
        if value is not None and not isinstance(value, bool | float)
    ]
    texts = [text for text in texts if text]

    if not texts:
        return None

    detectors: tuple[Callable[[list[str]], TimestampFormat | None], ...] = (
        _detect_iso,
        _detect_slashed,
        _detect_dotnet,
        _detect_date_only,
        _detect_time_only,
    )

    for detector in detectors:
        detected = detector(texts)

        if detected is not None:
            return detected

    if words_of(field_name) & _TIME_WORDS:
        return _detect_epoch(texts)

    return None


def parse_timestamp(
    value: Scalar, timestamp_format: TimestampFormat
) -> datetime | None:
    """Parse a value, as a naive local time or an aware time, or return None."""

    if value is None or isinstance(value, bool):
        return None

    text = str(value).strip()
    parser = _PARSERS.get(timestamp_format.kind)

    if parser is None:
        return None

    try:
        return parser(text)
    except (ValueError, OverflowError, OSError):
        return None


def nominal_seconds(moment: datetime) -> float:
    """Return the epoch seconds of a time, reading a naive time as UTC."""

    if moment.tzinfo is None:
        return moment.replace(tzinfo=UTC).timestamp()

    return moment.timestamp()


def _matches(
    pattern: re.Pattern[str], texts: list[str]
) -> list[re.Match[str]] | None:
    matches = [match for text in texts if (match := pattern.match(text))]
    return matches if len(matches) >= _MATCH_SHARE * len(texts) else None


def _detect_iso(texts: list[str]) -> TimestampFormat | None:
    matches = _matches(_ISO, texts)

    if matches is None:
        return None

    with_offset = all(match.group(1) for match in matches)
    label = "yyyy-mm-dd HH:MM:SS" + (" with UTC offset" if with_offset else "")
    return TimestampFormat(label, "iso", with_offset, True, True)


def _detect_slashed(texts: list[str]) -> TimestampFormat | None:
    matches = _matches(_SLASHED, texts)

    if matches is None:
        return None

    day_first = any(int(match.group(1)) > _LAST_MONTH for match in matches)
    month_first = any(int(match.group(2)) > _LAST_MONTH for match in matches)
    has_time = any(match.group(4) for match in matches)
    time_label = " HH:MM:SS" if has_time else ""

    if month_first and not day_first:
        return TimestampFormat(
            f"mm/dd/yyyy{time_label}", "mdy", False, True, has_time
        )

    note = "" if day_first else ", day first assumed"
    return TimestampFormat(
        f"dd/mm/yyyy{time_label}{note}", "dmy", False, True, has_time
    )


def _detect_dotnet(texts: list[str]) -> TimestampFormat | None:
    if _matches(_DOTNET, texts) is None:
        return None

    return TimestampFormat("/Date(milliseconds)/", "dotnet", True, True, True)


def _detect_date_only(texts: list[str]) -> TimestampFormat | None:
    if _matches(_DATE_ONLY, texts) is None:
        return None

    return TimestampFormat("yyyy-mm-dd", "date", False, True, False)


def _detect_time_only(texts: list[str]) -> TimestampFormat | None:
    if _matches(_TIME_ONLY, texts) is None:
        return None

    return TimestampFormat("HH:MM:SS, time of day", "time", False, False, True)


def _detect_epoch(texts: list[str]) -> TimestampFormat | None:
    matches = _matches(_EPOCH_DIGITS, texts)

    if matches is None:
        return None

    milliseconds = all(
        len(match.group()) == _MILLISECOND_DIGITS for match in matches
    )
    divisor = _MILLISECONDS if milliseconds else 1

    if not all(
        _EPOCH_FIRST <= int(match.group()) / divisor <= _EPOCH_LAST
        for match in matches
    ):
        return None

    if milliseconds:
        return TimestampFormat("epoch milliseconds", "epoch_ms", True, True, True)

    return TimestampFormat("epoch seconds", "epoch_s", True, True, True)


def _parse_iso(text: str) -> datetime | None:
    if _ISO.match(text) is None:
        return None

    return datetime.fromisoformat(text.replace(" ", "T", 1))


def _parse_day_first(text: str) -> datetime | None:
    return _parse_slashed(text, day_first=True)


def _parse_month_first(text: str) -> datetime | None:
    return _parse_slashed(text, day_first=False)


def _parse_slashed(text: str, day_first: bool) -> datetime | None:
    match = _SLASHED.match(text)

    if match is None:
        return None

    first, second, year = (int(match.group(index)) for index in (1, 2, 3))
    day, month = (first, second) if day_first else (second, first)
    hour = int(match.group(4) or 0)
    meridiem = (match.group(7) or "").lower()

    if meridiem == "p" and hour < _NOON:
        hour += _NOON
    elif meridiem == "a" and hour == _NOON:
        hour = 0

    minute = int(match.group(5) or 0)
    second_of_minute = int(match.group(6) or 0)
    return datetime(year, month, day, hour, minute, second_of_minute)


def _parse_dotnet(text: str) -> datetime | None:
    match = _DOTNET.match(text)

    if match is None:
        return None

    return datetime.fromtimestamp(int(match.group(1)) / _MILLISECONDS, tz=UTC)


def _parse_epoch_seconds(text: str) -> datetime | None:
    return datetime.fromtimestamp(int(text), tz=UTC)


def _parse_epoch_milliseconds(text: str) -> datetime | None:
    return datetime.fromtimestamp(int(text) / _MILLISECONDS, tz=UTC)


def _parse_date_only(text: str) -> datetime | None:
    match = _DATE_ONLY.match(text)

    if match is None:
        return None

    year, month, day = (int(part) for part in match.groups())
    return datetime(year, month, day)


_PARSERS: dict[str, Callable[[str], datetime | None]] = {
    "iso": _parse_iso,
    "dmy": _parse_day_first,
    "mdy": _parse_month_first,
    "dotnet": _parse_dotnet,
    "epoch_s": _parse_epoch_seconds,
    "epoch_ms": _parse_epoch_milliseconds,
    "date": _parse_date_only,
}
