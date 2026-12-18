"""Rendering of the analysis report as Markdown."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime

from abexa_characterization.common.markdown_tables import code, table
from abexa_characterization.common.source_grouping import DataSource, SourceCatalog
from abexa_characterization.har_analyze.field_classes import CLASSES, FieldClass
from abexa_characterization.har_analyze.field_profiling import FieldProfile
from abexa_characterization.har_analyze.position_analysis import (
    SeriesComparison,
    SeriesTiming,
)
from abexa_characterization.har_analyze.script_scanning import ScriptReference

_WORD = re.compile(r"[^\W\d_]{2,}")
_HIDDEN = "hidden"
_MAX_SCRIPTS = 3
_MIN_SHARED_MODULES = 2


@dataclass(frozen=True)
class ReportContent:
    """Everything the analysis found, ready to render."""

    generated: datetime
    har_files: tuple[str, ...]
    export_files: tuple[str, ...]
    catalog: SourceCatalog
    source_ids: dict[str, str]
    profiles: dict[str, list[FieldProfile]]
    classes: dict[tuple[str, str], FieldClass]
    hidden: frozenset[tuple[str, str]]
    hidden_values: frozenset[str]
    series_count: int
    comparisons: tuple[SeriesComparison, ...]
    timings: tuple[SeriesTiming, ...]
    references: tuple[ScriptReference, ...]


def render_report(content: ReportContent) -> str:
    """Render the report of the analysis as a Markdown document."""
    sections = [
        _title(content),
        _summary(content),
        _sources(content),
        _fields(content),
        _comparison(content),
        _timing(content),
        _references(content),
        _discarded(content),
    ]
    return "\n\n".join(sections) + "\n"


def leaked_places(content: ReportContent) -> list[str]:
    """List the values of the report that hold a value of a hidden field."""
    places: list[str] = []

    for source_id, source in _ordered_sources(content):
        if _holds_hidden_value(source.key, content):
            places.append(f"{source_id} address or dispatch")

        for number, profile in enumerate(content.profiles.get(source.key, []), 1):
            if _holds_hidden_value(profile.name, content):
                places.append(f"{source_id} name of field {number}")

            if (source.key, profile.name) not in content.hidden and (
                _holds_hidden_value(_displayed_example(profile), content)
            ):
                places.append(f"{source_id} example of field {number}")

    places.extend(
        f"script reference {number}"
        for number, reference in enumerate(content.references, start=1)
        if _holds_hidden_value(reference.reference, content)
    )
    return places


def _title(content: ReportContent) -> str:
    generated = content.generated.strftime("%Y-%m-%d %H:%M UTC")
    return (
        "# Report of the Abexa characterization\n\n"
        f"Generated on {generated} from {len(content.har_files)} HAR files and "
        f"{len(content.export_files)} exports.\n\n"
        "In the patterns, `9` is a digit, `9{n}` is a run of n digits, `a` is a "
        "single letter and `A` is a word of two or more letters. The values of "
        "personal fields and secrets are hidden, and an example appears only when "
        "it holds no word."
    )


def _summary(content: ReportContent) -> str:
    sources = content.catalog.sources.values()
    modules = {module for source in sources for module in source.modules}
    field_count = sum(len(profiles) for profiles in content.profiles.values())
    rows = [
        ["Modules", str(len(modules))],
        ["HAR files", str(len(content.har_files))],
        ["Exports", str(len(content.export_files))],
        ["Data sources", str(len(content.source_ids))],
        ["Fields", str(field_count)],
        ["Hidden fields", str(len(content.hidden))],
        ["Position series", str(content.series_count)],
        ["Unrecorded script references", str(len(content.references))],
        ["Discarded static assets", str(sum(content.catalog.discarded.values()))],
    ]
    class_counts = Counter(
        field_class.field_class or "none"
        for field_class in _current_classes(content)
    )
    class_rows = [
        [name, str(class_counts.get(name, 0))] for name in (*CLASSES, "none")
    ]
    return (
        "## Summary\n\n"
        + table(["Item", "Count"], rows)
        + "\n\n"
        + table(["Class of field", "Fields"], class_rows)
    )


def _sources(content: ReportContent) -> str:
    rows = [
        [
            source_id,
            source.kind,
            source.method,
            code(_guard(f"{source.host}{source.path}", content)),
            code(_guard(source.dispatch, content)),
            ", ".join(sorted(source.modules)),
            str(source.calls),
            str(source.record_count),
            ", ".join(f"{name} {count}" for name, count in source.formats.items()),
            ", ".join(sorted(source.parameter_names)),
        ]
        for source_id, source in _ordered_sources(content)
    ]
    headers = [
        "ID",
        "Kind",
        "Method",
        "Address",
        "Dispatch",
        "Modules",
        "Calls",
        "Records",
        "Formats",
        "Parameters",
    ]
    return "## Data sources\n\n" + table(headers, rows)


def _fields(content: ReportContent) -> str:
    sections = ["## Fields"]
    headers = [
        "Field",
        "Class",
        "Status",
        "Type",
        "Empty",
        "Pattern",
        "Timestamp",
        "Example",
    ]

    for source_id, source in _ordered_sources(content):
        profiles = sorted(content.profiles.get(source.key, []), key=_profile_name)

        if not profiles:
            continue

        rows = [_field_row(content, source, profile) for profile in profiles]
        sections.append(
            f"### {source_id}\n\n{code(_guard(source.key, content))}\n\n"
            + table(headers, rows)
        )

    if len(sections) == 1:
        sections.append("No data source holds records.")

    return "\n\n".join(sections)


def _field_row(
    content: ReportContent, source: DataSource, profile: FieldProfile
) -> list[str]:
    key = (source.key, profile.name)
    field_class = content.classes.get(key)
    timestamp = profile.timestamp_format.label if profile.timestamp_format else ""
    return [
        code(_guard(profile.name, content)),
        field_class.field_class if field_class else "",
        field_class.status if field_class else "",
        ", ".join(profile.types),
        f"{profile.empty_share:.0%}",
        f"{code(profile.pattern)} {profile.pattern_share:.0%}"
        if profile.pattern
        else "",
        timestamp,
        _example(profile, key, content),
    ]


def _comparison(content: ReportContent) -> str:
    shared_rows = [
        [
            source_id,
            code(_guard(source.key, content)),
            ", ".join(sorted(source.modules)),
        ]
        for source_id, source in _ordered_sources(content)
        if len(source.modules) >= _MIN_SHARED_MODULES
    ]
    shared = (
        table(["ID", "Data source", "Modules"], shared_rows)
        if shared_rows
        else "No data source is shared by two modules."
    )
    comparison_rows = [
        [
            _guard(comparison.first, content),
            _guard(comparison.second, content),
            code(_guard(comparison.vehicle_fields, content)),
            f"{comparison.offset_hours:+d} h",
            str(comparison.matched),
            f"{comparison.coverage:.0%}",
            f"{comparison.equal_share:.0%}",
            comparison.relation,
        ]
        for comparison in content.comparisons
    ]
    headers = [
        "Series",
        "Compared with",
        "Vehicle fields",
        "Offset",
        "Matched",
        "Coverage",
        "Equal positions",
        "Relation",
    ]
    comparisons = (
        table(headers, comparison_rows)
        if comparison_rows
        else "Fewer than two position series exist, so no pair is compared."
    )
    return (
        "## Comparison between modules\n\n### Shared data sources\n\n"
        f"{shared}\n\n### Position records\n\n{comparisons}"
    )


def _timing(content: ReportContent) -> str:
    rows = [
        [
            _guard(timing.label, content),
            code(_guard(timing.vehicle_field, content)),
            str(timing.vehicles),
            str(timing.records),
            _seconds(timing.median),
            _seconds(timing.low),
            _seconds(timing.high),
            _seconds(timing.minimum),
            _seconds(timing.maximum),
            str(timing.gaps),
            timing.timestamp_format,
            timing.offset,
        ]
        for timing in content.timings
    ]
    headers = [
        "Series",
        "Vehicle field",
        "Vehicles",
        "Records",
        "Median interval",
        "P10",
        "P90",
        "Minimum",
        "Maximum",
        "Gaps",
        "Timestamp format",
        "Offset",
    ]
    body = table(headers, rows) if rows else "No group of records holds positions."
    return f"## Timing of position records\n\n{body}"


def _references(content: ReportContent) -> str:
    rows = [
        [
            code(_guard(reference.reference, content)),
            reference.kind,
            ", ".join(code(name) for name in reference.scripts[:_MAX_SCRIPTS]),
        ]
        for reference in content.references
    ]
    body = (
        table(["Reference", "Kind", "Scripts"], rows)
        if rows
        else "The scripts reference no data source beyond those recorded."
    )
    return f"## Script references\n\n{body}"


def _discarded(content: ReportContent) -> str:
    rows = [
        [kind, str(count)] for kind, count in content.catalog.discarded.most_common()
    ]
    body = table(["Kind", "Count"], rows) if rows else "No static asset."
    return f"## Discarded static assets\n\n{body}"


def _ordered_sources(content: ReportContent) -> list[tuple[str, DataSource]]:
    return sorted(
        (
            (source_id, content.catalog.sources[key])
            for key, source_id in content.source_ids.items()
        ),
        key=lambda pair: pair[0],
    )


def _current_classes(content: ReportContent) -> list[FieldClass]:
    return [
        field_class
        for source_key, profiles in content.profiles.items()
        for profile in profiles
        if (field_class := content.classes.get((source_key, profile.name)))
    ]


def _profile_name(profile: FieldProfile) -> str:
    return profile.name


def _example(
    profile: FieldProfile, key: tuple[str, str], content: ReportContent
) -> str:
    displayed = _displayed_example(profile)

    if key in content.hidden or _holds_hidden_value(displayed, content):
        return _HIDDEN

    return code(displayed)


def _displayed_example(profile: FieldProfile) -> str:
    if _WORD.search(profile.example) and profile.types != ("bool",):
        return ""

    return profile.example


def _holds_hidden_value(text: str, content: ReportContent) -> bool:
    return any(
        _token_pattern(value).search(text)
        for value in content.hidden_values
        if value in text
    )


def _guard(text: str, content: ReportContent) -> str:
    for value in sorted(content.hidden_values, key=len, reverse=True):
        if value in text:
            text = _token_pattern(value).sub(_HIDDEN, text)

    return text


def _token_pattern(value: str) -> re.Pattern[str]:
    """Match a value that is not part of a longer word or number."""
    return re.compile(rf"(?<![^\W_]){re.escape(value)}(?![^\W_])")


def _seconds(value: float | None) -> str:
    return "" if value is None else f"{value:.1f} s"
