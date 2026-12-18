"""Matching of the reported trips with the position records of their vehicles.

Each trip is checked against the records of its vehicle between its reported
start and end. Each vehicle and day is measured by the records that fall
outside every trip, and by the runs of movement far from the terminals that no
trip covers.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from itertools import pairwise

from abexa_characterization.data_consistency.trip_reading import (
    PositionRecord,
    Terminal,
    Trip,
)

MOVING_KMH = 5.0
MIN_TERMINAL_METRES = 150.0
SEARCH = timedelta(minutes=40)
LAG_TOLERANCE = timedelta(minutes=5)
GAP_TOLERANCE = timedelta(minutes=5)
KM_TOLERANCE = 0.10
ROUTE_SHARE = 0.9
FAR_METRES = 1000.0
SEGMENT_BREAK = timedelta(minutes=10)
MIN_SEGMENT_KM = 2.0
CHECKS = ("records", "continuity", "departure", "arrival", "distance", "route")
_LEAVE_MARGIN = timedelta(minutes=5)
_EARTH_METRES = 6_371_000.0
_METRES_PER_KM = 1000.0
_SECONDS_PER_MINUTE = 60.0
_TERMINALS_PER_ROUTE = 2


@dataclass(frozen=True)
class Timeline:
    """The position records of one vehicle in order, with their moments."""

    records: tuple[PositionRecord, ...]
    moments: tuple[datetime, ...]


@dataclass(frozen=True)
class TripCheck:
    """The position records of a trip, measured against what the trip reports."""

    trip: Trip
    records: int
    max_gap_minutes: float
    departure_lag: float | None
    arrival_lag: float | None
    gps_km: float
    route_share: float | None
    failed: tuple[str, ...]


@dataclass(frozen=True)
class OutsideSegment:
    """A run of position records outside every trip that goes far from terminals."""

    device: str
    start: datetime
    end: datetime
    km: float
    farthest_metres: float


@dataclass(frozen=True)
class VehicleDay:
    """How the trips of one vehicle bound its position records on one day."""

    device: str
    day: date
    records: int
    trips: int
    inside: int
    inside_other_only: int
    moving_outside: int
    km_outside: float
    segments: tuple[OutsideSegment, ...]


def timeline_of(records: list[PositionRecord]) -> Timeline:
    """Return the records in the order of their moments."""
    ordered = tuple(sorted(records, key=lambda record: record.moment))
    return Timeline(ordered, tuple(record.moment for record in ordered))


def check_trip(
    trip: Trip, timeline: Timeline, terminals: dict[str, dict[str, Terminal]]
) -> TripCheck:
    """Measure the records of a trip, and list the checks that it fails."""
    inside = _between(timeline, trip.start, trip.end)
    route_terminals = terminals.get(trip.route, {})
    departure = _departure(timeline, trip.start, route_terminals.get(trip.side))
    arrival = _arrival(timeline, trip.end, _destination(route_terminals, trip.side))
    departure_lag = None if departure is None else minutes(departure - trip.start)
    arrival_lag = None if arrival is None else minutes(arrival - trip.end)
    gps_km = path_metres(inside) / _METRES_PER_KM
    labelled = [record for record in inside if record.route]
    route_share = (
        sum(record.route == trip.route for record in labelled) / len(labelled)
        if labelled
        else None
    )
    max_gap = _max_gap(inside, trip.start, trip.end)
    tolerance = minutes(LAG_TOLERANCE)
    passed = {
        "records": bool(inside),
        "continuity": max_gap <= minutes(GAP_TOLERANCE),
        "departure": departure_lag is not None and abs(departure_lag) <= tolerance,
        "arrival": arrival_lag is not None and abs(arrival_lag) <= tolerance,
        "distance": bool(trip.km)
        and abs(gps_km / (trip.km or 1.0) - 1.0) <= KM_TOLERANCE,
        "route": route_share is not None and route_share >= ROUTE_SHARE,
    }
    return TripCheck(
        trip=trip,
        records=len(inside),
        max_gap_minutes=max_gap,
        departure_lag=departure_lag,
        arrival_lag=arrival_lag,
        gps_km=gps_km,
        route_share=route_share,
        failed=tuple(check for check in CHECKS if not passed[check]),
    )


def vehicle_days(
    device: str,
    timeline: Timeline,
    trips: list[Trip],
    terminals: dict[str, dict[str, Terminal]],
    completed: str,
) -> list[VehicleDay]:
    """Measure, for each day, the records of a vehicle outside its trips."""
    records = timeline.records
    inside_any = [False] * len(records)
    inside_completed = [False] * len(records)

    for trip in trips:
        first = bisect_left(timeline.moments, trip.start)
        last = bisect_right(timeline.moments, trip.end)

        for index in range(first, last):
            inside_any[index] = True
            inside_completed[index] |= trip.status == completed

    places = [
        terminal for sides in terminals.values() for terminal in sides.values()
    ]
    segments = _far_segments(device, records, inside_any, places)
    indexes_by_day: dict[date, list[int]] = defaultdict(list)

    for index, record in enumerate(records):
        indexes_by_day[record.moment.date()].append(index)

    results: list[VehicleDay] = []

    for day, indexes in sorted(indexes_by_day.items()):
        outside = [index for index in indexes if not inside_any[index]]
        results.append(
            VehicleDay(
                device=device,
                day=day,
                records=len(indexes),
                trips=sum(trip.start.date() == day for trip in trips),
                inside=len(indexes) - len(outside),
                inside_other_only=sum(
                    inside_any[index] and not inside_completed[index]
                    for index in indexes
                ),
                moving_outside=sum(
                    records[index].speed >= MOVING_KMH for index in outside
                ),
                km_outside=sum(
                    metres(records[index - 1], records[index])
                    for index in outside
                    if index > 0 and not inside_any[index - 1]
                )
                / _METRES_PER_KM,
                segments=tuple(
                    segment for segment in segments if segment.start.date() == day
                ),
            )
        )

    return results


def path_metres(records: list[PositionRecord]) -> float:
    """Return the length of the path through the records, in metres."""
    return sum(metres(first, second) for first, second in pairwise(records))


def metres(
    first: PositionRecord | Terminal, second: PositionRecord | Terminal
) -> float:
    """Return the great-circle distance between two places, in metres."""
    first_latitude = math.radians(first.latitude)
    second_latitude = math.radians(second.latitude)
    latitude_change = second_latitude - first_latitude
    longitude_change = math.radians(second.longitude - first.longitude)
    haversine = (
        math.sin(latitude_change / 2) ** 2
        + math.cos(first_latitude)
        * math.cos(second_latitude)
        * math.sin(longitude_change / 2) ** 2
    )
    return 2 * _EARTH_METRES * math.asin(math.sqrt(haversine))


def minutes(delta: timedelta) -> float:
    """Return a duration in minutes."""
    return delta.total_seconds() / _SECONDS_PER_MINUTE


def _between(
    timeline: Timeline, first: datetime, last: datetime
) -> list[PositionRecord]:
    start = bisect_left(timeline.moments, first)
    end = bisect_right(timeline.moments, last)
    return list(timeline.records[start:end])


def _departure(
    timeline: Timeline, start: datetime, origin: Terminal | None
) -> datetime | None:
    """Return the last moment inside the origin before the vehicle leaves it."""

    if origin is None:
        return None

    radius = max(origin.radius, MIN_TERMINAL_METRES)
    last_inside: datetime | None = None

    for record in _between(timeline, start - SEARCH, start + SEARCH):
        if metres(record, origin) <= radius:
            last_inside = record.moment
        elif last_inside is not None and record.moment > start - _LEAVE_MARGIN:
            return last_inside

    return last_inside


def _arrival(
    timeline: Timeline, end: datetime, destination: Terminal | None
) -> datetime | None:
    """Return the first moment inside the destination near the end of a trip."""

    if destination is None:
        return None

    radius = max(destination.radius, MIN_TERMINAL_METRES)

    for record in _between(timeline, end - SEARCH, end + SEARCH):
        if metres(record, destination) <= radius:
            return record.moment

    return None


def _destination(terminals: dict[str, Terminal], side: str) -> Terminal | None:
    others = [terminal for key, terminal in terminals.items() if key != side]
    complete = len(terminals) == _TERMINALS_PER_ROUTE and side in terminals
    return others[0] if complete else None


def _max_gap(inside: list[PositionRecord], start: datetime, end: datetime) -> float:
    moments = [start, *(record.moment for record in inside), end]
    return max(minutes(second - first) for first, second in pairwise(moments))


def _far_segments(
    device: str,
    records: tuple[PositionRecord, ...],
    inside: list[bool],
    places: list[Terminal],
) -> list[OutsideSegment]:
    """Return the runs of outside records that travel far from every terminal."""
    runs: list[list[PositionRecord]] = []
    current: list[PositionRecord] = []

    for record, is_inside in zip(records, inside, strict=True):
        broken = bool(current) and record.moment - current[-1].moment > SEGMENT_BREAK

        if is_inside or broken:
            runs.append(current)
            current = []

        if not is_inside:
            current.append(record)

    runs.append(current)
    segments: list[OutsideSegment] = []

    for run in runs:
        km = path_metres(run) / _METRES_PER_KM

        if not run or km < MIN_SEGMENT_KM or not places:
            continue

        farthest = max(
            min(metres(record, place) for place in places) for record in run
        )

        if farthest >= FAR_METRES:
            segments.append(
                OutsideSegment(device, run[0].moment, run[-1].moment, km, farthest)
            )

    return segments
