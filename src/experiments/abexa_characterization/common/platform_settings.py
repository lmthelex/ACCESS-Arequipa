"""Reading of the platform settings and of the credentials.

The settings file holds every detail of the platform: its addresses, the
steps of the login, the requests to send and the names of the fields to read.
Git ignores it with the rest of the data folder, so the code of the
experiment holds none of those details.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from abexa_characterization.common.json_access import (
    as_dict,
    as_list,
    get_dict,
    get_list,
    get_number,
    get_str,
)

PLACEHOLDER = re.compile(r"\{([A-Za-z]+)\}")
LOGIN_PLACEHOLDERS = frozenset({"user", "password", "today"})
REQUEST_PLACEHOLDERS = frozenset({"day", "today"})
PAGE_PLACEHOLDERS = frozenset({"today"})
_METHODS = ("GET", "POST")
_SECURE_SCHEME = "https://"
_PLACEHOLDER_NAME = re.compile(r"^[A-Za-z]+$")
_WRITE_WORDS = re.compile(
    r"insert|update|delete|remove|save|eliminar|actualizar|registrar|guardar"
    r"|grabar|anular|modificar|editar|borrar|cambiar|asignar|crear",
    re.IGNORECASE,
)
_CREDENTIAL_LINE = re.compile(r"^([A-Za-z_]\w*)\s*:\s*(.*?)\s*$")
_QUOTES = ("'", '"')
_MIN_QUOTED = 2
_CREDENTIAL_KEYS = ("user", "password")


class SettingsError(Exception):
    """A settings or credentials file that the task cannot use."""


@dataclass(frozen=True)
class ValueSource:
    """The values of a placeholder: a fixed list, or a field of an earlier reply."""

    values: tuple[str, ...]
    request: str
    path: str
    excluded: tuple[str, ...]


@dataclass(frozen=True)
class RequestTemplate:
    """A request of the settings, whose texts hold placeholders in braces."""

    name: str
    method: str
    url: str
    query: tuple[tuple[str, str], ...]
    form: tuple[tuple[str, str], ...]
    headers: tuple[tuple[str, str], ...]
    each: tuple[tuple[str, ValueSource], ...]
    next_url: str
    failure: str


@dataclass(frozen=True)
class DownloadPart:
    """A part of the download, with the pages it opens and its requests."""

    name: str
    pages: tuple[RequestTemplate, ...]
    requests: tuple[RequestTemplate, ...]


@dataclass(frozen=True)
class DownloadSettings:
    """The hours, the pacing, the login steps and the parts of the download."""

    time_zone: str
    first_hour: time
    last_hour: time
    pause_seconds: float
    timeout_seconds: float
    headers: tuple[tuple[str, str], ...]
    login: tuple[RequestTemplate, ...]
    parts: tuple[DownloadPart, ...]


@dataclass(frozen=True)
class Credentials:
    """The user and the password of the platform, kept out of every log."""

    user: str = field(repr=False)
    password: str = field(repr=False)


def read_settings(path: Path) -> DownloadSettings:
    """Read the download settings, and raise SettingsError when they are not usable.

    Every request must use GET or POST over HTTPS, hold no word that suggests a
    write, and use only known placeholders. A placeholder that takes its values
    from an earlier reply must name an earlier request of its part without
    placeholders, and no two requests share a name.
    """
    document = read_toml(path)
    window = get_dict(document, "window")
    client = get_dict(document, "client")
    login = tuple(
        _template(raw, f"login step {number}", LOGIN_PLACEHOLDERS)
        for number, raw in enumerate(get_list(document, "login"), 1)
    )
    parts = tuple(
        _part(raw, f"part {number}")
        for number, raw in enumerate(get_list(document, "parts"), 1)
    )
    names = [template.name for part in parts for template in part.requests]

    if not login or not parts:
        raise SettingsError(f"{path.name} needs a login step and a part")

    if len(names) != len(set(names)):
        raise SettingsError(f"Two requests of {path.name} share a name")

    return DownloadSettings(
        time_zone=_zone(window),
        first_hour=_hour(window, "first_hour"),
        last_hour=_hour(window, "last_hour"),
        pause_seconds=_positive(client, "pause_seconds"),
        timeout_seconds=_positive(client, "timeout_seconds"),
        headers=_pairs(client, "headers", "client"),
        login=login,
        parts=parts,
    )


def read_names(path: Path, table: str, keys: tuple[str, ...]) -> dict[str, str]:
    """Read the texts of a settings table, and raise SettingsError when one lacks."""
    entries = get_dict(read_toml(path), table)
    names = {key: _text(entries.get(key)) or "" for key in keys}
    missing = [key for key, value in names.items() if not value]

    if missing:
        raise SettingsError(f"{path.name} lacks {', '.join(missing)} in [{table}]")

    return names


def read_credentials(path: Path) -> Credentials:
    """Read the user and the password from a flat YAML file of key: value lines."""

    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError as error:
        raise SettingsError(
            f"{path.name} cannot be read: {error.strerror}"
        ) from None

    values: dict[str, str] = {}

    for number, line in enumerate(lines, 1):
        stripped = line.strip()

        if not stripped or stripped.startswith("#"):
            continue

        match = _CREDENTIAL_LINE.match(stripped)

        if match is None:
            raise SettingsError(
                f"Line {number} of {path.name} is not a key: value line"
            )

        values[match.group(1)] = _unquoted(match.group(2))

    missing = [key for key in _CREDENTIAL_KEYS if not values.get(key)]

    if missing:
        raise SettingsError(f"{path.name} lacks {', '.join(missing)}")

    return Credentials(user=values["user"], password=values["password"])


def read_toml(path: Path) -> dict[str, object]:
    """Read a TOML file, and raise SettingsError when it is missing or not valid."""

    try:
        with path.open("rb") as stream:
            document: dict[str, object] = tomllib.load(stream)
    except OSError as error:
        raise SettingsError(
            f"{path.name} cannot be read: {error.strerror}"
        ) from None
    except tomllib.TOMLDecodeError as error:
        raise SettingsError(f"{path.name} is not valid TOML: {error}") from None

    return document


def _part(raw: object, label: str) -> DownloadPart:
    entry = as_dict(raw)

    if entry is None:
        raise SettingsError(f"The {label} is not a table")

    name = get_str(entry, "name") or label
    pages = tuple(
        _template(page, f"page {number} of {name}", PAGE_PLACEHOLDERS)
        for number, page in enumerate(get_list(entry, "pages"), 1)
    )
    requests = tuple(
        _template(request, f"request {number} of {name}", REQUEST_PLACEHOLDERS)
        for number, request in enumerate(get_list(entry, "requests"), 1)
    )

    if not requests:
        raise SettingsError(f"{name} needs a request")

    _check_references(requests)
    return DownloadPart(name=name, pages=pages, requests=requests)


def _template(raw: object, label: str, allowed: frozenset[str]) -> RequestTemplate:
    entry = as_dict(raw)

    if entry is None:
        raise SettingsError(f"The {label} is not a table")

    name = get_str(entry, "name") or label
    method = get_str(entry, "method").upper()
    url = get_str(entry, "url")

    if method not in _METHODS:
        raise SettingsError(f"{name} uses {method or 'no method'}, not GET or POST")

    if not url.startswith(_SECURE_SCHEME):
        raise SettingsError(
            f"{name} needs an address that starts with {_SECURE_SCHEME}"
        )

    template = RequestTemplate(
        name=name,
        method=method,
        url=url,
        query=_pairs(entry, "query", name),
        form=_pairs(entry, "form", name),
        headers=_pairs(entry, "headers", name),
        each=_sources(entry, name),
        next_url=get_str(entry, "next_url"),
        failure=get_str(entry, "failure"),
    )
    _check_next_url(template)
    _check_failure(template)
    _check_read_only(template)
    _check_placeholders(template, allowed | {key for key, _value in template.each})
    return template


def _pairs(
    entry: dict[str, object], key: str, owner: str
) -> tuple[tuple[str, str], ...]:
    pairs: list[tuple[str, str]] = []

    for name, value in get_dict(entry, key).items():
        text = _text(value)

        if text is None:
            raise SettingsError(f"{key}.{name} of {owner} is not a text or a number")

        pairs.append((name, text))

    return tuple(pairs)


def _sources(
    entry: dict[str, object], owner: str
) -> tuple[tuple[str, ValueSource], ...]:
    sources: list[tuple[str, ValueSource]] = []

    for name, raw in get_dict(entry, "each").items():
        label = f"each.{name} of {owner}"

        if not _PLACEHOLDER_NAME.match(name):
            raise SettingsError(f"{label} needs a name made of letters only")

        sources.append((name, _source(raw, label)))

    return tuple(sources)


def _source(raw: object, label: str) -> ValueSource:
    listed = as_list(raw)

    if listed is not None:
        values = tuple(_text(value) or "" for value in listed)

        if not values or not all(values):
            raise SettingsError(f"{label} needs a list of texts or numbers")

        return ValueSource(values=values, request="", path="", excluded=())

    table = as_dict(raw)

    if table is None or not get_str(table, "from") or not get_str(table, "path"):
        raise SettingsError(f"{label} needs a list, or a table with from and path")

    return ValueSource(
        values=(),
        request=get_str(table, "from"),
        path=get_str(table, "path"),
        excluded=tuple(_text(value) or "" for value in get_list(table, "exclude")),
    )


def _check_next_url(template: RequestTemplate) -> None:
    if not template.next_url:
        return

    try:
        pattern = re.compile(template.next_url)
    except re.error as error:
        raise SettingsError(
            f"next_url of {template.name} is not valid: {error}"
        ) from None

    if pattern.groups < 1:
        raise SettingsError(
            f"next_url of {template.name} needs a group for the address"
        )


def _check_failure(template: RequestTemplate) -> None:
    try:
        re.compile(template.failure)
    except re.error as error:
        raise SettingsError(
            f"failure of {template.name} is not valid: {error}"
        ) from None


def _check_read_only(template: RequestTemplate) -> None:
    texts = [template.url]
    texts.extend(f"{name} {value}" for name, value in template.query + template.form)
    match = _WRITE_WORDS.search(" ".join(texts))

    if match is not None:
        raise SettingsError(
            f"{template.name} holds the word {match.group(0)}, which suggests a "
            "write, so the task refuses it"
        )


def _check_placeholders(template: RequestTemplate, allowed: frozenset[str]) -> None:
    texts = [template.url]
    texts.extend(
        value for _name, value in template.query + template.form + template.headers
    )
    unknown = {
        match.group(1)
        for text in texts
        for match in PLACEHOLDER.finditer(text)
        if match.group(1) not in allowed
    }

    if unknown:
        raise SettingsError(
            f"{template.name} uses unknown placeholders: "
            f"{', '.join(sorted(unknown))}"
        )


def _check_references(requests: tuple[RequestTemplate, ...]) -> None:
    earlier: dict[str, RequestTemplate] = {}

    for template in requests:
        if template.name in earlier:
            raise SettingsError(f"Two requests are named {template.name}")

        for name, source in template.each:
            referenced = earlier.get(source.request)

            if source.request and (referenced is None or referenced.each):
                raise SettingsError(
                    f"each.{name} of {template.name} needs an earlier request "
                    "without placeholder values"
                )

        earlier[template.name] = template


def _zone(table: dict[str, object]) -> str:
    name = get_str(table, "time_zone")

    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise SettingsError("time_zone needs a name such as America/Lima") from None

    return name


def _hour(table: dict[str, object], key: str) -> time:
    try:
        return time.fromisoformat(get_str(table, key))
    except ValueError:
        raise SettingsError(f"{key} needs an hour such as 00:30") from None


def _positive(table: dict[str, object], key: str) -> float:
    number = get_number(table, key)

    if number is None or number <= 0:
        raise SettingsError(f"{key} needs a positive number")

    return number


def _text(value: object) -> str | None:
    if isinstance(value, str):
        return value

    if isinstance(value, bool) or not isinstance(value, int | float):
        return None

    return str(value)


def _unquoted(text: str) -> str:
    if len(text) >= _MIN_QUOTED and text[0] == text[-1] and text[0] in _QUOTES:
        return text[1:-1]

    return text
