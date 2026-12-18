"""Check whether the reported trips agree with the position records of the buses.

The task reads the trips, the position records and the terminals that the
download task saved for the days asked, checks every trip against the records
of its vehicle, and measures the records that no trip covers. It writes
<days>.md with the summary and <days>.csv with one row per trip in the
outputs, where <days> is the day or first_last.
"""

from __future__ import annotations

import argparse
import csv
import logging
import statistics
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from itertools import pairwise
from pathlib import Path

from abexa_characterization.common.download_layout import day_folder
from abexa_characterization.common.markdown_tables import table
from abexa_characterization.common.platform_settings import SettingsError, read_names
from abexa_characterization.common.settings import (
    DOWNLOADS,
    LOGGER_NAME,
    OUTPUTS_FOLDER,
    PLATFORM_SETTINGS,
    add_day_arguments,
    chosen_days,
    configure_logging,
    days_label,
)
from abexa_characterization.data_consistency.trip_matching import (
    CHECKS,
    FAR_METRES,
    GAP_TOLERANCE,
    KM_TOLERANCE,
    LAG_TOLERANCE,
    MIN_SEGMENT_KM,
    MIN_TERMINAL_METRES,
    MOVING_KMH,
    ROUTE_SHARE,
    SEARCH,
    SEGMENT_BREAK,
    Timeline,
    TripCheck,
    VehicleDay,
    check_trip,
    minutes,
    timeline_of,
    vehicle_days,
)
from abexa_characterization.data_consistency.trip_reading import (
    FIELD_KEYS,
    PositionRecord,
    Terminal,
    Trip,
    read_records,
    read_terminals,
    read_trips,
)

_LOGGER = logging.getLogger(LOGGER_NAME)
_DEFAULT_OUTPUTS = OUTPUTS_FOLDER / "data_consistency"
_LONG_TRIP = timedelta(hours=4)
_PERCENT = 100.0
_LISTED_SEGMENTS = 20
_TERMINALS_PER_ROUTE = 2
_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
_CHECK_TEXTS = {
    "records": "The vehicle has position records between the start and the end",
    "continuity": "No gap between records, or from the start or to the end, "
    f"is longer than {minutes(GAP_TOLERANCE):.0f} min",
    "departure": "The vehicle leaves the origin terminal within "
    f"{minutes(LAG_TOLERANCE):.0f} min of the reported start",
    "arrival": "The vehicle reaches the destination terminal within "
    f"{minutes(LAG_TOLERANCE):.0f} min of the reported end",
    "distance": "The distance of the records is within "
    f"{_PERCENT * KM_TOLERANCE:.0f}% of the reported km",
    "route": f"At least {_PERCENT * ROUTE_SHARE:.0f}% of the records carry the "
    "route of the trip",
}


def main() -> None:
    """Check the trips of the days asked and write the results.

    The task is idempotent. It only reads the downloads, and it writes its
    output files again from them on each run.
    """
    configure_logging()
    arguments = _parser().parse_args()
    days = chosen_days(arguments)
    outputs: Path = arguments.outputs

    try:
        names = read_names(arguments.settings, "fields", FIELD_KEYS)
    except SettingsError as error:
        _LOGGER.error("%s", error)
        raise SystemExit(1) from None

    trips, timelines, terminals = _read_days(arguments.downloads, days, names)

    if not trips:
        _LOGGER.error("No trips in the downloads of the days asked")
        raise SystemExit(1)

    completed = names["completed_status"]
    empty = timeline_of([])
    checks = [
        check_trip(trip, timelines.get(trip.device, empty), terminals)
        for trip in trips
    ]
    trips_by_device: dict[str, list[Trip]] = defaultdict(list)

    for trip in trips:
        trips_by_device[trip.device].append(trip)

    vehicles = [
        result
        for device, timeline in sorted(timelines.items())
        for result in vehicle_days(
            device, timeline, trips_by_device.get(device, []), terminals, completed
        )
        if result.day in days
    ]
    label = days_label(days)
    outputs.mkdir(parents=True, exist_ok=True)
    summary_path = outputs / f"{label}.md"
    summary = _render(days, trips, checks, vehicles, timelines, terminals, completed)
    summary_path.write_text(summary, encoding="utf-8")
    _write_csv(outputs / f"{label}.csv", checks)
    _LOGGER.info(
        "%d trips and %d vehicle days checked, results in %s",
        len(checks),
        len(vehicles),
        summary_path,
    )


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    add_day_arguments(parser)
    parser.add_argument(
        "--downloads",
        type=Path,
        default=DOWNLOADS,
        help="Folder of the downloads, one folder per day",
    )
    parser.add_argument(
        "--settings",
        type=Path,
        default=PLATFORM_SETTINGS,
        help="TOML file whose [fields] table names the fields to read",
    )
    parser.add_argument(
        "--outputs",
        type=Path,
        default=_DEFAULT_OUTPUTS,
        help="Folder where the task writes its files",
    )
    return parser


def _read_days(
    downloads: Path, days: list[date], names: dict[str, str]
) -> tuple[list[Trip], dict[str, Timeline], dict[str, dict[str, Terminal]]]:
    """Read every day, and join the records of each vehicle across the days."""
    trips: list[Trip] = []
    records: dict[str, list[PositionRecord]] = defaultdict(list)
    terminals: dict[str, dict[str, Terminal]] = {}

    for day in days:
        folder = day_folder(downloads, day)
        trips.extend(read_trips(folder, names, day))
        terminals.update(read_terminals(folder, names))

        for device, own in read_records(folder, names).items():
            records[device].extend(own)

    _LOGGER.info(
        "%d trips, %d vehicles with records, terminals of %d routes",
        len(trips),
        len(records),
        len(terminals),
    )
    timelines = {device: timeline_of(own) for device, own in records.items()}
    return trips, timelines, terminals


def _render(
    days: list[date],
    trips: list[Trip],
    checks: list[TripCheck],
    vehicles: list[VehicleDay],
    timelines: dict[str, Timeline],
    terminals: dict[str, dict[str, Terminal]],
    completed: str,
) -> str:
    generated = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")
    period = (
        days[0].isoformat()
        if len(days) == 1
        else f"{days[0].isoformat()} to {days[-1].isoformat()}"
    )
    parts = [
        f"# Trip consistency of {period}",
        "",
        (
            "This file checks whether the trips that the platform reports agree "
            "with the position records of the buses, trip by trip and vehicle by "
            f"vehicle. Generated on {generated}."
        ),
        "",
        "## Data",
        "",
        _data_table(days, trips, timelines, terminals),
        "",
        "## Trips by status",
        "",
        _status_table(trips, completed),
        "",
        "## Completeness of the trips",
        "",
        _completeness_table(trips, completed),
        "",
        "## Checks of each trip",
        "",
        _checks_table(checks, completed),
        "",
        "## Position records outside the trips",
        "",
        _outside_table(vehicles, checks, timelines),
        "",
        "## Timing and distance of the trips",
        "",
        (
            "A positive lag means that the vehicle left or arrived after the "
            "reported time."
        ),
        "",
        _spread_table(checks, completed),
        "",
        "## Longest movement outside the trips",
        "",
        _segments_table(vehicles),
        "",
        "## Method",
        "",
        _method_table(),
        "",
    ]
    return "\n".join(parts)


def _data_table(
    days: list[date],
    trips: list[Trip],
    timelines: dict[str, Timeline],
    terminals: dict[str, dict[str, Terminal]],
) -> str:
    rows = [
        ["Days", str(len(days))],
        ["Trips", str(len(trips))],
        ["Vehicles with trips", str(len({trip.device for trip in trips}))],
        ["Vehicles with position records", str(len(timelines))],
        [
            "Position records",
            str(sum(len(timeline.records) for timeline in timelines.values())),
        ],
        [
            "Routes with both terminals",
            str(
                sum(
                    len(sides) == _TERMINALS_PER_ROUTE
                    for sides in terminals.values()
                )
            ),
        ],
    ]
    return table(["Measure", "Value"], rows)


def _status_table(trips: list[Trip], completed: str) -> str:
    rows: list[list[str]] = []

    for status in sorted({trip.status for trip in trips}):
        own = [trip for trip in trips if trip.status == status]
        durations = [minutes(trip.end - trip.start) for trip in own]
        rows.append(
            [
                _status_label(status, completed),
                str(len(own)),
                str(len({trip.device for trip in own})),
                str(len({trip.route for trip in own})),
                f"{statistics.median(durations):.0f}",
                str(sum(trip.end - trip.start > _LONG_TRIP for trip in own)),
            ]
        )

    headers = ["Status", "Trips", "Vehicles", "Routes", "Median minutes", "Over 4 h"]
    return table(headers, rows)


def _completeness_table(trips: list[Trip], completed: str) -> str:
    by_vehicle_day: dict[tuple[str, date], list[Trip]] = defaultdict(list)

    for trip in trips:
        by_vehicle_day[(trip.device, trip.start.date())].append(trip)

    same_side = 0
    filled = 0
    overlaps = 0

    for own in by_vehicle_day.values():
        own.sort(key=lambda candidate: candidate.start)
        done = [trip for trip in own if trip.status == completed]
        overlaps += sum(second.start < first.end for first, second in pairwise(own))

        for first, second in pairwise(done):
            if first.route != second.route or first.side != second.side:
                continue

            same_side += 1
            filled += any(
                trip.status != completed and first.start < trip.start < second.start
                for trip in own
            )

    multi_route = sum(
        len({trip.route for trip in own}) > 1 for own in by_vehicle_day.values()
    )
    rows = [
        ["Vehicle days with trips", str(len(by_vehicle_day))],
        ["Vehicle days with trips on more than one route", str(multi_route)],
        ["Consecutive completed trips from the same side", str(same_side)],
        ["Of them, with a trip of another status between", str(filled)],
        ["Trips that overlap the next trip of their vehicle", str(overlaps)],
    ]
    return table(["Measure", "Value"], rows)


def _checks_table(checks: list[TripCheck], completed: str) -> str:
    """Count the trips that fail each check, per status.

    The records check counts every trip. The other checks count only the trips
    whose vehicle has records between their start and end, since a trip
    without records fails them all.
    """
    statuses = sorted({check.trip.status for check in checks})
    groups = [
        [check for check in checks if check.trip.status == status]
        for status in statuses
    ]
    rows: list[list[str]] = []

    for name in CHECKS:
        cells = [name, _CHECK_TEXTS[name]]

        for own in groups:
            counted = (
                own if name == "records" else [item for item in own if item.records]
            )
            failing = sum(name in check.failed for check in counted)
            cells.append(_share_of(failing, len(counted)))

        rows.append(cells)

    rows.append(
        [
            "none",
            "Trips that pass every check",
            *(
                _share_of(sum(not item.failed for item in own), len(own))
                for own in groups
            ),
        ]
    )
    headers = ["Failed check", "Definition"]
    headers.extend(
        f"Trips, status {_status_label(status, completed)}" for status in statuses
    )
    return table(headers, rows)


def _outside_table(
    vehicles: list[VehicleDay],
    checks: list[TripCheck],
    timelines: dict[str, Timeline],
) -> str:
    records = sum(vehicle.records for vehicle in vehicles)
    outside = sum(vehicle.records - vehicle.inside for vehicle in vehicles)
    moving = sum(vehicle.moving_outside for vehicle in vehicles)
    other_only = sum(vehicle.inside_other_only for vehicle in vehicles)
    segments = [segment for vehicle in vehicles for segment in vehicle.segments]
    moving_without_trips = sum(
        not vehicle.trips and vehicle.moving_outside > 0 for vehicle in vehicles
    )
    rows = [
        ["Vehicle days with position records", str(len(vehicles))],
        ["Of them, moving and without any trip", str(moving_without_trips)],
        ["Position records", str(records)],
        ["Records outside every trip", _share(outside, records)],
        ["Moving records outside every trip", _share(moving, records)],
        ["Records inside trips of other statuses only", _share(other_only, records)],
        [
            "Km outside every trip",
            f"{sum(vehicle.km_outside for vehicle in vehicles):.1f}",
        ],
        [
            "Runs of movement far from the terminals outside every trip",
            str(len(segments)),
        ],
        ["Km of those runs", f"{sum(segment.km for segment in segments):.1f}"],
        [
            "Trips whose vehicle has no position records",
            str(sum(check.trip.device not in timelines for check in checks)),
        ],
    ]
    return table(["Measure", "Value"], rows)


def _spread_table(checks: list[TripCheck], completed: str) -> str:
    rows: list[list[str]] = []

    for status in sorted({check.trip.status for check in checks}):
        own = [check for check in checks if check.trip.status == status]
        label = _status_label(status, completed)
        departures = [
            check.departure_lag for check in own if check.departure_lag is not None
        ]
        arrivals = [
            check.arrival_lag for check in own if check.arrival_lag is not None
        ]
        ratios = [
            _PERCENT * check.gps_km / check.trip.km
            for check in own
            if check.trip.km and check.records
        ]
        rows.append([f"Departure lag (min), {label}", *_spread(departures)])
        rows.append([f"Arrival lag (min), {label}", *_spread(arrivals)])
        rows.append(
            [
                f"Longest gap (min), {label}",
                *_spread([check.max_gap_minutes for check in own]),
            ]
        )
        rows.append([f"GPS km against reported km (%), {label}", *_spread(ratios)])

    headers = ["Measure", "Trips", "P10", "Median", "P90", "Minimum", "Maximum"]
    return table(headers, rows)


def _segments_table(vehicles: list[VehicleDay]) -> str:
    segments = sorted(
        (segment for vehicle in vehicles for segment in vehicle.segments),
        key=lambda segment: segment.km,
        reverse=True,
    )[:_LISTED_SEGMENTS]
    rows = [
        [
            segment.device,
            segment.start.strftime(_TIME_FORMAT),
            segment.end.strftime(_TIME_FORMAT),
            f"{segment.km:.1f}",
            f"{segment.farthest_metres:.0f}",
        ]
        for segment in segments
    ]
    headers = ["Device", "Start", "End", "Km", "Farthest from a terminal (m)"]
    return table(headers, rows)


def _method_table() -> str:
    rows = [
        ["Moving record", f"Speed of {MOVING_KMH:.0f} km/h or more"],
        [
            "Inside a terminal",
            f"Within the terminal radius, and at least {MIN_TERMINAL_METRES:.0f} m",
        ],
        [
            "Departure",
            (
                "Last record inside the origin terminal before the vehicle leaves "
                f"it, searched {minutes(SEARCH):.0f} min around the reported start"
            ),
        ],
        [
            "Arrival",
            (
                "First record inside the destination terminal, searched "
                f"{minutes(SEARCH):.0f} min around the reported end"
            ),
        ],
        [
            "Inside a trip",
            "From the reported start to the reported end, both included",
        ],
        [
            "Run of movement far from the terminals",
            (
                "Consecutive records outside every trip, with no gap over "
                f"{minutes(SEGMENT_BREAK):.0f} min, covering "
                f"{MIN_SEGMENT_KM:.0f} km or more and reaching "
                f"{FAR_METRES:.0f} m or more from every terminal"
            ),
        ],
    ]
    return table(["Term", "Definition"], rows)


def _write_csv(path: Path, checks: list[TripCheck]) -> None:
    headers = [
        "day",
        "route",
        "status",
        "device",
        "side",
        "start",
        "end",
        "reported_km",
        "records",
        "longest_gap_min",
        "departure_lag_min",
        "arrival_lag_min",
        "gps_km",
        "route_share",
        "failed_checks",
    ]

    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(headers)

        for check in sorted(
            checks, key=lambda item: (item.trip.device, item.trip.start)
        ):
            trip = check.trip
            writer.writerow(
                [
                    trip.start.date().isoformat(),
                    trip.route,
                    trip.status,
                    trip.device,
                    trip.side,
                    trip.start.strftime(_TIME_FORMAT),
                    trip.end.strftime(_TIME_FORMAT),
                    _optional(trip.km, 3),
                    check.records,
                    f"{check.max_gap_minutes:.1f}",
                    _optional(check.departure_lag, 1),
                    _optional(check.arrival_lag, 1),
                    f"{check.gps_km:.3f}",
                    _optional(check.route_share, 2),
                    " ".join(check.failed),
                ]
            )


def _status_label(status: str, completed: str) -> str:
    return f"{status} (completed)" if status == completed else status


def _spread(values: list[float]) -> list[str]:
    if not values:
        return ["0", "", "", "", "", ""]

    ordered = sorted(values)
    last = len(ordered) - 1
    return [
        str(len(ordered)),
        _decimal(ordered[round(0.1 * last)]),
        _decimal(statistics.median(ordered)),
        _decimal(ordered[round(0.9 * last)]),
        _decimal(ordered[0]),
        _decimal(ordered[-1]),
    ]


def _optional(value: float | None, digits: int) -> str:
    return "" if value is None else f"{value:.{digits}f}"


def _decimal(value: float) -> str:
    return f"{round(value, 1) + 0.0:.1f}"


def _share_of(part: int, whole: int) -> str:
    if not whole:
        return "0 of 0"

    return f"{part} of {whole} ({_PERCENT * part / whole:.1f}%)"


def _share(part: int, whole: int) -> str:
    if not whole:
        return "0"

    return f"{part} ({_PERCENT * part / whole:.1f}%)"


if __name__ == "__main__":
    main()
