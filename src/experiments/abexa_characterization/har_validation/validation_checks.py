"""Checks of the HAR files, and rendering of their results as Markdown."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from abexa_characterization.common.body_decoding import decode_body
from abexa_characterization.common.har_reading import (
    HarEntry,
    HarError,
    NameValue,
    read_har,
)
from abexa_characterization.common.markdown_tables import table
from abexa_characterization.common.source_grouping import request_parameters
from abexa_characterization.common.websocket_decoding import (
    decode_connection,
    mqtt_connect_has_credentials,
)

_COOKIE_HEADERS = frozenset({"cookie", "set-cookie"})
_AUTHORIZATION_HEADERS = frozenset({"authorization", "proxy-authorization"})
_TOKEN_NAMES = frozenset({"key", "sid", "sig", "auth", "code", "jwt"})
_TOKEN_PARTS = ("token", "apikey", "api_key", "secret", "signature", "session")
_PASSWORD_NAMES = frozenset({"pass", "pwd", "clave"})
_PASSWORD_PARTS = ("password", "passwd", "contrasena", "contraseña")
_SECRET_KEY = re.compile(
    r'"[\w-]*(?:token|password|secret|api_?key)[\w-]*"\s*:', re.IGNORECASE
)
_SUCCESS_FIRST = 200
_SUCCESS_LAST = 299
_NO_CONTENT = 204
_BINARY_OPCODE = 2


def _default_formats() -> Counter[str]:
    return Counter()


@dataclass(frozen=True)
class FileValidation:
    """The result of the checks of one HAR file."""

    file_name: str
    error: str = ""
    entries: int = 0
    data_responses: int = 0
    missing_bodies: int = 0
    cookies: int = 0
    authorization_headers: int = 0
    login_credentials: int = 0
    address_tokens: int = 0
    header_tokens: int = 0
    body_tokens: int = 0
    message_credentials: int = 0
    formats: Counter[str] = field(default_factory=_default_formats)
    connections: int = 0
    messages: int = 0

    @property
    def passed(self) -> bool:
        """Tell whether the file is valid and holds what the recording controls."""
        return not self.error and not (
            self.missing_bodies
            or self.cookies
            or self.authorization_headers
            or self.login_credentials
        )


def validate_har_file(path: Path) -> FileValidation:
    """Check that a HAR file is valid, complete and free of session secrets."""

    try:
        har_file = read_har(path)
    except HarError as error:
        return FileValidation(file_name=path.name, error=str(error))

    entries = har_file.entries
    data_entries = [
        entry for entry in entries if entry.kind == "data" and not entry.frames
    ]
    connections = [entry for entry in entries if entry.frames]
    return FileValidation(
        file_name=path.name,
        entries=len(entries),
        data_responses=len(data_entries),
        missing_bodies=sum(1 for entry in data_entries if _misses_body(entry)),
        cookies=sum(1 for entry in entries if _has_cookies(entry)),
        authorization_headers=sum(
            1
            for entry in entries
            if _has_header(entry.request_headers, _AUTHORIZATION_HEADERS)
        ),
        login_credentials=sum(
            1
            for entry in entries
            if any(
                _is_password_name(item.name) for item in request_parameters(entry)
            )
        ),
        address_tokens=sum(
            1
            for entry in entries
            if any(_is_token_name(item.name) for item in entry.query)
        ),
        header_tokens=sum(1 for entry in entries if _has_token_header(entry)),
        body_tokens=sum(
            1 for entry in data_entries if _SECRET_KEY.search(entry.body)
        ),
        message_credentials=sum(
            1
            for entry in connections
            for frame in entry.frames
            if _message_has_credentials(frame.opcode, frame.data)
        ),
        formats=_formats(data_entries, connections),
        connections=len(connections),
        messages=sum(len(entry.frames) for entry in connections),
    )


def render_validation(results: list[FileValidation], generated: datetime) -> str:
    """Render the results of the checks as a Markdown document."""
    moment = generated.strftime("%Y-%m-%d %H:%M UTC")
    result_rows = [
        [
            result.file_name,
            "pass" if result.passed else "fail",
            result.error,
            str(result.entries),
            str(result.data_responses),
            str(result.missing_bodies),
            str(result.cookies),
            str(result.authorization_headers),
            str(result.login_credentials),
        ]
        for result in results
    ]
    warning_rows = [
        [
            result.file_name,
            str(result.address_tokens),
            str(result.header_tokens),
            str(result.body_tokens),
            str(result.message_credentials),
        ]
        for result in results
    ]
    format_rows = [
        [
            result.file_name,
            ", ".join(
                f"{name} {count}" for name, count in result.formats.most_common()
            ),
            str(result.connections),
            str(result.messages),
        ]
        for result in results
    ]
    return (
        "# Validation of the HAR files\n\n"
        f"Generated on {moment}. A HAR file fails when it is not valid, when a "
        "response lost its body, or when it keeps cookies, authorization headers "
        "or login credentials. The warnings count the secrets that the platform "
        "sends in every recording, such as tokens.\n\n"
        "## Results\n\n"
        + table(
            [
                "File",
                "Result",
                "Error",
                "Requests",
                "Data responses",
                "Missing bodies",
                "Cookies",
                "Authorization headers",
                "Login credentials",
            ],
            result_rows,
        )
        + "\n\n## Warnings\n\n"
        + table(
            [
                "File",
                "Tokens in addresses",
                "Token headers",
                "Tokens in response bodies",
                "Credentials in WebSocket messages",
            ],
            warning_rows,
        )
        + "\n\n## Formats\n\n"
        + table(
            [
                "File",
                "Response formats",
                "WebSocket connections",
                "WebSocket messages",
            ],
            format_rows,
        )
        + "\n"
    )


def _misses_body(entry: HarEntry) -> bool:
    is_success = _SUCCESS_FIRST <= entry.status <= _SUCCESS_LAST
    expects_body = is_success and entry.status != _NO_CONTENT
    return expects_body and entry.content_size > 0 and not entry.has_body


def _has_cookies(entry: HarEntry) -> bool:
    return bool(
        entry.request_cookies
        or entry.response_cookies
        or _has_header(entry.request_headers, _COOKIE_HEADERS)
        or _has_header(entry.response_headers, _COOKIE_HEADERS)
    )


def _has_header(headers: tuple[NameValue, ...], names: frozenset[str]) -> bool:
    return any(header.name.lower() in names for header in headers)


def _has_token_header(entry: HarEntry) -> bool:
    standard = _COOKIE_HEADERS | _AUTHORIZATION_HEADERS
    return any(
        _is_token_name(header.name)
        for header in (*entry.request_headers, *entry.response_headers)
        if header.name.lower() not in standard
    )


def _is_token_name(name: str) -> bool:
    lowered = name.lower()
    return lowered in _TOKEN_NAMES or any(part in lowered for part in _TOKEN_PARTS)


def _is_password_name(name: str) -> bool:
    lowered = name.lower()
    return lowered in _PASSWORD_NAMES or any(
        part in lowered for part in _PASSWORD_PARTS
    )


def _message_has_credentials(opcode: int, data: str) -> bool:
    if opcode == _BINARY_OPCODE:
        return mqtt_connect_has_credentials(data)

    return bool(_SECRET_KEY.search(data))


def _formats(
    data_entries: list[HarEntry], connections: list[HarEntry]
) -> Counter[str]:
    formats: Counter[str] = Counter()

    for entry in data_entries:
        if entry.body_is_binary:
            formats["binary"] += 1
        else:
            formats[decode_body(entry.body, entry.mime).body_format] += 1

    for entry in connections:
        formats.update(
            f"websocket {event.body_format}" for event in decode_connection(entry)
        )

    return formats
