# Copyright (c) 2026 yannik2480, MIT License
"""Error taxonomy for device communication and the classifier that maps responses to it."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.codes import sub_status_of


class Unreachable(HikvisionError):
    """No TCP/TLS connection or no answer in time."""

    translation_key = "unreachable"


class NameNotResolved(Unreachable):
    """Host name could not be resolved."""

    translation_key = "name_not_resolved"


class TlsUntrusted(Unreachable):
    """TLS handshake failed because the certificate is not trusted."""

    translation_key = "tls_untrusted"


class SdkPortOnly(Unreachable):
    """Nothing answers over HTTP, but port 8000 does: connect with ``sdk=True``.

    The kits of two wires are so, and a device whose web server was turned off.
    """

    translation_key = "sdk_port_only"


class AuthHiccup(Unreachable):
    """A request was refused although these credentials worked before; tried again later."""


class NotIsapi(HikvisionError):
    """Something answered, but it is not an ISAPI device."""

    translation_key = "not_isapi"


class InsecureAuth(HikvisionError):
    """The device asks for an authentication that would expose the password.

    Basic over plain HTTP sends the password readable to everyone on the path, and a
    link that already proved digest never falls back to a weaker scheme.
    """

    translation_key = "insecure_auth"


class BadCredentials(HikvisionError):
    """The device rejected the credentials after a fresh challenge.

    ``retries_left`` is how many failed logins the device still allows before it locks the
    account, when it says.
    """

    translation_key = "bad_credentials"

    def __init__(self, message: str = "", retries_left: int | None = None) -> None:
        super().__init__(message)
        self.retries_left = retries_left


class LockedOut(HikvisionError):
    """The device locked the account or our IP address.

    ``retry_after`` is how many seconds the device says the lock holds, when it says.
    """

    translation_key = "locked_out"

    def __init__(self, message: str = "", retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class Forbidden(HikvisionError):
    """The account lacks a privilege for this resource."""

    translation_key = "forbidden"


class Unsupported(HikvisionError):
    """The resource does not exist on this device or firmware."""

    translation_key = "unsupported"


class Unavailable(Unsupported):
    """The device answered that the service is unavailable (HTTP 503), and nothing more.

    Devices say so both when they are busy for a moment and of a resource they never serve (a
    recorder, of where it posts its events). It is an :class:`Unsupported` for whoever asks for
    what a device may lack, but not remembered as one: the same request may work later.
    """


class DeviceRejected(HikvisionError):
    """The device understood the request but refused it (bad parameters, busy, conflict).

    ``status`` is the HTTP status; ``status_code``, ``sub_status`` and ``error_code`` are what
    the device's ``ResponseStatus`` said (``statusCode`` 3 is "Device Error", ``subStatusCode``
    its detail, ``errorCode`` the number of that detail), when it said. ``retryable`` is True
    when the device said it is busy (``deviceBusy``, ``serviceUnavailable``, ``upgrading``,
    ``noMemory``): the same request may work later.
    """

    translation_key = "device_rejected"

    def __init__(
        self,
        message: str,
        status: int,
        sub_status: str | None = None,
        *,
        status_code: int | None = None,
        error_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.status = status
        self.sub_status = sub_status
        self.status_code = status_code
        self.error_code = error_code
        detail = sub_status or sub_status_of(error_code) or ""
        self.retryable = detail.lower() in _BUSY_SUB


def may_work_later(err: HikvisionError) -> bool:
    """Whether the device refused a request for being busy, or may have (:class:`Unavailable`)."""
    return isinstance(err, Unavailable) or (isinstance(err, DeviceRejected) and err.retryable)


def detail(err: BaseException) -> str:
    """Kind of an error with what the device said, for debug logs."""
    if isinstance(err, DeviceRejected):
        said = " ".join(part for part in (str(err), err.sub_status) if part and part != f"HTTP {err.status}")
        return f"{type(err).__name__} (HTTP {err.status}{': ' + said if said else ''})"
    return f"{type(err).__name__} ({err})" if str(err) else type(err).__name__


@dataclass(frozen=True, slots=True)
class DeviceStatus:
    """The device's own status block contained in error responses."""

    status_code: int | None = None
    """``statusCode``: 0 and 1 are OK, 7 a change applied after a reboot, others a failure (3 "Device Error")."""
    status_string: str | None = None
    """``statusString``, the name of the status code (``OK``, ``Device Error``, ``Invalid Content``…)."""
    sub_status: str | None = None
    """``subStatusCode``, the detail as the device wrote it (``notSupport``, ``lowPrivilege``, ``userLocked``…)."""
    error_message: str | None = None
    """``errorMsg``, a free text some firmwares add."""
    lock_state: str | None = None
    """``lockStatus``: ``lock`` or ``locked`` when the account or the address is locked, else ``unlock``."""
    unlock_seconds: int | None = None
    """Seconds until a lock lifts (``unlockTime`` or ``resLockTime``)."""
    retries_left: int | None = None
    """Failed logins the device still allows before it locks the account (``retryLoginTime`` or ``retryTimes``)."""
    error_code: int | None = None
    """``errorCode``, the number of the sub status (``0x40000001`` is ``notSupport``,
    :data:`aiohikvision.isapi.wire.codes.ERROR_CODES`); firmwares write it in decimal or hex."""


# The statusCode of a ResponseStatus that mean success: 0 and 1 are OK (devices answer
# both), and 7 ("Reboot Required") says the change was applied and takes effect
# after a reboot.
_SUCCESS_CODES = frozenset({0, 1, 7})
# Each lock field under its names: the login check (userCheck) and a
# ResponseStatus name them differently.
_RETRIES_LEFT = ("retryLoginTime", "retryTimes")
_UNLOCK_SECONDS = ("unlockTime", "resLockTime")
_TAG = r"<(?:\w+:)?{name}\b[^>]*>([^<]*)<"
_UNSUPPORTED_SUB = {"notsupport", "invalidoperation", "notsupported", "methodnotallowed"}
_PRIVILEGE_SUB = {"lowprivilege", "nopermission", "privilegeerror", "permissiondenied"}
_LOCK_SUB = {"userlocked", "iplocked", "userlock", "locked"}
# The sub statuses that say the device is busy, not that the request is wrong (statusCode 2,
# "Device Busy", and noMemory).
_BUSY_SUB = {"devicebusy", "serviceunavailable", "upgrading", "nomemory"}


_REFUSED_NOW_SUB = "invalidoperation"
"""The sub status of a write refused for the state the device is in, not for lacking what it writes:
a door station told to hang up while in no call (Hikvision-Addons #141, a DS-KV6113)."""


def refused_now(method: str, fault: HikvisionError) -> bool:
    """Whether a write was refused for the state the device is in now (``invalidOperation``).

    It stays an :class:`Unsupported`, as devices also write it of what they lack, but its path is not
    taken for one the device lacks: an optional read of it is still asked.
    """
    return method != "GET" and isinstance(fault, Unsupported) and str(fault).lower() == _REFUSED_NOW_SUB


def _xml_value(text: str, name: str) -> str | None:
    """The text of the first element of that name, any namespace prefix; found by pattern, not parsed.

    Error bodies are read even when they are not well-formed XML (an HTML page, a truncated answer).
    """
    match = re.search(_TAG.format(name=name), text, flags=re.IGNORECASE)
    return match.group(1).strip() if match else None


def _first_xml(text: str, names: tuple[str, ...]) -> str | None:
    """The value of the first of these elements the body has."""
    return next((value for name in names if (value := _xml_value(text, name)) is not None), None)


def _as_int(value: str | int | None) -> int | None:
    if value is None or value == "":
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_code(value: str | int | None) -> int | None:
    """An ``errorCode``: a number, or its text in decimal or hex (``0x40000001``)."""
    if isinstance(value, str):
        try:
            return int(value.strip(), 0)
        except ValueError:
            return None
    return _as_int(value)


def read_status(body: str) -> DeviceStatus:
    """Extract the device status block from an XML or JSON body (tolerant, never raises)."""
    stripped = body.lstrip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
        except ValueError:
            data = {}
        # Valid JSON that starts with "{" is an object: data is a dict either way
        return DeviceStatus(
            status_code=_as_int(data.get("statusCode")),
            status_string=data.get("statusString"),
            sub_status=data.get("subStatusCode"),
            error_message=data.get("errorMsg"),
            lock_state=data.get("lockStatus"),
            unlock_seconds=_as_int(next((data[k] for k in _UNLOCK_SECONDS if k in data), None)),
            retries_left=_as_int(next((data[k] for k in _RETRIES_LEFT if k in data), None)),
            error_code=_as_code(data.get("errorCode")),
        )
    return DeviceStatus(
        status_code=_as_int(_xml_value(body, "statusCode")),
        status_string=_xml_value(body, "statusString"),
        sub_status=_xml_value(body, "subStatusCode"),
        error_message=_xml_value(body, "errorMsg"),
        lock_state=_xml_value(body, "lockStatus"),
        unlock_seconds=_as_int(_first_xml(body, _UNLOCK_SECONDS)),
        retries_left=_as_int(_first_xml(body, _RETRIES_LEFT)),
        error_code=_as_code(_xml_value(body, "errorCode")),
    )


def says_failure(status: DeviceStatus) -> bool:
    """Return True when a status block reports a failure, for an answer that came without its HTTP status.

    A code alone is not enough: other documents have a ``statusCode`` too.
    """
    return status.status_code not in (None, *_SUCCESS_CODES) and bool(
        status.sub_status or status.status_string
    )


def is_lock(status: DeviceStatus) -> bool:
    """Return True when the status block reports a locked account or address."""
    if status.lock_state and status.lock_state.lower() in {"lock", "locked"}:
        return True
    if status.sub_status and status.sub_status.lower() in _LOCK_SUB:
        return True
    return status.retries_left == 0 and status.unlock_seconds not in (None, 0)


def classify(http_status: int, body: str) -> HikvisionError | None:
    """Map a non-success response (other than 401) to a fault, or None for success."""
    if 200 <= http_status < 300:
        status = read_status(body) if body else DeviceStatus()
        # Some firmwares answer 200 with an embedded failure; "reboot required" is no failure.
        if status.status_code not in (None, *_SUCCESS_CODES) and status.sub_status:
            return _from_sub_status(http_status, status)
        return None
    status = read_status(body)
    if http_status == 404:
        return Unsupported(f"HTTP 404 {status.sub_status or ''}".strip())
    if http_status == 405:
        return Unsupported("HTTP 405")
    return _from_sub_status(http_status, status)


def _from_sub_status(http_status: int, status: DeviceStatus) -> HikvisionError:
    """The fault a refusal stands for: its ``subStatusCode`` first, then its HTTP status."""
    sub = (status.sub_status or "").lower()
    if is_lock(status):
        return LockedOut(sub or "locked", status.unlock_seconds)
    if sub in _UNSUPPORTED_SUB:
        return Unsupported(status.sub_status or "notSupport")
    if sub in _PRIVILEGE_SUB:
        return Forbidden(status.sub_status or "lowPrivilege")
    if http_status == 403 and not sub:
        return Forbidden("HTTP 403")
    if http_status == 503 and sub in {"serviceunavailable", ""}:
        return Unavailable("serviceUnavailable")
    if http_status == 501 and not sub:
        # "Not implemented" with nothing more: the firmware has no such resource
        return Unsupported("HTTP 501")
    message = status.error_message or status.status_string or f"HTTP {http_status}"
    return DeviceRejected(
        message, http_status, status.sub_status, status_code=status.status_code, error_code=status.error_code
    )
