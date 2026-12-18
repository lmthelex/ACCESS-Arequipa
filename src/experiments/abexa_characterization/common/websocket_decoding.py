"""Decoding of WebSocket messages into events that hold records."""

from __future__ import annotations

import base64
import binascii
import re
from dataclasses import dataclass

from abexa_characterization.common.body_decoding import (
    RecordGroup,
    decode_body,
    json_parts,
    records_from_json,
)
from abexa_characterization.common.har_reading import HarEntry, WebSocketFrame
from abexa_characterization.common.json_access import as_dict, as_list
from abexa_characterization.common.path_placeholders import normalize_path

_SOCKET_IO_MESSAGE = re.compile(r"^4([23])(?:/[^,]*,)?\d*(.*)$", re.DOTALL)
_EVENT_KEYS = (
    "target",
    "event",
    "evento",
    "type",
    "tipo",
    "tipomensaje",
    "messagetype",
    "action",
    "accion",
)
_RECORD_SEPARATOR = "\x1e"
_TEXT_OPCODE = 1
_BINARY_OPCODE = 2
_SOCKET_IO_EVENT = "2"
_MQTT_CONNECT = 1
_MQTT_PUBLISH = 3
_MQTT_SUBSCRIBE = 8
_MQTT_VERSION_5 = 5
_MQTT_DEFAULT_LEVEL = 4
_MQTT_CREDENTIAL_FLAGS = 0xC0
_MAX_LENGTH_BYTES = 4
_MAX_CHANNEL_VALUE = 40


@dataclass(frozen=True)
class WebSocketEvent:
    """A decoded message of a WebSocket connection."""

    channel: str
    direction: str
    body_format: str
    groups: tuple[RecordGroup, ...]
    frame: WebSocketFrame


@dataclass(frozen=True)
class MqttPacket:
    """An MQTT control packet carried by a binary WebSocket message."""

    packet_type: int
    flags: int
    body: bytes


def decode_connection(entry: HarEntry) -> list[WebSocketEvent]:
    """Decode every message of a WebSocket connection."""
    is_socket_io = "socket.io" in entry.path or any(
        item.name == "EIO" for item in entry.query
    )
    events: list[WebSocketEvent] = []
    mqtt_level = _MQTT_DEFAULT_LEVEL

    for frame in entry.frames:
        if frame.opcode == _BINARY_OPCODE:
            mqtt_level = _decode_mqtt(frame, mqtt_level, events)
        elif frame.opcode == _TEXT_OPCODE and is_socket_io:
            events.extend(_decode_socket_io(frame))
        elif frame.opcode == _TEXT_OPCODE:
            events.extend(_decode_text(frame))

    return events


def mqtt_packets(data: str) -> list[MqttPacket]:
    """Split the base64 data of a binary message into MQTT packets."""

    try:
        raw_bytes = base64.b64decode(data)
    except (binascii.Error, ValueError):
        return []

    packets: list[MqttPacket] = []
    position = 0

    while position < len(raw_bytes):
        header = raw_bytes[position]
        length, position = _variable_integer(raw_bytes, position + 1)

        if length < 0 or position + length > len(raw_bytes):
            break

        packets.append(
            MqttPacket(
                header >> 4, header & 0x0F, raw_bytes[position : position + length]
            )
        )
        position += length

    return packets


def mqtt_connect_has_credentials(data: str) -> bool:
    """Tell whether a binary message opens an MQTT session with credentials."""
    return any(
        packet.packet_type == _MQTT_CONNECT
        and _connect_flags(packet.body) & _MQTT_CREDENTIAL_FLAGS
        for packet in mqtt_packets(data)
    )


def _decode_socket_io(frame: WebSocketFrame) -> list[WebSocketEvent]:
    message = _SOCKET_IO_MESSAGE.match(frame.data)

    if message is None:
        return []

    parts = json_parts(message.group(2).strip())
    arguments = as_list(parts[0]) if parts else None

    if not arguments:
        return []

    first = arguments[0]

    if message.group(1) == _SOCKET_IO_EVENT and isinstance(first, str):
        channel = f"event {first}"
        payload = arguments[1:]
    else:
        channel = "acknowledgement"
        payload = arguments

    return [
        WebSocketEvent(
            channel, frame.direction, "socket.io", records_from_json(payload), frame
        )
    ]


def _decode_text(frame: WebSocketFrame) -> list[WebSocketEvent]:
    events: list[WebSocketEvent] = []

    for message in frame.data.split(_RECORD_SEPARATOR):
        if not message.strip():
            continue

        decoded = decode_body(message, "")
        events.append(
            WebSocketEvent(
                _channel_of(message),
                frame.direction,
                decoded.body_format,
                decoded.groups,
                frame,
            )
        )

    return events


def _channel_of(message: str) -> str:
    parts = json_parts(message.strip())
    mapping = as_dict(parts[0]) if parts else None

    if mapping is None:
        return "message"

    lowered = {key.lower(): value for key, value in mapping.items()}

    for key in _EVENT_KEYS:
        value = lowered.get(key)

        if isinstance(value, str | int) and not isinstance(value, bool):
            return f"message {key}={str(value)[:_MAX_CHANNEL_VALUE]}"

    return "message"


def _decode_mqtt(
    frame: WebSocketFrame, level: int, events: list[WebSocketEvent]
) -> int:
    for packet in mqtt_packets(frame.data):
        if packet.packet_type == _MQTT_CONNECT:
            level = _protocol_level(packet.body, level)
        elif packet.packet_type == _MQTT_SUBSCRIBE:
            events.extend(
                WebSocketEvent(
                    f"subscribe topic {normalize_path(topic)}",
                    frame.direction,
                    "mqtt",
                    (),
                    frame,
                )
                for topic in _subscribed_topics(packet.body, level)
            )
        elif packet.packet_type == _MQTT_PUBLISH:
            topic, payload = _published_message(packet, level)
            decoded = decode_body(payload.decode("utf-8", "replace"), "")
            events.append(
                WebSocketEvent(
                    f"publish topic {normalize_path(topic)}",
                    frame.direction,
                    "mqtt",
                    decoded.groups,
                    frame,
                )
            )

    return level


def _variable_integer(data: bytes, position: int) -> tuple[int, int]:
    value = 0
    multiplier = 1
    read_bytes = 0

    while read_bytes < _MAX_LENGTH_BYTES and position < len(data):
        byte = data[position]
        position += 1
        read_bytes += 1
        value += (byte & 0x7F) * multiplier

        if byte < 0x80:
            return value, position

        multiplier *= 128

    return -1, position


def _read_string(data: bytes, position: int) -> str:
    start = position + 2
    return data[start : _string_end(data, position)].decode("utf-8", "replace")


def _string_end(data: bytes, position: int) -> int:
    return position + 2 + int.from_bytes(data[position : position + 2], "big")


def _protocol_level(body: bytes, default: int) -> int:
    level_position = _string_end(body, 0)
    return body[level_position] if level_position < len(body) else default


def _connect_flags(body: bytes) -> int:
    flags_position = _string_end(body, 0) + 1
    return body[flags_position] if flags_position < len(body) else 0


def _skip_properties(data: bytes, position: int, level: int) -> int:
    if level < _MQTT_VERSION_5:
        return position

    length, position = _variable_integer(data, position)
    return position + max(length, 0)


def _subscribed_topics(body: bytes, level: int) -> list[str]:
    position = _skip_properties(body, 2, level)
    topics: list[str] = []

    while position + 2 <= len(body):
        topics.append(_read_string(body, position))
        position = _string_end(body, position) + 1

    return topics


def _published_message(packet: MqttPacket, level: int) -> tuple[str, bytes]:
    topic = _read_string(packet.body, 0)
    position = _string_end(packet.body, 0)

    if (packet.flags >> 1) & 0x03:
        position += 2

    position = _skip_properties(packet.body, position, level)
    return topic, packet.body[position:]
