"""Reading of the files that the modules export."""

from __future__ import annotations

import csv
import io
import logging
import re
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree

from abexa_characterization.common.body_decoding import (
    RecordGroup,
    html_table_groups,
    records_from_json,
    records_from_rows,
)
from abexa_characterization.common.json_access import Scalar, load_json
from abexa_characterization.common.settings import LOGGER_NAME

_LOGGER = logging.getLogger(LOGGER_NAME)
_SHEET_PATH = re.compile(r"^xl/worksheets/sheet(\d+)\.xml$")
_COLUMN_LETTERS = re.compile(r"^[A-Z]+")
_SPREADSHEET = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_SHARED_STRINGS = "xl/sharedStrings.xml"
_TEXT_SUFFIXES = (".csv", ".tsv", ".txt")
_MARKUP_SUFFIXES = (".xls", ".htm", ".html")
_SNIFF_SIZE = 8192
_ALPHABET_SIZE = 26


@dataclass(frozen=True)
class ExportFile:
    """A file exported from a module."""

    path: Path
    module: str


@dataclass(frozen=True)
class ExportTable:
    """The records of one table or sheet of an exported file."""

    file_name: str
    module: str
    sheet: str
    body_format: str
    groups: tuple[RecordGroup, ...]
    modified: datetime


@dataclass(frozen=True)
class _Sheet:
    name: str
    body_format: str
    groups: tuple[RecordGroup, ...]


def list_export_files(
    folder: Path, modules: list[str], module_filter: str | None
) -> list[ExportFile]:
    """List the exported files whose name starts with a module name."""

    if not folder.is_dir():
        return []

    export_files: list[ExportFile] = []

    for path in sorted(folder.iterdir()):
        if not path.is_file():
            continue

        module = _module_of(path.stem, modules)

        if module is None:
            _LOGGER.warning("%s matches no module name and is skipped", path.name)
        elif module_filter is None or module == module_filter:
            export_files.append(ExportFile(path, module))

    return export_files


def read_export(export_file: ExportFile) -> list[ExportTable]:
    """Read the tables of an exported file, or none when its format is unknown."""
    path = export_file.path

    try:
        sheets = _read_sheets(path)
        modified = datetime.fromtimestamp(path.stat().st_mtime, tz=UTC)
    except (OSError, ValueError, zipfile.BadZipFile, csv.Error) as error:
        _LOGGER.warning("%s cannot be read: %s", path.name, error)
        return []

    if sheets is None:
        _LOGGER.warning("%s has an unsupported format and is skipped", path.name)
        return []

    return [
        ExportTable(
            path.name,
            export_file.module,
            sheet.name,
            sheet.body_format,
            sheet.groups,
            modified,
        )
        for sheet in sheets
    ]


def _module_of(stem: str, modules: list[str]) -> str | None:
    matching = [module for module in modules if stem.startswith(f"{module}_")]
    return max(matching, key=len) if matching else None


def _read_sheets(path: Path) -> list[_Sheet] | None:
    suffix = path.suffix.lower()

    if suffix == ".xlsx":
        return _read_xlsx(path)

    if suffix == ".json":
        return [_Sheet("", "json", records_from_json(load_json(_read_text(path))))]

    if suffix not in _TEXT_SUFFIXES and suffix not in _MARKUP_SUFFIXES:
        return None

    text = _read_text(path)

    if text.lstrip().startswith("<"):
        return [_Sheet("", "html", html_table_groups(text))]

    if suffix in _TEXT_SUFFIXES:
        return [_Sheet("", "csv", _csv_groups(text))]

    return None


def _read_text(path: Path) -> str:
    raw_bytes = path.read_bytes()

    try:
        return raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1")


def _csv_groups(text: str) -> tuple[RecordGroup, ...]:
    try:
        delimiter = csv.Sniffer().sniff(text[:_SNIFF_SIZE], ",;\t|").delimiter
    except csv.Error:
        delimiter = ","

    rows = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    return (RecordGroup("[]", records_from_rows(rows)),)


def _read_xlsx(path: Path) -> list[_Sheet]:
    sheets: list[_Sheet] = []

    with zipfile.ZipFile(path) as workbook:
        names = workbook.namelist()
        shared = _shared_strings(workbook) if _SHARED_STRINGS in names else []
        sheet_paths = sorted(
            (int(match.group(1)), name)
            for name in names
            if (match := _SHEET_PATH.match(name))
        )

        for number, name in sheet_paths:
            root = _parse_xml(workbook.read(name))
            records = records_from_rows(_sheet_rows(root, shared))
            sheets.append(
                _Sheet(f"sheet{number}", "xlsx", (RecordGroup("[]", records),))
            )

    return sheets


def _parse_xml(content: bytes) -> ElementTree.Element:
    try:
        return ElementTree.fromstring(content)
    except ElementTree.ParseError as error:
        raise ValueError(
            f"a part of the workbook is not valid XML: {error}"
        ) from error


def _shared_strings(workbook: zipfile.ZipFile) -> list[str]:
    root = _parse_xml(workbook.read(_SHARED_STRINGS))
    return [
        "".join(part.text or "" for part in item.iter(f"{_SPREADSHEET}t"))
        for item in root.iter(f"{_SPREADSHEET}si")
    ]


def _sheet_rows(root: ElementTree.Element, shared: list[str]) -> list[list[Scalar]]:
    rows: list[list[Scalar]] = []

    for row in root.iter(f"{_SPREADSHEET}row"):
        cells: dict[int, Scalar] = {}

        for cell in row.iter(f"{_SPREADSHEET}c"):
            column = _column_index(cell.get("r", ""), len(cells))
            cells[column] = _cell_value(cell, shared)

        width = max(cells, default=-1) + 1
        rows.append([cells.get(column) for column in range(width)])

    return rows


def _column_index(reference: str, fallback: int) -> int:
    letters = _COLUMN_LETTERS.match(reference)

    if letters is None:
        return fallback

    index = 0

    for letter in letters.group():
        index = index * _ALPHABET_SIZE + ord(letter) - ord("A") + 1

    return index - 1


def _cell_value(cell: ElementTree.Element, shared: list[str]) -> Scalar:
    cell_type = cell.get("t", "")

    if cell_type == "inlineStr":
        return (
            "".join(part.text or "" for part in cell.iter(f"{_SPREADSHEET}t"))
            or None
        )

    value_element = cell.find(f"{_SPREADSHEET}v")
    text = value_element.text if value_element is not None else None

    if text is None:
        return None

    if cell_type == "s":
        index = int(text)
        return shared[index] if index < len(shared) else None

    if cell_type == "b":
        return text == "1"

    if cell_type in ("str", "e"):
        return text

    return _number(text)


def _number(text: str) -> Scalar:
    try:
        number = float(text)
    except ValueError:
        return text

    return int(number) if number.is_integer() else number
