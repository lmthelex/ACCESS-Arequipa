"""Reading of HAR files into typed entries."""

from __future__ import annotations

import base64
import binascii
import json
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from abexa_characterization.common.json_access import (
    as_dict,
    as_list,
    get_dict,
    get_list,
    get_number,
    get_str,
)

_STATIC_RESOURCE_TYPES = frozenset(
    {"image", "stylesheet", "font", "media", "manifest", "texttrack"}
)
_STATIC_MIME_PREFIXES = ("image/", "font/", "audio/", "video/", "text/css")
_STATIC_MIME_PARTS = ("protobuf", "vnd.mapbox", "woff", "opentype", "truetype")
_SCRIPT_MIME_PARTS = ("javascript", "ecmascript")
_SECOND_LEVEL_LABELS = frozenset(
    {"com", "net", "org", "gob", "edu", "co", "ac", "gov", "mil"}
)
_COUNTRY_CODE_LENGTH = 2


class HarError(ValueError):
    """Raised when a file is not a valid HAR file."""


@dataclass(frozen=True)
class NameValue:
    """A header, query parameter or form parameter."""

    name: str
    value: str


@dataclass(frozen=True)
class WebSocketFrame:
    """A message that a WebSocket connection sends or receives."""

    direction: str
    opcode: int
    data: str
    time: datetime


@dataclass(frozen=True)
class HarEntry:
    """A request with its response, as the browser recorded them."""

    method: str
    url: str
    host: str
    path: str
    query: tuple[NameValue, ...]
    request_headers: tuple[NameValue, ...]
    request_cookies: int
    post_mime: str
    post_text: str
    post_params: tuple[NameValue, ...]
    status: int
    response_headers: tuple[NameValue, ...]
    response_cookies: int
    mime: str
    content_size: int
    body: str
    body_is_binary: bool
    resource_type: str
    started: datetime
    frames: tuple[WebSocketFrame, ...]

    @property
    def kind(self) -> str:
        """Return static for assets, script for scripts, and data otherwise."""

        if self.resource_type == "script" or _has_part(
            self.mime, _SCRIPT_MIME_PARTS
        ):
            return "script"

        if self.resource_type in _STATIC_RESOURCE_TYPES:
            return "static"

        if self.mime.startswith(_STATIC_MIME_PREFIXES) or _has_part(
            self.mime, _STATIC_MIME_PARTS
        ):
            return "static"

        return "data"

    @property
    def has_body(self) -> bool:
        """Tell whether the HAR file keeps the body of the response."""
        return bool(self.body) or self.body_is_binary


@dataclass(frozen=True)
class HarFile:
    """The entries of one HAR file, recorded on one module."""

    path: Path
    module: str
    entries: tuple[HarEntry, ...]


def read_har(path: Path) -> HarFile:
    """Read a HAR file, and raise HarError when it is not valid."""

    try:
        with path.open(encoding="utf-8") as har_stream:
            document: object = json.load(har_stream)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise HarError(f"{path.name} cannot be read as JSON: {error}") from error

    root = as_dict(document) or {}
    raw_entries = as_list(get_dict(root, "log").get("entries"))

    if raw_entries is None:
        raise HarError(f"{path.name} has no list of entries in log.entries")

    entries = tuple(_read_entry(raw_entry) for raw_entry in raw_entries)
    return HarFile(path=path, module=path.stem, entries=entries)


def list_har_files(folder: Path, module: str | None) -> list[Path]:
    """List the HAR files of a folder, or only the one of a module."""

    if not folder.is_dir():
        return []

    return sorted(
        path
        for path in folder.glob("*.har")
        if module is None or path.stem == module
    )


def site_of(host: str) -> str:
    """Return the registrable domain of a host, such as example.com."""
    labels = host.lower().strip(".").split(".")

    if (
        len(labels) >= 3
        and len(labels[-1]) == _COUNTRY_CODE_LENGTH
        and labels[-2] in _SECOND_LEVEL_LABELS
    ):
        return ".".join(labels[-3:])

    return ".".join(labels[-2:])


def platform_site(har_file: HarFile) -> str:
    """Return the site that serves most of the documents of a HAR file."""
    sites = Counter(
        site_of(entry.host)
        for entry in har_file.entries
        if entry.resource_type == "document"
    )

    if not sites:
        sites = Counter(site_of(entry.host) for entry in har_file.entries)

    return sites.most_common(1)[0][0] if sites else ""


def _read_entry(raw_entry: object) -> HarEntry:
    entry = as_dict(raw_entry)

    if entry is None:
        raise HarError("an entry of log.entries is not an object")

    request = get_dict(entry, "request")
    response = get_dict(entry, "response")
    content = get_dict(response, "content")
    post_data = get_dict(request, "postData")
    url = get_str(request, "url")
    address = urlsplit(url)
    body, body_is_binary = _read_body(content)
    return HarEntry(
        method=get_str(request, "method").upper(),
        url=url,
        host=(address.hostname or "").lower(),
        path=address.path or "/",
        query=tuple(
            NameValue(name, value)
            for name, value in parse_qsl(address.query, keep_blank_values=True)
        ),
        request_headers=_read_pairs(get_list(request, "headers")),
        request_cookies=len(get_list(request, "cookies")),
        post_mime=get_str(post_data, "mimeType").lower(),
        post_text=get_str(post_data, "text"),
        post_params=_read_pairs(get_list(post_data, "params")),
        status=int(get_number(response, "status") or 0),
        response_headers=_read_pairs(get_list(response, "headers")),
        response_cookies=len(get_list(response, "cookies")),
        mime=get_str(content, "mimeType").split(";")[0].strip().lower(),
        content_size=int(get_number(content, "size") or 0),
        body=body,
        body_is_binary=body_is_binary,
        resource_type=get_str(entry, "_resourceType").lower(),
        started=_parse_time(get_str(entry, "startedDateTime")),
        frames=_read_frames(get_list(entry, "_webSocketMessages")),
    )


def _read_body(content: dict[str, object]) -> tuple[str, bool]:
    text = get_str(content, "text")

    if get_str(content, "encoding") != "base64":
        return text, False

    try:
        raw_bytes = base64.b64decode(text)
    except (binascii.Error, ValueError):
        return "", True

    try:
        return raw_bytes.decode("utf-8"), False
    except UnicodeDecodeError:
        return "", True


def _read_pairs(items: list[object]) -> tuple[NameValue, ...]:
    pairs: list[NameValue] = []

    for item in items:
        pair = as_dict(item)

        if pair is not None:
            pairs.append(NameValue(get_str(pair, "name"), get_str(pair, "value")))

    return tuple(pairs)


def _read_frames(items: list[object]) -> tuple[WebSocketFrame, ...]:
    frames: list[WebSocketFrame] = []

    for item in items:
        frame = as_dict(item)

        if frame is None:
            continue

        frames.append(
            WebSocketFrame(
                direction=get_str(frame, "type"),
                opcode=int(get_number(frame, "opcode") or 0),
                data=get_str(frame, "data"),
                time=datetime.fromtimestamp(
                    get_number(frame, "time") or 0.0, tz=UTC
                ),
            )
        )

    return tuple(frames)


def _parse_time(text: str) -> datetime:
    try:
        moment = datetime.fromisoformat(text)
    except ValueError:
        return datetime.fromtimestamp(0, tz=UTC)

    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _has_part(text: str, parts: tuple[str, ...]) -> bool:
    return any(part in text for part in parts)
