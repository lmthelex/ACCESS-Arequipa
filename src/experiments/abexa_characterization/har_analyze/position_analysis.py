"""Extraction, comparison and timing of the position records of the sources."""

from __future__ import annotations

import bisect
import statistics
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import combinations, pairwise

from abexa_characterization.common.json_access import Scalar
from abexa_characterization.common.source_grouping import DataSource, Record
from abexa_characterization.har_analyze.field_profiling import FieldProfile
from abexa_characterization.har_analyze.name_words import words_of
from abexa_characterization.har_analyze.timestamp_parsing import (
    TimestampFormat,
    nominal_seconds,
    parse_timestamp,
)

_LATITUDE_WORDS = frozenset({"lat", "latitud", "latitude"})
_LONGITUDE_WORDS = frozenset({"lon", "lng", "long", "longitud", "longitude"})
_SECONDARY_WORDS = frozenset(
    {"anterior", "previo", "previous", "interseccion", "intersection"}
)
_VEHICLE_WORDS = (
    "unidad",
    "placa",
    "padron",
    "imei",
    "dispositivo",
    "vehiculo",
    "vehicle",
    "device",
    "plate",
    "bus",
    "movil",
)
_VEHICLE_EXCLUDED_WORDS = frozenset(
    {"velocidad", "speed", "conductor", "driver", "telefono", "estado", "tipo"}
)
_IDENTIFIER_WORDS = frozenset({"id", "cod", "codigo", "code"})
_POSITION_TIME_WORDS = (
    "paso",
    "gps",
    "posicion",
    "position",
    "registro",
    "timestamp",
    "stamp",
    "hora",
    "fecha",
    "time",
)
_OTHER_TIME_WORDS = frozenset(
    {
        "asigna",
        "sesion",
        "salida",
        "programada",
        "actualizacion",
        "inicio",
        "cierre",
        "disconnect",
        "datero",
        "creacion",
        "edicion",
        "modificacion",
        "anulacion",
        "vencimiento",
    }
)
_EQUAL_DEGREES = 1e-5
_CLOSE_DEGREES = 2e-3
_NEAR_SECONDS = 300
_COVERAGE = 0.8
_AGREEMENT = 0.95
_VEHICLE_OVERLAP = 0.3
_MAX_OFFSET_HOURS = 14
_SECONDS_PER_HOUR = 3600
_HALF_HOUR = 1800
_MAX_INFERRED_DELTA = 14.5 * _SECONDS_PER_HOUR
_GAP_FACTOR = 3
_LOW_PERCENTILE = 0.1
_HIGH_PERCENTILE = 0.9
_MAX_LATITUDE = 90
_MAX_LONGITUDE = 180
_MIN_VEHICLE_VALUES = 2


@dataclass(frozen=True)
class PositionPoint:
    """A position record, with its time and the values of its vehicle fields."""

    seconds: float
    latitude: float
    longitude: float
    captured: float
    vehicles: dict[str, str]


@dataclass(frozen=True)
class PositionSeries:
    """The position records of one group of records of a data source."""

    label: str
    latitude_field: str
    longitude_field: str
    time_field: str
    vehicle_field: str
    timestamp_format: TimestampFormat
    points: tuple[PositionPoint, ...]


@dataclass(frozen=True)
class SeriesComparison:
    """How the position records of two series relate to each other."""

    first: str
    second: str
    vehicle_fields: str
    offset_hours: int
    matched: int
    coverage: float
    equal_share: float
    relation: str


@dataclass(frozen=True)
class SeriesTiming:
    """The intervals between consecutive position records of each vehicle."""

    label: str
    vehicle_field: str
    vehicles: int
    records: int
    intervals: int
    median: float | None
    low: float | None
    high: float | None
    minimum: float | None
    maximum: float | None
    gaps: int
    timestamp_format: str
    offset: str


@dataclass(frozen=True)
class _Match:
    offset_hours: int
    pairs: tuple[tuple[PositionPoint, PositionPoint], ...]


def extract_series(
    source_id: str, source: DataSource, profiles: list[FieldProfile]
) -> list[PositionSeries]:
    """Find the groups of a source whose records hold positions with a time."""
    series: list[PositionSeries] = []

    for group, records in source.groups.items():
        group_profiles = {
            profile.key: profile for profile in profiles if profile.group == group
        }
        coordinates = _coordinate_fields(list(group_profiles))
        time_profile = _time_field(group_profiles)

        if coordinates is None or time_profile is None:
            continue

        timestamp_format = time_profile.timestamp_format

        if timestamp_format is None:
            continue

        vehicle_fields = _vehicle_fields(group_profiles)
        points = _points(
            records, coordinates, time_profile.key, timestamp_format, vehicle_fields
        )

        if points:
            series.append(
                PositionSeries(
                    label=f"{source_id} {group or '(root)'}",
                    latitude_field=coordinates[0],
                    longitude_field=coordinates[1],
                    time_field=time_profile.key,
                    vehicle_field=vehicle_fields[0] if vehicle_fields else "",
                    timestamp_format=timestamp_format,
                    points=points,
                )
            )

    return series


def compare_series(series: list[PositionSeries]) -> list[SeriesComparison]:
    """Compare the position records of every pair of series."""
    return [_compare(first, second) for first, second in combinations(series, 2)]


def measure_timing(series: PositionSeries) -> SeriesTiming:
    """Measure the intervals between consecutive records of each vehicle."""
    by_vehicle: dict[str, set[float]] = {}

    for point in series.points:
        vehicle = point.vehicles.get(series.vehicle_field, "")
        by_vehicle.setdefault(vehicle, set()).add(point.seconds)

    intervals = sorted(
        later - earlier
        for seconds in by_vehicle.values()
        for earlier, later in pairwise(sorted(seconds))
    )
    median = statistics.median(intervals) if intervals else None
    gaps = (
        sum(1 for interval in intervals if interval > _GAP_FACTOR * median)
        if median
        else 0
    )
    return SeriesTiming(
        label=series.label,
        vehicle_field=series.vehicle_field or "none, all records together",
        vehicles=len(by_vehicle),
        records=len(series.points),
        intervals=len(intervals),
        median=median,
        low=_percentile(intervals, _LOW_PERCENTILE),
        high=_percentile(intervals, _HIGH_PERCENTILE),
        minimum=intervals[0] if intervals else None,
        maximum=intervals[-1] if intervals else None,
        gaps=gaps,
        timestamp_format=series.timestamp_format.label,
        offset=_offset_label(series),
    )


def _coordinate_fields(keys: list[str]) -> tuple[str, str] | None:
    latitudes = sorted(
        (key for key in keys if words_of(key) & _LATITUDE_WORDS),
        key=_coordinate_rank,
    )

    for latitude in latitudes:
        rest = words_of(latitude) - _LATITUDE_WORDS

        for longitude in keys:
            longitude_words = words_of(longitude)

            if longitude_words & _LONGITUDE_WORDS and (
                longitude_words - _LONGITUDE_WORDS == rest
            ):
                return latitude, longitude

    return None


def _coordinate_rank(key: str) -> tuple[bool, int]:
    return bool(words_of(key) & _SECONDARY_WORDS), len(key)


def _time_field(profiles: dict[str, FieldProfile]) -> FieldProfile | None:
    candidates = [
        profile
        for profile in profiles.values()
        if profile.timestamp_format is not None
        and profile.timestamp_format.has_date
        and profile.timestamp_format.has_time
        and not words_of(profile.key) & _OTHER_TIME_WORDS
    ]
    return min(candidates, key=_time_rank) if candidates else None


def _time_rank(profile: FieldProfile) -> tuple[int, float]:
    words = words_of(profile.key)
    ranks = [
        index for index, word in enumerate(_POSITION_TIME_WORDS) if word in words
    ]
    return min(ranks, default=len(_POSITION_TIME_WORDS)), profile.empty_share


def _vehicle_fields(profiles: dict[str, FieldProfile]) -> list[str]:
    ranked: list[tuple[int, int, int, str]] = []

    for key, profile in profiles.items():
        words = words_of(key)
        matching = [
            index for index, word in enumerate(_VEHICLE_WORDS) if word in words
        ]

        if not matching or words & _VEHICLE_EXCLUDED_WORDS:
            continue

        if set(profile.types) <= {"float", "bool"}:
            continue

        is_constant = 1 if len(profile.distinct_texts) < _MIN_VEHICLE_VALUES else 0
        is_identifier = 0 if words & _IDENTIFIER_WORDS else 1
        ranked.append((is_constant, is_identifier, min(matching), key))

    return [ranked_field[3] for ranked_field in sorted(ranked)]


def _points(
    records: list[Record],
    coordinates: tuple[str, str],
    time_field: str,
    timestamp_format: TimestampFormat,
    vehicle_fields: list[str],
) -> tuple[PositionPoint, ...]:
    points: list[PositionPoint] = []

    for record in records:
        latitude = _number(record.values.get(coordinates[0]))
        longitude = _number(record.values.get(coordinates[1]))
        moment = parse_timestamp(record.values.get(time_field), timestamp_format)

        if latitude is None or longitude is None or moment is None:
            continue

        if not _is_position(latitude, longitude):
            continue

        vehicles = {
            field: _vehicle_text(record.values.get(field))
            for field in vehicle_fields
        }
        points.append(
            PositionPoint(
                seconds=nominal_seconds(moment),
                latitude=latitude,
                longitude=longitude,
                captured=record.captured.timestamp(),
                vehicles={field: text for field, text in vehicles.items() if text},
            )
        )

    return tuple(points)


def _number(value: Scalar) -> float | None:
    if value is None or isinstance(value, bool):
        return None

    if isinstance(value, int | float):
        return float(value)

    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


def _is_position(latitude: float, longitude: float) -> bool:
    in_range = abs(latitude) <= _MAX_LATITUDE and abs(longitude) <= _MAX_LONGITUDE
    return in_range and not (latitude == 0 and longitude == 0)


def _vehicle_text(value: Scalar) -> str:
    if value is None or isinstance(value, bool):
        return ""

    text = str(value).strip().upper()
    return text.lstrip("0") or text


def _compare(first: PositionSeries, second: PositionSeries) -> SeriesComparison:
    """Compare two series, also with the coordinates of the second swapped."""
    direct = _compare_oriented(first, second)
    swapped = _compare_oriented(first, _swapped(second))

    if _agreement(swapped) <= _agreement(direct):
        return direct

    return replace(
        swapped, relation=f"{swapped.relation}, latitude and longitude swapped"
    )


def _swapped(series: PositionSeries) -> PositionSeries:
    points = tuple(
        replace(point, latitude=point.longitude, longitude=point.latitude)
        for point in series.points
    )
    return replace(series, points=points)


def _agreement(comparison: SeriesComparison) -> tuple[bool, float, float]:
    return (
        comparison.relation != "independent",
        comparison.equal_share,
        comparison.coverage,
    )


def _compare_oriented(
    first: PositionSeries, second: PositionSeries
) -> SeriesComparison:
    first_field, second_field = _vehicle_pair(first, second)
    first_keys = _keyed_points(first.points, first_field)
    second_keys = _keyed_points(second.points, second_field)
    match = _best_match(first_keys, second_keys)
    matched = len(match.pairs)
    first_vehicles = {key[0] for key in first_keys}
    second_vehicles = {key[0] for key in second_keys}
    shared = first_vehicles & second_vehicles
    smaller = min(
        sum(1 for key in first_keys if key[0] in shared),
        sum(1 for key in second_keys if key[0] in shared),
    )
    coverage = matched / smaller if smaller else 0.0
    partial = shared not in (first_vehicles, second_vehicles)
    equal = sum(1 for pair in match.pairs if _distance(*pair) <= _EQUAL_DEGREES)
    close = sum(1 for pair in match.pairs if _distance(*pair) <= _CLOSE_DEGREES)
    vehicle_fields = (
        f"{first_field} = {second_field}" if first_field else "none, time only"
    )

    if coverage >= _COVERAGE:
        relation = _matched_relation(
            first, second, match.offset_hours, (equal, close, matched)
        )

        if partial and relation != "independent":
            relation = f"{relation}, for {len(shared)} shared vehicles"
    else:
        near = _near_share(first, second, first_field, second_field, match)
        relation = "derived" if near >= _COVERAGE else "independent"

    return SeriesComparison(
        first=first.label,
        second=second.label,
        vehicle_fields=vehicle_fields,
        offset_hours=match.offset_hours,
        matched=matched,
        coverage=coverage,
        equal_share=equal / matched if matched else 0.0,
        relation=relation,
    )


def _matched_relation(
    first: PositionSeries,
    second: PositionSeries,
    offset_hours: int,
    counts: tuple[int, int, int],
) -> str:
    equal, close, matched = counts
    first_count = len({point.seconds for point in first.points})
    second_count = len({point.seconds for point in second.points})

    if equal >= _AGREEMENT * matched and offset_hours == 0:
        if first_count == second_count == matched:
            return "identical"

        smaller, larger = (
            (first, second) if first_count <= second_count else (second, first)
        )
        return f"subset, {smaller.label} within {larger.label}"

    if close >= _AGREEMENT * matched:
        return "transformed"

    return "independent"


def _vehicle_pair(first: PositionSeries, second: PositionSeries) -> tuple[str, str]:
    best: tuple[float, str, str] = (0.0, "", "")
    first_fields = _field_values(first.points)
    second_fields = _field_values(second.points)

    for first_field, first_values in first_fields.items():
        for second_field, second_values in second_fields.items():
            smaller = min(len(first_values), len(second_values))
            overlap = len(first_values & second_values) / smaller if smaller else 0.0

            if overlap > best[0]:
                best = (overlap, first_field, second_field)

    if best[0] < _VEHICLE_OVERLAP:
        return "", ""

    return best[1], best[2]


def _field_values(points: Iterable[PositionPoint]) -> dict[str, set[str]]:
    values: dict[str, set[str]] = {}

    for point in points:
        for field, text in point.vehicles.items():
            values.setdefault(field, set()).add(text)

    return values


def _keyed_points(
    points: Iterable[PositionPoint], vehicle_field: str
) -> dict[tuple[str, int], PositionPoint]:
    keyed: dict[tuple[str, int], PositionPoint] = {}

    for point in points:
        key = (point.vehicles.get(vehicle_field, ""), round(point.seconds))
        keyed.setdefault(key, point)

    return keyed


def _best_match(
    first_keys: dict[tuple[str, int], PositionPoint],
    second_keys: dict[tuple[str, int], PositionPoint],
) -> _Match:
    best = _Match(0, ())

    for hours in sorted(range(-_MAX_OFFSET_HOURS, _MAX_OFFSET_HOURS + 1), key=abs):
        shift = hours * _SECONDS_PER_HOUR
        pairs = tuple(
            (point, second_keys[(vehicle, seconds + shift)])
            for (vehicle, seconds), point in first_keys.items()
            if (vehicle, seconds + shift) in second_keys
        )

        if len(pairs) > len(best.pairs):
            best = _Match(hours, pairs)

    return best


def _distance(first: PositionPoint, second: PositionPoint) -> float:
    return max(
        abs(first.latitude - second.latitude),
        abs(first.longitude - second.longitude),
    )


def _near_share(
    first: PositionSeries,
    second: PositionSeries,
    first_field: str,
    second_field: str,
    match: _Match,
) -> float:
    shift = match.offset_hours * _SECONDS_PER_HOUR

    if len(first.points) <= len(second.points):
        smaller, larger = first.points, second.points
        smaller_field, larger_field, smaller_shift = first_field, second_field, shift
    else:
        smaller, larger = second.points, first.points
        smaller_field, larger_field, smaller_shift = (
            second_field,
            first_field,
            -shift,
        )

    index = _time_index(larger, larger_field)

    if not smaller:
        return 0.0

    near = sum(
        1
        for point in smaller
        if _has_near_point(
            point,
            index.get(point.vehicles.get(smaller_field, ""), ([], [])),
            smaller_shift,
        )
    )
    return near / len(smaller)


def _time_index(
    points: Iterable[PositionPoint], vehicle_field: str
) -> dict[str, tuple[list[float], list[PositionPoint]]]:
    grouped: dict[str, list[PositionPoint]] = {}

    for point in points:
        grouped.setdefault(point.vehicles.get(vehicle_field, ""), []).append(point)

    index: dict[str, tuple[list[float], list[PositionPoint]]] = {}

    for vehicle, vehicle_points in grouped.items():
        ordered = sorted(vehicle_points, key=lambda point: point.seconds)
        index[vehicle] = ([point.seconds for point in ordered], ordered)

    return index


def _has_near_point(
    point: PositionPoint,
    candidates: tuple[list[float], list[PositionPoint]],
    shift: float,
) -> bool:
    times, ordered = candidates
    target = point.seconds + shift
    start = bisect.bisect_left(times, target - _NEAR_SECONDS)
    end = bisect.bisect_right(times, target + _NEAR_SECONDS)
    return any(
        _distance(point, candidate) <= _CLOSE_DEGREES
        for candidate in ordered[start:end]
    )


def _percentile(ordered: list[float], fraction: float) -> float | None:
    if not ordered:
        return None

    return ordered[min(len(ordered) - 1, int(fraction * len(ordered)))]


def _offset_label(series: PositionSeries) -> str:
    if series.timestamp_format.absolute:
        return "explicit in the values"

    latest_by_capture: dict[float, float] = {}

    for point in series.points:
        latest = latest_by_capture.get(point.captured, point.seconds)
        latest_by_capture[point.captured] = max(latest, point.seconds)

    newest_delta = max(
        latest - captured for captured, latest in latest_by_capture.items()
    )

    if abs(newest_delta) > _MAX_INFERRED_DELTA:
        return "not inferred, records far from the capture time"

    offset_seconds = round(newest_delta / _HALF_HOUR) * _HALF_HOUR
    latency = offset_seconds - newest_delta
    sign = "+" if offset_seconds >= 0 else "-"
    hours, remainder = divmod(abs(offset_seconds), _SECONDS_PER_HOUR)
    return (
        f"UTC{sign}{hours:02d}:{remainder // 60:02d} inferred, "
        f"newest record {latency:.0f} s before the capture"
    )
