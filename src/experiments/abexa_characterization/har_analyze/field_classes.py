"""Proposal, reading and storage of the classes of the fields."""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from abexa_characterization.common.json_access import as_dict, as_list, get_str
from abexa_characterization.har_analyze.field_profiling import FieldProfile
from abexa_characterization.har_analyze.name_words import words_of

CLASSES = ("measured", "derived", "configuration", "identifier", "personal")
STATUSES = ("proposed", "confirmed")
_PERSONAL_WORDS = frozenset(
    {
        "conductor",
        "chofer",
        "driver",
        "dni",
        "telefono",
        "telef",
        "phone",
        "celular",
        "email",
        "correo",
        "mail",
        "usuario",
        "user",
        "persona",
        "person",
        "propietario",
        "owner",
        "cobrador",
        "datero",
        "apellido",
        "apellidos",
        "licencia",
        "brevete",
    }
)
_IDENTIFIER_WORDS = frozenset(
    {
        "id",
        "cod",
        "codigo",
        "code",
        "imei",
        "placa",
        "plate",
        "padron",
        "uuid",
        "guid",
        "serial",
        "nro",
        "num",
        "numero",
        "identifier",
    }
)
_SECONDARY_WORDS = frozenset({"anterior", "previo", "previous"})
_MEASURED_WORDS = frozenset(
    {
        "lat",
        "latitud",
        "latitude",
        "lon",
        "lng",
        "longitud",
        "longitude",
        "velocidad",
        "speed",
        "rumbo",
        "heading",
        "course",
        "curso",
        "angulo",
        "angle",
        "altitud",
        "altitude",
        "ignicion",
        "ignition",
        "encendido",
        "motor",
        "satelites",
        "satellites",
        "hdop",
        "bateria",
        "battery",
        "voltaje",
        "voltage",
        "temperatura",
        "temperature",
        "odometro",
        "odometer",
        "panico",
        "panic",
    }
)
_POSITION_TIME_WORDS = frozenset(
    {"paso", "gps", "posicion", "position", "registro", "stamp", "timestamp"}
)
_SCHEDULE_WORDS = frozenset({"programada", "programado", "scheduled", "ini", "fin"})
_DERIVED_WORDS = frozenset(
    {
        "distancia",
        "distance",
        "km",
        "kilometraje",
        "duracion",
        "duration",
        "tiempo",
        "total",
        "totales",
        "promedio",
        "average",
        "suma",
        "cantidad",
        "count",
        "cuenta",
        "exceso",
        "retraso",
        "delay",
        "adelanto",
        "estado",
        "status",
        "direccion",
        "address",
        "zona",
        "porcentaje",
        "diferencia",
        "dif",
        "diff",
        "diffpositivo",
        "frecuencia",
        "volada",
        "fuera",
        "produccion",
        "cobertura",
        "dias",
        "conexion",
        "connected",
        "alerta",
        "resultado",
        "mensaje",
        "message",
        "success",
        "valid",
    }
)
_CONFIGURATION_WORDS = frozenset(
    {
        "ruta",
        "route",
        "recorrido",
        "geocerca",
        "geofence",
        "color",
        "icono",
        "ico",
        "icon",
        "marcador",
        "label",
        "etiqueta",
        "alias",
        "descripcion",
        "description",
        "des",
        "grupo",
        "group",
        "limite",
        "limit",
        "umbral",
        "tipo",
        "type",
        "nombre",
        "nom",
        "name",
        "orden",
        "order",
        "radio",
        "radius",
        "control",
        "activo",
        "active",
        "predeterminado",
        "lado",
        "sentido",
        "version",
        "empresa",
        "company",
    }
)
_NAME_WORDS = frozenset({"nom", "nombre", "nombres", "name", "completo", "full"})
_SECRET_WORDS = frozenset(
    {
        "token",
        "password",
        "passwd",
        "pwd",
        "secret",
        "clave",
        "contrasena",
        "sid",
        "apikey",
        "jwt",
    }
)
_PERSON_NAME = re.compile(r"^[^\W\d_]{2,}(?: [^\W\d_]{2,}){1,4}$")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+$")
_VALUE_SHARE = 0.5
_NAME_SHARE = 0.6
_HEADER = """\
# Classes of the fields of the data sources of the Abexa characterization.
# The analysis appends every new field with a proposed class, and never
# changes an entry that is already here. A class is measured, derived,
# configuration, identifier or personal, and an empty class means that no
# rule matched. Set the class you confirm and change the status to confirmed.
"""


class FieldClassError(ValueError):
    """Raised when the file of field classes cannot be read."""


@dataclass(frozen=True)
class FieldClass:
    """The class of a field of a data source, and whether a person confirmed it."""

    source: str
    field: str
    field_class: str
    status: str


def read_field_classes(path: Path) -> dict[tuple[str, str], FieldClass]:
    """Read the classes of the fields, keyed by data source and field."""

    if not path.exists():
        return {}

    try:
        with path.open("rb") as stream:
            document = tomllib.load(stream)
    except tomllib.TOMLDecodeError as error:
        raise FieldClassError(f"{path.name} is not valid TOML: {error}") from error

    classes: dict[tuple[str, str], FieldClass] = {}

    for raw_entry in as_list(document.get("fields")) or []:
        entry = as_dict(raw_entry)

        if entry is None:
            continue

        field_class = FieldClass(
            source=get_str(entry, "source"),
            field=get_str(entry, "field"),
            field_class=get_str(entry, "class"),
            status=get_str(entry, "status"),
        )
        classes[(field_class.source, field_class.field)] = field_class

    return classes


def append_field_classes(path: Path, new_classes: list[FieldClass]) -> None:
    """Append entries to the file of field classes, creating it when missing."""

    if not new_classes:
        return

    is_new_file = not path.exists()

    with path.open("a", encoding="utf-8") as stream:
        if is_new_file:
            stream.write(_HEADER)

        stream.writelines(_entry_text(field_class) for field_class in new_classes)


def propose_class(profile: FieldProfile) -> str:
    """Propose the class of a field from its name and its values."""
    words = words_of(profile.key)
    is_time_or_flag = profile.timestamp_format is not None or profile.types == (
        "bool",
    )

    if (words & _PERSONAL_WORDS and not is_time_or_flag) or _holds_person_names(
        profile, words
    ):
        return "personal"

    if _share(profile, _EMAIL) >= _VALUE_SHARE:
        return "personal"

    if words & _IDENTIFIER_WORDS:
        return "identifier"

    if words & _SECONDARY_WORDS:
        return "derived"

    if words & _MEASURED_WORDS:
        return "measured"

    if profile.timestamp_format is not None:
        return _propose_time_class(words)

    if words & _DERIVED_WORDS:
        return "derived"

    if words & _CONFIGURATION_WORDS:
        return "configuration"

    return ""


def is_secret(profile: FieldProfile) -> bool:
    """Tell whether a field holds a secret, such as a token or a password."""
    words = words_of(profile.key)
    return bool(words & _SECRET_WORDS) or {"api", "key"} <= words


def is_hidden(profile: FieldProfile, field_class: FieldClass | None) -> bool:
    """Tell whether the values of a field stay out of the report."""

    if is_secret(profile):
        return True

    if field_class is not None and field_class.field_class == "personal":
        return True

    unconfirmed = field_class is None or field_class.status != "confirmed"
    return unconfirmed and propose_class(profile) == "personal"


def _propose_time_class(words: frozenset[str]) -> str:
    if words & _SCHEDULE_WORDS:
        return "configuration"

    if words & _POSITION_TIME_WORDS:
        return "measured"

    return "derived"


def _holds_person_names(profile: FieldProfile, words: frozenset[str]) -> bool:
    is_bare_name = bool(words) and words <= _NAME_WORDS
    return is_bare_name and _share(profile, _PERSON_NAME) >= _NAME_SHARE


def _share(profile: FieldProfile, pattern: re.Pattern[str]) -> float:
    texts = profile.distinct_texts

    if not texts:
        return 0.0

    return sum(1 for text in texts if pattern.match(text)) / len(texts)


def _entry_text(field_class: FieldClass) -> str:
    return (
        "\n[[fields]]\n"
        f"source = {_toml_string(field_class.source)}\n"
        f"field = {_toml_string(field_class.field)}\n"
        f"class = {_toml_string(field_class.field_class)}\n"
        f"status = {_toml_string(field_class.status)}\n"
    )


def _toml_string(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)
