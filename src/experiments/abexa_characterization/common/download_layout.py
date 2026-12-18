"""Layout of the downloaded replies: one folder per day, one file per reply.

A request without placeholder values saves its reply as <request>.json in the
folder of the day. A request with values saves each reply as
<request>/<name>-<value>_<name>-<value>.json, so the name of a file tells the
values that produced it.
"""

from __future__ import annotations

import re
from datetime import date
from pathlib import Path

_UNSAFE = re.compile(r"[^A-Za-z0-9.]+")
_PAIR_SEPARATOR = "_"
_NAME_SEPARATOR = "-"
_REPLACEMENT = "."
_SUFFIX = ".json"


def day_folder(downloads: Path, day: date) -> Path:
    """Return the folder of the replies of one day."""
    return downloads / day.isoformat()


def reply_path(folder: Path, request: str, values: list[tuple[str, str]]) -> Path:
    """Return the file of the reply of a request for some placeholder values."""

    if not values:
        return folder / f"{request}{_SUFFIX}"

    key = _PAIR_SEPARATOR.join(
        f"{name}{_NAME_SEPARATOR}{_UNSAFE.sub(_REPLACEMENT, value)}"
        for name, value in values
    )
    return folder / request / f"{key}{_SUFFIX}"


def reply_files(folder: Path, request: str) -> list[Path]:
    """List the files of the replies of a request that has placeholder values."""
    return sorted((folder / request).glob(f"*{_SUFFIX}"))


def key_values(path: Path) -> dict[str, str]:
    """Return the placeholder values that the name of a reply file holds."""
    values: dict[str, str] = {}

    for pair in path.stem.split(_PAIR_SEPARATOR):
        name, _separator, value = pair.partition(_NAME_SEPARATOR)
        values[name] = value

    return values
