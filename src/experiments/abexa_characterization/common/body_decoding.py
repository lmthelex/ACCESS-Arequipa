"""Decoding of response bodies into groups of flat records."""

from __future__ import annotations

import json
import re
from collections.abc import Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import TypeAlias
from xml.etree import ElementTree

from abexa_characterization.common.json_access import (
    Scalar,
    as_dict,
    as_list,
    load_json,
    to_scalar,
)

_Groups: TypeAlias = dict[str, list[dict[str, Scalar]]]

_PARTIAL_UPDATE = re.compile(r"^\d+\|[A-Za-z]+\|")
_HTML_START = re.compile(
    r"^<(!doctype html|html|head|body|table|div)", re.IGNORECASE
)
_NUMERIC_TEXT = re.compile(r"^-?\d+([.,]\d+)?$")
_LETTER = re.compile(r"[^\W\d_]")
_DIGIT_RUN = re.compile(r"\d+")
_SECTION_SEPARATOR = "^"
_ROW_SEPARATORS = ("\n", "~", "¬", "*", "|")
_COLUMN_SEPARATORS = ("|", ";", "\t", ",", "?")
_SINGLE_ROW_SEPARATOR = "|"
_MIN_COLUMN_SHARE = 0.9
_MAX_COLUMNS = 200
_KEY_FIELD = "{key}"
_MAX_LABEL = 60
_LABELED_VALUE = re.compile(r":\s*\S")
_MAX_JSON_GAP = 3


@dataclass(frozen=True)
class RecordGroup:
    """The records found at one path of a body, such as the items of a list."""

    path: str
    records: tuple[dict[str, Scalar], ...]


@dataclass(frozen=True)
class DecodedBody:
    """The format of a body and the records it holds."""

    body_format: str
    groups: tuple[RecordGroup, ...]


@dataclass(frozen=True)
class _DeltaSegment:
    kind: str
    identifier: str
    content: str
    end: int


class _TableParser(HTMLParser):
    """Collects the rows of the HTML tables of a document."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tables: list[list[list[str]]] = []
        self._open_tables: list[list[list[str]]] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._skipped_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style"):
            self._skipped_depth += 1
        elif tag == "table":
            self._open_tables.append([])
        elif tag == "tr" and self._open_tables:
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skipped_depth = max(0, self._skipped_depth - 1)
        elif (
            tag in ("td", "th") and self._cell is not None and self._row is not None
        ):
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None and self._open_tables:
            self._open_tables[-1].append(self._row)
            self._row = None
        elif tag == "table" and self._open_tables:
            table = self._open_tables.pop()

            if table:
                self.tables.append(table)

    def handle_data(self, data: str) -> None:
        if self._skipped_depth == 0 and self._cell is not None:
            self._cell.append(data)


def decode_body(text: str, mime: str) -> DecodedBody:
    """Decode a body into records, whatever its format."""
    stripped = text.strip()

    if not stripped:
        return DecodedBody("empty", ())

    parts = json_parts(stripped)

    if parts is not None:
        body_format = "json" if len(parts) == 1 else "json sequence"
        return DecodedBody(body_format, records_from_json_parts(parts))

    if _PARTIAL_UPDATE.match(stripped):
        return DecodedBody("partial page update", _partial_update_groups(stripped))

    if stripped.startswith("<"):
        return _decode_markup(stripped, mime)

    delimited = _delimited_groups(stripped)

    if delimited:
        return DecodedBody("delimited text", delimited)

    return DecodedBody("text", (RecordGroup("", ({"value": stripped},)),))


def json_parts(text: str) -> list[object] | None:
    """Split a text made of one or more JSON documents, or return None."""

    if not text.startswith(("{", "[")):
        return None

    decoder = json.JSONDecoder()
    parts: list[object] = []
    position = 0

    while position < len(text):
        try:
            part, end = decoder.raw_decode(text, position)
        except json.JSONDecodeError:
            return None

        parts.append(part)
        position = _next_json_start(text, end)

        if position < 0:
            return None

    return parts


def records_from_json(value: object) -> tuple[RecordGroup, ...]:
    """Collect the records of one JSON document."""
    return records_from_json_parts([value])


def records_from_json_parts(parts: list[object]) -> tuple[RecordGroup, ...]:
    """Collect the records of a sequence of JSON documents, one prefix each."""
    groups: _Groups = {}

    for number, part in enumerate(parts, start=1):
        _collect(part, f"#{number}" if len(parts) > 1 else "", groups)

    return tuple(
        RecordGroup(path, tuple(records)) for path, records in groups.items()
    )


def expand_json_string(value: object) -> object:
    """Parse a string that holds a JSON object or array, or return the value."""

    if not isinstance(value, str) or not value.lstrip().startswith(("{", "[")):
        return value

    try:
        return load_json(value)
    except ValueError:
        return value


def html_table_groups(text: str) -> tuple[RecordGroup, ...]:
    """Collect the rows of every HTML table of a document as records."""
    parser = _TableParser()
    parser.feed(text)
    parser.close()
    groups: list[RecordGroup] = []

    for number, table in enumerate(parser.tables, start=1):
        records = records_from_rows(table)

        if records:
            groups.append(RecordGroup(f"table{number}[]", records))

    return tuple(groups)


def records_from_rows(
    rows: Sequence[Sequence[Scalar]],
) -> tuple[dict[str, Scalar], ...]:
    """Turn table rows into records, with the first row of labels as header."""
    width = max((len(row) for row in rows), default=0)
    header_index = next(
        (index for index, row in enumerate(rows) if _is_header(row, width)), None
    )

    if header_index is None:
        names = [f"col{number}" for number in range(1, width + 1)]
        body = rows
    else:
        names = _column_names(rows[header_index], width)
        body = rows[header_index + 1 :]

    records: list[dict[str, Scalar]] = []

    for row in body:
        cells: list[Scalar] = [_cell_value(cell) for cell in row]

        if all(cell is None for cell in cells):
            continue

        cells.extend([None] * (width - len(cells)))
        records.append(dict(zip(names, cells, strict=False)))

    return tuple(records)


def _next_json_start(text: str, end: int) -> int:
    remainder = text[end:]

    if not remainder.strip():
        return len(text)

    start = re.search(r"[\[{]", remainder)

    if start is None or len(remainder[: start.start()].strip()) > _MAX_JSON_GAP:
        return -1

    return end + start.start()


def _collect(value: object, path: str, groups: _Groups) -> None:
    expanded = expand_json_string(value)
    mapping = as_dict(expanded)

    if mapping is not None:
        keyed = _keyed_items(mapping)

        if keyed is not None:
            _collect(keyed, path, groups)
            return

        record: dict[str, Scalar] = {}
        _flatten(mapping, "", path, record, groups)

        if record:
            groups.setdefault(path, []).append(record)

        return

    items = as_list(expanded)

    if items is not None:
        for item in items:
            _collect(item, f"{path}[]", groups)

        return

    groups.setdefault(path, []).append({"value": to_scalar(expanded)})


def _flatten(
    mapping: dict[str, object],
    prefix: str,
    path: str,
    record: dict[str, Scalar],
    groups: _Groups,
) -> None:
    for key, value in mapping.items():
        expanded = expand_json_string(value)
        name = f"{prefix}{_field_key(key)}"
        nested = as_dict(expanded)
        keyed = _keyed_items(nested) if nested is not None else None

        if keyed is not None:
            _collect(keyed, f"{path}.{name}" if path else name, groups)
            continue

        if nested is not None:
            _flatten(nested, f"{name}.", path, record, groups)
            continue

        if as_list(expanded) is not None:
            _collect(expanded, f"{path}.{name}" if path else name, groups)
            continue

        record[name] = to_scalar(expanded)


def _keyed_items(mapping: dict[str, object]) -> list[object] | None:
    """Turn a mapping keyed by identifiers or ranges into a list of records."""

    if not mapping or any(_LETTER.search(key) for key in mapping):
        return None

    items: list[object] = []

    for key, value in mapping.items():
        nested = as_dict(expand_json_string(value))

        if nested is None:
            items.append({_KEY_FIELD: key, "value": value})
        else:
            items.append({_KEY_FIELD: key, **nested})

    return items


def _field_key(key: str) -> str:
    """Name a key without letters by its shape, such as a time range."""

    if _LETTER.search(key):
        return key

    return f"{{{_DIGIT_RUN.sub('9', key)}}}"


def _decode_markup(text: str, mime: str) -> DecodedBody:
    if "html" not in mime and not _HTML_START.match(text):
        root = _parse_xml(text)

        if root is not None:
            value = {_local_name(root.tag): _element_value(root)}
            return DecodedBody("xml", records_from_json(value))

    return DecodedBody("html", html_table_groups(text))


def _parse_xml(text: str) -> ElementTree.Element | None:
    try:
        return ElementTree.fromstring(text)
    except ElementTree.ParseError:
        return None


def _element_value(element: ElementTree.Element) -> object:
    children = list(element)
    text = (element.text or "").strip()

    if not children and not element.attrib:
        return text or None

    result: dict[str, object] = {
        f"@{name}": value for name, value in element.attrib.items()
    }
    repeated: dict[str, list[object]] = {}

    for child in children:
        repeated.setdefault(_local_name(child.tag), []).append(_element_value(child))

    for tag, values in repeated.items():
        result[tag] = values if len(values) > 1 else values[0]

    if text:
        result["#text"] = text

    return result


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _partial_update_groups(text: str) -> tuple[RecordGroup, ...]:
    groups: list[RecordGroup] = []
    position = 0

    while position < len(text):
        segment = _read_segment(text, position)

        if segment is None:
            break

        if segment.kind == "updatePanel":
            inner_groups = html_table_groups(segment.content)
        elif segment.kind.lower().endswith("json"):
            inner_groups = records_from_json(expand_json_string(segment.content))
        else:
            inner_groups = ()

        groups.extend(
            RecordGroup(f"{segment.identifier}.{group.path}", group.records)
            for group in inner_groups
        )
        position = segment.end

    return tuple(groups)


def _read_segment(text: str, position: int) -> _DeltaSegment | None:
    length_end = text.find("|", position)
    kind_end = text.find("|", length_end + 1) if length_end >= 0 else -1
    identifier_end = text.find("|", kind_end + 1) if kind_end >= 0 else -1

    if identifier_end < 0 or not text[position:length_end].isdigit():
        return None

    content_start = identifier_end + 1
    content_end = content_start + int(text[position:length_end])
    return _DeltaSegment(
        kind=text[length_end + 1 : kind_end],
        identifier=text[kind_end + 1 : identifier_end],
        content=text[content_start:content_end],
        end=content_end + 1,
    )


def _delimited_groups(text: str) -> tuple[RecordGroup, ...]:
    """Split a text into sections, records and columns by its separators."""
    sections = [
        section.strip()
        for section in text.split(_SECTION_SEPARATOR)
        if section.strip()
    ]
    tables = [_section_rows(section) for section in sections]

    if all(rows is None for rows in tables):
        return ()

    groups: list[RecordGroup] = []

    for number, (section, rows) in enumerate(zip(sections, tables, strict=True), 1):
        path = f"#{number}[]" if len(sections) > 1 else "[]"
        records: tuple[dict[str, Scalar], ...] = (
            tuple(_delimited_record(row) for row in rows)
            if rows is not None
            else ({"value": section},)
        )
        groups.append(RecordGroup(path, records))

    return tuple(groups)


def _section_rows(section: str) -> list[list[str]] | None:
    """Find the record and column separators that explain most cells."""
    best: list[list[str]] | None = None
    best_cells = 0

    for row_separator in _ROW_SEPARATORS:
        rows = [
            row.rstrip("\r") for row in section.split(row_separator) if row.strip()
        ]

        if len(rows) < 2:
            continue

        for column_separator in _COLUMN_SEPARATORS:
            if column_separator == row_separator:
                continue

            with_separator = sum(1 for row in rows if column_separator in row)

            if with_separator < _MIN_COLUMN_SHARE * len(rows):
                continue

            split_rows = [row.split(column_separator) for row in rows]
            cells = sum(len(row) for row in split_rows)

            if cells > best_cells:
                best, best_cells = split_rows, cells

    if best is None and _SINGLE_ROW_SEPARATOR in section:
        best = [section.split(_SINGLE_ROW_SEPARATOR)]

    if best is None or max(len(row) for row in best) > _MAX_COLUMNS:
        return None

    return best


def _delimited_record(row: list[str]) -> dict[str, Scalar]:
    return {
        f"col{number}": _cell_value(cell) for number, cell in enumerate(row, start=1)
    }


def _is_header(row: Sequence[Scalar], width: int) -> bool:
    labels = [cell for cell in row if _cell_value(cell) is not None]
    return len(labels) >= max(1, (width + 1) // 2) and all(
        _is_label(cell) for cell in labels
    )


def _is_label(cell: Scalar) -> bool:
    """Tell whether a cell names a column, unlike a value or a label with one."""

    if not isinstance(cell, str):
        return False

    stripped = cell.strip()
    return (
        len(stripped) <= _MAX_LABEL
        and "@" not in stripped
        and not _NUMERIC_TEXT.match(stripped)
        and not _LABELED_VALUE.search(stripped)
    )


def _column_names(row: Sequence[Scalar], width: int) -> list[str]:
    names: list[str] = []

    for index in range(width):
        cell = _cell_value(row[index]) if index < len(row) else None
        label = str(cell) if cell is not None else f"col{index + 1}"
        names.append(label if label not in names else f"{label}_{index + 1}")

    return names


def _cell_value(cell: Scalar) -> Scalar:
    if isinstance(cell, str):
        stripped = cell.strip()
        return stripped or None

    return cell
