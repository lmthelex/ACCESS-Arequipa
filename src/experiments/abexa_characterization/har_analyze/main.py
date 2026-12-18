"""Analyze the HAR files and exports of the Abexa characterization.

The task groups the calls of the modules into data sources, profiles their
fields, appends new fields to field_classes.toml, compares the position
records, scans the scripts, and writes report.md in the outputs. Fields that share
an identifying value with a hidden field are hidden too. It exits with an error
when a value of the report holds a value of a hidden field, and hides that value.
"""

from __future__ import annotations

import argparse
import logging
import re
from datetime import UTC, datetime
from pathlib import Path

from abexa_characterization.common.export_reading import (
    ExportTable,
    list_export_files,
    read_export,
)
from abexa_characterization.common.har_reading import (
    HarError,
    HarFile,
    list_har_files,
    read_har,
)
from abexa_characterization.common.settings import (
    LOGGER_NAME,
    OUTPUTS_FOLDER,
    add_folder_arguments,
    configure_logging,
)
from abexa_characterization.common.source_grouping import (
    SourceCatalog,
    build_catalog,
)
from abexa_characterization.har_analyze.field_classes import (
    FieldClass,
    FieldClassError,
    append_field_classes,
    is_hidden,
    is_secret,
    propose_class,
    read_field_classes,
)
from abexa_characterization.har_analyze.field_profiling import (
    FieldProfile,
    profile_source,
)
from abexa_characterization.har_analyze.position_analysis import (
    compare_series,
    extract_series,
    measure_timing,
)
from abexa_characterization.har_analyze.report_writing import (
    ReportContent,
    leaked_places,
    render_report,
)
from abexa_characterization.har_analyze.script_scanning import scan_scripts

_LOGGER = logging.getLogger(LOGGER_NAME)
_CLASSES_NAME = "field_classes.toml"
_REPORT_NAME = "report.md"
_MIN_DIGITS = 6
_MIN_WORDS = 2
_WORD = re.compile(r"[^\W\d_]{2,}")
_DECIMAL = re.compile(r"^-?\d+[.,]\d+$")
_DATE_OR_TIME = re.compile(
    r"^(?:\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d{1,2}:\d{2}|/Date\()"
)
_KIND_ORDER = {"http": 0, "websocket": 1, "export": 2}


def main() -> None:
    """Analyze the inputs and write the field classes and the report."""
    configure_logging()
    parser = argparse.ArgumentParser(description=__doc__)
    add_folder_arguments(parser, OUTPUTS_FOLDER / "har_analyze")
    parser.add_argument(
        "--module",
        default=None,
        help="Module name whose HAR file and exports to analyze",
    )
    arguments = parser.parse_args()
    inputs: Path = arguments.inputs
    outputs: Path = arguments.outputs
    module: str | None = arguments.module
    har_paths = list_har_files(inputs / "har", module)

    if not har_paths:
        _LOGGER.error(
            "No HAR file in %s for module %s", inputs / "har", module or "any"
        )
        raise SystemExit(1)

    _LOGGER.info("Analysis of %d HAR files", len(har_paths))
    har_files = _read_har_files(har_paths)
    modules = [path.stem for path in list_har_files(inputs / "har", None)]
    exports = _read_exports(inputs / "exports", modules, module)
    catalog = build_catalog(har_files, exports)
    source_ids = _source_ids(catalog)
    _LOGGER.info("%d data sources found", len(source_ids))
    profiles = {
        key: profile_source(source) for key, source in catalog.sources.items()
    }
    outputs.mkdir(parents=True, exist_ok=True)
    classes_path = outputs / _CLASSES_NAME
    classes = _read_classes(classes_path)
    hidden = _hidden_fields(profiles, classes)
    classes = _append_new_fields(classes_path, profiles, classes, hidden)
    series = [
        one_series
        for key, source_id in sorted(source_ids.items(), key=lambda pair: pair[1])
        for one_series in extract_series(
            source_id, catalog.sources[key], profiles[key]
        )
    ]
    _LOGGER.info("%d position series found", len(series))
    content = ReportContent(
        generated=datetime.now(UTC),
        har_files=tuple(path.name for path in har_paths),
        export_files=tuple(sorted({export.file_name for export in exports})),
        catalog=catalog,
        source_ids=source_ids,
        profiles=profiles,
        classes=classes,
        hidden=hidden,
        hidden_values=_hidden_values(profiles, hidden),
        series_count=len(series),
        comparisons=tuple(compare_series(series)),
        timings=tuple(measure_timing(one_series) for one_series in series),
        references=tuple(scan_scripts(catalog)),
    )
    leaks = leaked_places(content)
    report_path = outputs / _REPORT_NAME
    report_path.write_text(render_report(content), encoding="utf-8")
    _LOGGER.info("%d hidden fields, report written to %s", len(hidden), report_path)

    if leaks:
        _LOGGER.error(
            "These values held a value of a hidden field, now hidden: %s",
            "; ".join(leaks),
        )
        raise SystemExit(1)


def _read_har_files(paths: list[Path]) -> list[HarFile]:
    har_files: list[HarFile] = []

    for path in paths:
        try:
            har_files.append(read_har(path))
        except HarError as error:
            _LOGGER.error("%s is skipped: %s", path.name, error)

    return har_files


def _read_exports(
    folder: Path, modules: list[str], module: str | None
) -> list[ExportTable]:
    exports = [
        table
        for export_file in list_export_files(folder, modules, module)
        for table in read_export(export_file)
    ]
    _LOGGER.info("%d export tables read", len(exports))
    return exports


def _source_ids(catalog: SourceCatalog) -> dict[str, str]:
    ordered = sorted(
        catalog.sources.values(),
        key=lambda source: (
            _KIND_ORDER.get(source.kind, len(_KIND_ORDER)),
            source.key,
        ),
    )
    return {source.key: f"S{number:02d}" for number, source in enumerate(ordered, 1)}


def _read_classes(path: Path) -> dict[tuple[str, str], FieldClass]:
    try:
        return read_field_classes(path)
    except FieldClassError as error:
        _LOGGER.error("%s", error)
        raise SystemExit(1) from error


def _hidden_fields(
    profiles: dict[str, list[FieldProfile]],
    classes: dict[tuple[str, str], FieldClass],
) -> frozenset[tuple[str, str]]:
    hidden = {
        (source_key, profile.name)
        for source_key, source_profiles in profiles.items()
        for profile in source_profiles
        if is_hidden(profile, classes.get((source_key, profile.name)))
    }
    previous_size = -1

    while len(hidden) != previous_size:
        previous_size = len(hidden)
        hidden_values = _hidden_values(profiles, frozenset(hidden))
        hidden.update(
            (source_key, profile.name)
            for source_key, source_profiles in profiles.items()
            for profile in source_profiles
            if not hidden_values.isdisjoint(_distinctive_texts(profile))
        )

    return frozenset(hidden)


def _hidden_values(
    profiles: dict[str, list[FieldProfile]], hidden: frozenset[tuple[str, str]]
) -> frozenset[str]:
    return frozenset(
        text
        for source_key, source_profiles in profiles.items()
        for profile in source_profiles
        if (source_key, profile.name) in hidden
        for text in _distinctive_texts(profile)
    )


def _append_new_fields(
    path: Path,
    profiles: dict[str, list[FieldProfile]],
    classes: dict[tuple[str, str], FieldClass],
    hidden: frozenset[tuple[str, str]],
) -> dict[tuple[str, str], FieldClass]:
    new_classes: list[FieldClass] = []

    for source_key, source_profiles in sorted(profiles.items()):
        for profile in sorted(source_profiles, key=lambda one: one.name):
            key = (source_key, profile.name)

            if key in classes:
                continue

            shares_values = key in hidden and not is_secret(profile)
            proposed = "personal" if shares_values else propose_class(profile)
            new_classes.append(
                FieldClass(source_key, profile.name, proposed, "proposed")
            )

    append_field_classes(path, new_classes)
    _LOGGER.info("%d new fields appended to %s", len(new_classes), path)
    updated = dict(classes)
    updated.update(
        ((field_class.source, field_class.field), field_class)
        for field_class in new_classes
    )
    return updated


def _distinctive_texts(profile: FieldProfile) -> list[str]:
    return [text for text in profile.distinct_texts if _is_identifying(text)]


def _is_identifying(text: str) -> bool:
    """Tell whether a value can identify a person, such as a name or a number."""
    stripped = text.strip()

    if _DECIMAL.match(stripped) or _DATE_OR_TIME.match(stripped):
        return False

    digits = sum(1 for character in stripped if character.isdigit())
    words = _WORD.findall(stripped)
    is_email = "@" in stripped and bool(words)
    return digits >= _MIN_DIGITS or len(words) >= _MIN_WORDS or is_email


if __name__ == "__main__":
    main()
