"""Grouping of requests, WebSocket messages and exports into data sources."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from urllib.parse import parse_qsl, unquote_plus

from abexa_characterization.common.body_decoding import (
    RecordGroup,
    decode_body,
    expand_json_string,
)
from abexa_characterization.common.export_reading import ExportTable
from abexa_characterization.common.har_reading import (
    HarEntry,
    HarFile,
    NameValue,
    platform_site,
    site_of,
)
from abexa_characterization.common.json_access import Scalar, as_dict, as_list
from abexa_characterization.common.path_placeholders import normalize_path
from abexa_characterization.common.websocket_decoding import decode_connection

DISPATCH_NAMES = frozenset(
    {
        "indice",
        "procedimiento",
        "accion",
        "action",
        "op",
        "operacion",
        "opcion",
        "metodo",
        "method",
        "cmd",
        "comando",
        "__eventtarget",
    }
)
_MAX_DISPATCH_VALUE = 60
_FORM_MIME = "x-www-form-urlencoded"


@dataclass(frozen=True)
class Record:
    """A flat record of a data source, with the module and time of its capture."""

    values: dict[str, Scalar]
    module: str
    captured: datetime


@dataclass(frozen=True)
class ScriptText:
    """The text of a script or document that the platform serves."""

    name: str
    text: str


def _default_modules() -> set[str]:
    return set()


def _default_parameter_names() -> set[str]:
    return set()


def _default_formats() -> Counter[str]:
    return Counter()


def _default_groups() -> dict[str, list[Record]]:
    return {}


@dataclass
class DataSource:
    """A data source, built step by step from the calls that use it."""

    key: str
    kind: str
    method: str
    host: str
    path: str
    dispatch: str
    dispatch_parameters: tuple[NameValue, ...] = ()
    modules: set[str] = field(default_factory=_default_modules)
    parameter_names: set[str] = field(default_factory=_default_parameter_names)
    formats: Counter[str] = field(default_factory=_default_formats)
    groups: dict[str, list[Record]] = field(default_factory=_default_groups)
    calls: int = 0

    @property
    def record_count(self) -> int:
        """Return the number of records of all groups."""
        return sum(len(records) for records in self.groups.values())

    def add_call(
        self,
        module: str,
        body_format: str,
        groups: tuple[RecordGroup, ...],
        captured: datetime,
    ) -> None:
        """Count one call and keep the records it returned."""
        self.calls += 1
        self.modules.add(module)
        self.formats[body_format] += 1

        for group in groups:
            records = self.groups.setdefault(group.path, [])
            records.extend(
                Record(values, module, captured) for values in group.records
            )


def _default_sources() -> dict[str, DataSource]:
    return {}


def _default_scripts() -> list[ScriptText]:
    return []


def _default_discarded() -> Counter[str]:
    return Counter()


def _default_platform_sites() -> set[str]:
    return set()


@dataclass
class SourceCatalog:
    """The data sources of the inputs, the scripts and the discarded assets."""

    sources: dict[str, DataSource] = field(default_factory=_default_sources)
    scripts: list[ScriptText] = field(default_factory=_default_scripts)
    discarded: Counter[str] = field(default_factory=_default_discarded)
    platform_sites: set[str] = field(default_factory=_default_platform_sites)

    def source_for(self, template: DataSource) -> DataSource:
        """Return the stored source with the key of the template, or store it."""
        return self.sources.setdefault(template.key, template)


def build_catalog(
    har_files: list[HarFile], exports: list[ExportTable]
) -> SourceCatalog:
    """Group every request, message and export into data sources."""
    catalog = SourceCatalog()
    catalog.platform_sites.update(platform_site(har_file) for har_file in har_files)

    for har_file in har_files:
        for entry in har_file.entries:
            _add_entry(catalog, entry, har_file.module)

    for export in exports:
        _add_export(catalog, export)

    return catalog


def request_parameters(entry: HarEntry) -> list[NameValue]:
    """Return the query parameters and the body parameters of a request."""
    parameters = list(entry.query)

    if entry.post_params:
        parameters.extend(
            NameValue(unquote_plus(item.name), unquote_plus(item.value))
            for item in entry.post_params
        )
        return parameters

    if not entry.post_text:
        return parameters

    if _FORM_MIME in entry.post_mime:
        parameters.extend(
            NameValue(name, value)
            for name, value in parse_qsl(entry.post_text, keep_blank_values=True)
        )
        return parameters

    body = as_dict(expand_json_string(entry.post_text))

    if body is not None:
        parameters.extend(
            NameValue(key, "" if value is None else str(value))
            for key, value in body.items()
            if as_dict(value) is None and as_list(value) is None
        )

    return parameters


def _add_entry(catalog: SourceCatalog, entry: HarEntry, module: str) -> None:
    kind = entry.kind

    if kind == "static":
        catalog.discarded[entry.resource_type or entry.mime or "unknown"] += 1
        return

    first_party = site_of(entry.host) in catalog.platform_sites

    if kind == "script":
        if first_party and entry.body:
            catalog.scripts.append(ScriptText(_script_name(entry), entry.body))

        return

    if entry.frames or entry.resource_type == "websocket":
        _add_connection(catalog, entry, module)
        return

    if first_party and entry.resource_type == "document" and entry.body:
        catalog.scripts.append(ScriptText(_script_name(entry), entry.body))

    _add_request(catalog, entry, module)


def _add_request(catalog: SourceCatalog, entry: HarEntry, module: str) -> None:
    parameters = request_parameters(entry)
    dispatch_parameters = _dispatch_parameters(parameters)
    dispatch = ", ".join(f"{item.name}={item.value}" for item in dispatch_parameters)
    path = normalize_path(entry.path)
    source = catalog.source_for(
        DataSource(
            key=_source_key(entry.method, entry.host, path, dispatch),
            kind="http",
            method=entry.method,
            host=entry.host,
            path=path,
            dispatch=dispatch,
            dispatch_parameters=dispatch_parameters,
        )
    )
    source.parameter_names.update(item.name for item in parameters)

    if entry.body_is_binary or not entry.body:
        body_format = "binary" if entry.body_is_binary else "empty"
        source.add_call(module, body_format, (), entry.started)
        return

    decoded = decode_body(entry.body, entry.mime)
    source.add_call(module, decoded.body_format, decoded.groups, entry.started)


def _add_connection(catalog: SourceCatalog, entry: HarEntry, module: str) -> None:
    path = normalize_path(entry.path)
    parameter_names = {item.name for item in entry.query}

    for event in decode_connection(entry):
        method = "MQTT" if event.body_format == "mqtt" else "WS"
        dispatch = f"{event.direction} {event.channel}"
        source = catalog.source_for(
            DataSource(
                key=_source_key(method, entry.host, path, dispatch),
                kind="websocket",
                method=method,
                host=entry.host,
                path=path,
                dispatch=dispatch,
            )
        )
        source.parameter_names.update(parameter_names)
        source.add_call(module, event.body_format, event.groups, event.frame.time)


def _add_export(catalog: SourceCatalog, export: ExportTable) -> None:
    dispatch = export.sheet
    source = catalog.source_for(
        DataSource(
            key=_source_key("EXPORT", "", export.file_name, dispatch),
            kind="export",
            method="EXPORT",
            host="",
            path=export.file_name,
            dispatch=dispatch,
        )
    )
    source.add_call(
        export.module, export.body_format, export.groups, export.modified
    )


def _dispatch_parameters(parameters: list[NameValue]) -> tuple[NameValue, ...]:
    found: dict[str, NameValue] = {}

    for item in parameters:
        lowered = item.name.lower()

        if lowered in DISPATCH_NAMES and lowered not in found:
            found[lowered] = NameValue(item.name, item.value[:_MAX_DISPATCH_VALUE])

    return tuple(sorted(found.values(), key=lambda item: item.name.lower()))


def _source_key(method: str, host: str, path: str, dispatch: str) -> str:
    key = f"{method} {host}{path}"
    return f"{key} [{dispatch}]" if dispatch else key


def _script_name(entry: HarEntry) -> str:
    return f"{entry.host}{entry.path}"
