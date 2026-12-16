# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""A stand-in for ``hikconnect.redact``: what hides secrets and serial numbers in the log of an application.

Adapted from hikconnect (Tomas Bedrich and its contributors, MIT, 460a719): what it leaves readable is
what the users of an integration already post, so it is the same here. The library hides what it logs
itself in a way of its own (:mod:`aiohikvision.isapi.wire.scrub`).
"""

from __future__ import annotations

import ipaddress
import json
import re
from base64 import b64decode
from typing import Any, Final

SECRET_KEYS: Final = frozenset(
    {
        *("apiKey", "authCode", "confusedEmail", "confusedPhone", "confusedUsername", "customno", "email"),
        *("encryptPwd", "externalIp", "handler", "location", "netIp", "password", "phone"),
        *("refreshSessionId", "rfSessionId", "secretKey", "sessionId", "signId", "userCode", "userId"),
        *("username", "wanIp"),
    }
)
"""The names whose values are hidden, in what the cloud answers and in its messages."""

_LONG_ENOUGH: Final = 8
"""Characters of a value whose last three may be shown: a shorter one is hidden whole."""
_SHORTEST_SERIAL: Final = 4
_SERIAL: Final = re.compile(
    r"(?i)(serial\w*(?:\\*[\"']?\s*[:=]\s*\\*[\"']?|>))(?=[A-Za-z-]*\d)([A-Za-z0-9-]{4,})"
)
"""A serial number in a text, JSON in JSON too. It has a digit: ``<isSupportSerial>true`` is none."""
_SECRET: Final = re.compile(r'(\\*"(?:' + "|".join(sorted(SECRET_KEYS)) + r')\\*"\s*:\s*\\*")([^"\\]*)')
_IPV4: Final = re.compile(r"(?<![\d.])\d{1,3}(?:\.\d{1,3}){3}(?![\d.])")
_LINK: Final = re.compile(r"https?://[^\s,]+")

_SERIAL_AT: Final = {"1": 2, "3": 3, "14": 2}
"""Where the fields of a message have the serial number, by its kind."""
_KIND_WITH_JSON: Final = "99"
_FIELDS_WITH_JSON: Final = 4
_FIELDS_WITH_SERIAL: Final = 5


def mask_serial(serial: object) -> str:
    """Hide a serial number or a secret but its last three characters, which tell two apart."""
    written = str(serial)
    return "***" + written[-3:] if len(written) >= _LONG_ENOUGH else "***"


def mask_serials(text: str) -> str:
    """Hide the serial numbers of a JSON or XML text."""
    return _SERIAL.sub(lambda found: found[1] + mask_serial(found[2]), text)


def redact(value: Any) -> Any:  # noqa: ANN401  # any JSON, given back with its shape
    """Hide the secrets, the serial numbers, the links and the public addresses of a value."""
    serials: set[str] = set()
    _collect_serials(value, serials)
    return _redact(value, serials)


def redact_error(exc: BaseException) -> str:
    """Return the text of an error for a log, or its name when it has none."""
    return _redact_text(str(exc), set()) or type(exc).__name__


def _names_a_serial(key: object) -> bool:
    return isinstance(key, str) and key.lower().endswith("serial")


def _collect_serials(value: object, serials: set[str]) -> None:
    """Find the serial numbers of a document: they are hidden in its texts too."""
    if isinstance(value, dict):
        for key, held in value.items():
            if _names_a_serial(key) and isinstance(held, str) and len(held) >= _SHORTEST_SERIAL:
                serials.add(held)
            _collect_serials(held, serials)
    elif isinstance(value, list):
        for held in value:
            _collect_serials(held, serials)


def _redact(value: Any, serials: set[str]) -> Any:  # noqa: ANN401
    if isinstance(value, dict):
        return {
            _redact_text(key, serials) if isinstance(key, str) else key: _redact_item(key, held, serials)
            for key, held in value.items()
        }
    if isinstance(value, list):
        return [_redact(held, serials) for held in value]
    return _redact_text(value, serials) if isinstance(value, str) else value


def _redact_item(key: object, value: Any, serials: set[str]) -> Any:  # noqa: ANN401
    if key in SECRET_KEYS and value:
        is_address = isinstance(value, str) and _IPV4.fullmatch(value)
        return _mask_address(value) if is_address else mask_serial(value)
    if isinstance(value, str) and value:
        if _names_a_serial(key):
            return mask_serial(value)
        if key == "ext":
            return _redact_extension(value)
    return _redact(value, serials)


def _redact_text(text: str, serials: set[str]) -> str:
    for serial in serials:
        text = text.replace(serial, mask_serial(serial))
    text = _SECRET.sub(lambda found: found[1] + mask_serial(found[2]), mask_serials(text))
    return _LINK.sub("<url>", _IPV4.sub(_mask_public_address, text))


def _mask_public_address(found: re.Match[str]) -> str:
    """Hide an address of the Internet; one of a home network says nothing outside it."""
    try:
        is_public = ipaddress.ip_address(found[0]).is_global
    except ValueError:
        return found[0]
    return _mask_address(found[0]) if is_public else found[0]


def _mask_address(address: str) -> str:
    return "***." + address.rpartition(".")[2]


def _redact_extension(written: str) -> str:
    """Hide what the ``ext`` of a message says: JSON, or fields between commas, some JSON in base64."""
    if written.startswith("{"):
        try:
            return json.dumps(redact(json.loads(written)))
        except ValueError:
            return _redact_text(written, set())
    fields = written.split(",")
    if fields[0] == _KIND_WITH_JSON and len(fields) >= _FIELDS_WITH_JSON:
        return _redact_text(written, set())
    at = _SERIAL_AT.get(fields[0])
    serial = fields[at] if at is not None and len(fields) >= _FIELDS_WITH_SERIAL else ""
    for number, held in enumerate(fields):
        try:
            fields[number] = json.dumps(redact(json.loads(b64decode(held, validate=True))))
        except ValueError:
            if serial:
                fields[number] = held.replace(serial, mask_serial(serial))
    return _redact_text(",".join(fields), set())
