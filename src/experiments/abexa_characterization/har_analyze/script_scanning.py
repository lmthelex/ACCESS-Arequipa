"""Scan of the scripts of the platform for references to data sources."""

from __future__ import annotations

import re
from collections.abc import Iterator
from dataclasses import dataclass
from urllib.parse import urlsplit

from abexa_characterization.common.har_reading import site_of
from abexa_characterization.common.path_placeholders import normalize_path
from abexa_characterization.common.source_grouping import SourceCatalog

_HANDLER_REFERENCE = re.compile(
    r"""["'`]([^"'`\s<>()]{0,200}?\.(?:ashx|aspx|asmx|svc|php)"""
    r"""(?:[?#][^"'`\s<>]*)?)["'`]""",
    re.IGNORECASE,
)
_ADDRESS_REFERENCE = re.compile(
    r"""["'`]((?:https?:)?//[^"'`\s<>]+|/api/[^"'`\s<>]*)["'`]""", re.IGNORECASE
)
_STATIC_SUFFIXES = (
    ".js",
    ".css",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".ico",
    ".woff",
    ".woff2",
    ".ttf",
    ".map",
    ".htm",
    ".html",
)
_IGNORED_SEGMENTS = frozenset({"", ".", ".."})


@dataclass(frozen=True)
class ScriptReference:
    """A data source that the scripts reference and no HAR file records."""

    reference: str
    kind: str
    scripts: tuple[str, ...]


def scan_scripts(catalog: SourceCatalog) -> list[ScriptReference]:
    """List the references of the scripts to data sources that no call used."""
    recorded_paths = [
        _segments(source.path)
        for source in catalog.sources.values()
        if source.kind != "export"
    ]
    recorded_dispatch = _recorded_dispatch(catalog)
    found: dict[tuple[str, str], set[str]] = {}

    for script in catalog.scripts:
        for reference in _address_references(script.text, catalog.platform_sites):
            if not _is_recorded(reference, recorded_paths):
                key = ("address", "/".join(reference))
                found.setdefault(key, set()).add(script.name)

        for name, value in _dispatch_references(script.text, recorded_dispatch):
            found.setdefault(("dispatch", f"{name}={value}"), set()).add(script.name)

    return [
        ScriptReference(reference, kind, tuple(sorted(scripts)))
        for (kind, reference), scripts in sorted(found.items())
    ]


def _recorded_dispatch(catalog: SourceCatalog) -> dict[str, set[str]]:
    """Map every dispatch name to its recorded values, ignoring the case."""
    recorded: dict[str, set[str]] = {}
    spellings: dict[str, str] = {}

    for source in catalog.sources.values():
        for item in source.dispatch_parameters:
            name = spellings.setdefault(item.name.lower(), item.name)
            recorded.setdefault(name, set()).add(item.value.lower())

    return recorded


def _address_references(text: str, sites: set[str]) -> list[tuple[str, ...]]:
    references: list[tuple[str, ...]] = []

    for match in _HANDLER_REFERENCE.finditer(text):
        path = _path_of(match.group(1))

        if path is not None:
            references.append(_segments(path))

    for match in _ADDRESS_REFERENCE.finditer(text):
        address = match.group(1)
        host = _host_of(address)
        path = _path_of(address)

        if path is None or (host and site_of(host) not in sites):
            continue

        if path.lower().endswith(_STATIC_SUFFIXES) or not path.strip("/"):
            continue

        references.append(_segments(path))

    return [reference for reference in references if reference]


def _dispatch_references(
    text: str, recorded: dict[str, set[str]]
) -> Iterator[tuple[str, str]]:
    for name, values in recorded.items():
        pattern = re.compile(
            rf"""\b{re.escape(name)}\b["']?\s*[:=]\s*"""
            r"""(?:["']([\w.\-]+)["']|(\d+)\b)""",
            re.IGNORECASE,
        )

        for match in pattern.finditer(text):
            value = match.group(1) or match.group(2) or ""

            if value and value.lower() not in values:
                yield name, value


def _path_of(address: str) -> str | None:
    try:
        return urlsplit(address).path
    except ValueError:
        return None


def _host_of(address: str) -> str:
    try:
        return urlsplit(address).hostname or ""
    except ValueError:
        return ""


def _segments(path: str) -> tuple[str, ...]:
    return tuple(
        segment.lower()
        for segment in normalize_path(path).split("/")
        if segment not in _IGNORED_SEGMENTS
    )


def _is_recorded(
    reference: tuple[str, ...], recorded: list[tuple[str, ...]]
) -> bool:
    size = len(reference)
    return any(len(path) >= size and path[-size:] == reference for path in recorded)
