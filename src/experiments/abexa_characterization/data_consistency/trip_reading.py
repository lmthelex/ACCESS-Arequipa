"""Reading of the downloaded trips, position records and terminals of one day.

The names of the fields come from the [fields] table of the platform settings,
so the code holds none of them. The route, the status and the device of a
reply come from the name of its file.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

from abexa_characterization.common.download_layout import key_values, reply_files
from abexa_characterization.common.json_access import (
    as_dict,
    get_number,
    load_json,
    select_values,
    to_scalar,
)
from abexa_characterization.common.settings import LOGGER_NAME

FIELD_KEYS = (
    "trip_rows",
    "trip_device",
    "trip_side",
    "trip_start",
    "trip_end",
    "trip_km",
    "record_rows",
    "record_time",
    "record_latitude",
    "record_longitude",
    "record_speed",
    "record_route",
    "control_rows",
    "control_side",
    "control_type",
    "control_latitude",
    "control_longitude",
    "control_radius",
    "terminal_type",
    "completed_status",
)
_TRIPS = "trips"
_POSITIONS = "positions"
_CONTROL_POINTS = "control_points"
_ROUTE = "route"
_STATUS = "status"
_DEVICE = "device"
_RECORD_TIME_FORMAT = "%d/%m/%Y %H:%M:%S"
_LOGGER = logging.getLogger(LOGGER_NAME)


@dataclass(frozen=True)
class Trip:
    """A trip of a vehicle, with the route and the status that its query asked."""

    route: str
    status: str
    device: str
    side: str
    start: datetime
    end: datetime
    km: float | None


@dataclass(frozen=True)
class PositionRecord:
    """A position record of a vehicle."""

    moment: datetime
    latitude: float
    longitude: float
    speed: float
    route: str


@dataclass(frozen=True)
class Terminal:
    """The terminal of one side of a route, with its radius in metres."""

    route: str
    side: str
    latitude: float
    longitude: float
    radius: float


def read_trips(folder: Path, names: dict[str, str], day: date) -> list[Trip]:
    """Read the trips of every route and status, leaving out rows without times.

    A trip whose end comes before its start ends on the next day.
    """
    trips: list[Trip] = []
    skipped = 0

    for path in reply_files(folder, _TRIPS):
        key = key_values(path)

        for mapping in _rows(path, names["trip_rows"]):
            start = _clock(mapping, names["trip_start"], day)
            end = _clock(mapping, names["trip_end"], day)

            if start is None or end is None:
                skipped += 1
                continue

            if end < start:
                end += timedelta(days=1)

            trips.append(
                Trip(
                    route=key.get(_ROUTE, ""),
                    status=key.get(_STATUS, ""),
                    device=_text(mapping, names["trip_device"]),
                    side=_text(mapping, names["trip_side"]),
                    start=start,
                    end=end,
                    km=_number(mapping, names["trip_km"]),
                )
            )

    _log_skipped(skipped, "trips")
    return trips


def read_records(
    folder: Path, names: dict[str, str]
) -> dict[str, list[PositionRecord]]:
    """Read the position records of each device, in the order of their moments."""
    records: dict[str, list[PositionRecord]] = {}
    skipped = 0

    for path in reply_files(folder, _POSITIONS):
        device = key_values(path).get(_DEVICE, path.stem)
        own: list[PositionRecord] = []

        for mapping in _rows(path, names["record_rows"]):
            record = _record(mapping, names)

            if record is None:
                skipped += 1
            else:
                own.append(record)

        if own:
            records[device] = sorted(own, key=lambda record: record.moment)

    _log_skipped(skipped, "position records")
    return records


def read_terminals(
    folder: Path, names: dict[str, str]
) -> dict[str, dict[str, Terminal]]:
    """Read the terminals of each route, keyed by route and then by side."""
    terminals: dict[str, dict[str, Terminal]] = {}

    for path in reply_files(folder, _CONTROL_POINTS):
        route = key_values(path).get(_ROUTE, "")

        for mapping in _rows(path, names["control_rows"]):
            latitude = _number(mapping, names["control_latitude"])
            longitude = _number(mapping, names["control_longitude"])
            is_terminal = (
                _text(mapping, names["control_type"]) == names["terminal_type"]
            )

            if not is_terminal or latitude is None or longitude is None:
                continue

            side = _text(mapping, names["control_side"])
            terminals.setdefault(route, {})[side] = Terminal(
                route=route,
                side=side,
                latitude=latitude,
                longitude=longitude,
                radius=_number(mapping, names["control_radius"]) or 0.0,
            )

    return terminals


def _rows(path: Path, rows_path: str) -> list[dict[str, object]]:
    try:
        document = load_json(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _LOGGER.warning("%s cannot be read and is skipped", path.name)
        return []

    rows = (as_dict(value) for value in select_values(document, rows_path))
    return [row for row in rows if row is not None]


def _record(
    mapping: dict[str, object], names: dict[str, str]
) -> PositionRecord | None:
    latitude = _number(mapping, names["record_latitude"])
    longitude = _number(mapping, names["record_longitude"])

    try:
        moment = datetime.strptime(
            _text(mapping, names["record_time"]), _RECORD_TIME_FORMAT
        )
    except ValueError:
        return None

    if latitude is None or longitude is None:
        return None

    return PositionRecord(
        moment=moment,
        latitude=latitude,
        longitude=longitude,
        speed=_number(mapping, names["record_speed"]) or 0.0,
        route=_text(mapping, names["record_route"]),
    )


def _clock(mapping: dict[str, object], key: str, day: date) -> datetime | None:
    try:
        return datetime.combine(day, time.fromisoformat(_text(mapping, key)))
    except ValueError:
        return None


def _number(mapping: dict[str, object], key: str) -> float | None:
    number = get_number(mapping, key)

    if number is not None:
        return number

    try:
        return float(_text(mapping, key))
    except ValueError:
        return None


def _text(mapping: dict[str, object], key: str) -> str:
    scalar = to_scalar(mapping.get(key))
    return "" if scalar is None else str(scalar)


def _log_skipped(skipped: int, label: str) -> None:
    if skipped:
        _LOGGER.warning("%d %s without usable values are left out", skipped, label)
