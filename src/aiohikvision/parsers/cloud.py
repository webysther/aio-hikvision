"""What Hikvision's cloud answers about an account, read: of Hik-Connect for Teams, and of the app."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.calls import CallStatus
from aiohikvision.models.cloud import (
    AreaMode,
    CloudArea,
    CloudCaller,
    CloudCamera,
    CloudDevice,
    CloudMessage,
    CloudMessageKind,
    CloudTalkMode,
    HikConnectDevice,
)
from aiohikvision.parsers._json import flag, integer, text

if TYPE_CHECKING:
    from collections.abc import Mapping

ONLINE: Final = 1
"""The ``onlineStatus``, and the ``globalStatus`` of the app, of a device the cloud reaches."""

_TALK: Final = "2"
"""``supportExt`` numbers what a device has: this one is how it talks."""
_ISAPI: Final = "145"
"""Whether the app asks it by ISAPI."""
_RELAYS: Final = "501"
"""How many relays it has."""
_INTERCOM: Final = "VIS"
"""The ``deviceSubCategory`` of door and indoor stations."""
_NO_ADDRESS: Final = "0.0.0.0"  # noqa: S104  # what the cloud writes for none
_MILLISECONDS: Final = 1000


def parse_devices(page: Mapping[str, object]) -> tuple[CloudDevice, ...]:
    """Return the devices of a page of the list, but any without an id: nothing can be asked of it."""
    return tuple(device for entry in entries(page.get("device")) if (device := _device(entry)) is not None)


def _device(entry: Mapping[str, object]) -> CloudDevice | None:
    """Read a device of the list."""
    device_id = text(entry.get("id"))
    if device_id is None:
        return None
    status = integer(entry.get("onlineStatus"))
    return CloudDevice(
        id=device_id,
        serial=text(entry.get("serialNo")),
        name=text(entry.get("name")),
        category=text(entry.get("category")),
        model=text(entry.get("type")),
        version=text(entry.get("version")),
        online=None if status is None else status == ONLINE,
    )


# ---------------------------------------------------------------- the app


def entries(listed: object) -> list[dict[str, Any]]:
    """Return the objects of a list, and none for what is no list."""
    return [entry for entry in listed if isinstance(entry, dict)] if isinstance(listed, list) else []


def block(document: object, name: str) -> dict[str, Any]:
    """Return an object of a document; empty when it has none."""
    found = document.get(name) if isinstance(document, dict) else None
    return found if isinstance(found, dict) else {}


def unpacked(value: object) -> dict[str, Any]:
    """Return the object written as text inside another document; empty for anything else."""
    try:
        found = json.loads(value) if isinstance(value, str) else None
    except ValueError:
        return {}
    return found if isinstance(found, dict) else {}


def parse_app_devices(page: Mapping[str, object]) -> tuple[HikConnectDevice, ...]:
    """Return the devices of a page of the app's list; one without its serial number is left out."""
    return tuple(
        _app_device(serial, entry, page)
        for entry in entries(page.get("deviceInfos"))
        if (serial := text(entry.get("deviceSerial"))) is not None
    )


def _app_device(serial: str, entry: Mapping[str, object], page: Mapping[str, object]) -> HikConnectDevice:
    """Read a device of the app's list, from what each part of the page says of it."""
    connection = block(page.get("connectionInfos"), serial)
    status = block(page.get("statusInfos"), serial)
    wifi = block(page.get("wifiInfos"), serial)
    supports = unpacked(entry.get("supportExt"))
    state = integer(status.get("globalStatus"))
    online = None if state is None else state == ONLINE
    return HikConnectDevice(
        id=text(entry.get("fullSerial")) or serial,
        serial=serial,
        name=text(entry.get("name")),
        category=text(entry.get("deviceSubCategory")) or text(entry.get("deviceCategory")),
        model=text(entry.get("deviceType")),
        version=text(entry.get("version")),
        online=online,
        local_address=(_address(connection.get("localIp")) or _address(wifi.get("address")))
        if online
        else None,
        public_address=_address(connection.get("netIp")) if online else None,
        wifi_signal=integer(wifi.get("signal")) if online else None,
        update_available=flag(status.get("upgradeAvailable")),
        encrypted=flag(status.get("isEncrypt")),
        talk=CloudTalkMode.from_code(integer(supports.get(_TALK)) or 0),
        locks=_locks(block(status, "optionals").get("lockNum")),
        relays=integer(supports.get(_RELAYS)) or 0,
        answers_isapi=integer(supports.get(_ISAPI)) == 1,
        intercom=entry.get("deviceSubCategory") == _INTERCOM,
    )


def _address(value: object) -> str | None:
    """Return an address; None for the one that says there is none."""
    written = text(value)
    return None if written == _NO_ADDRESS else written


def _locks(written: object) -> dict[int, int]:
    """Return how many locks each channel has, from ``{"1": 1, "2": 0}``."""
    return {
        channel: count
        for key, value in unpacked(written).items()
        if (channel := integer(key)) is not None and (count := integer(value)) is not None
    }


def parse_cameras(document: Mapping[str, object]) -> tuple[CloudCamera, ...]:
    """Return the cameras of a device, but any without an id or a channel."""
    return tuple(
        CloudCamera(
            id=camera_id,
            channel=channel,
            name=text(entry.get("cameraName")),
            online=flag(block(entry, "deviceChannelInfo").get("signalStatus")),
            shown=flag(entry.get("isShow")),
        )
        for entry in entries(document.get("cameraInfos"))
        if (camera_id := text(entry.get("cameraId"))) is not None
        and (channel := integer(entry.get("channelNo"))) is not None
    )


CALL_STATES: Final[dict[str, CallStatus]] = {
    "1": CallStatus.IDLE,
    "2": CallStatus.RINGING,
    "3": CallStatus.ON_CALL,
    "idle": CallStatus.IDLE,
    "ring": CallStatus.RINGING,
    "onCall": CallStatus.ON_CALL,
}
"""A call's state as the cloud numbers it (``callStatus``) and as a device writes it (``status``)."""
_STATUS_IS_THE_CALLERS: Final = 1
"""The ``verFlag`` of an answer whose state is the one its ``callerInfo`` has."""


def parse_call(document: Mapping[str, object]) -> tuple[CallStatus | None, CloudCaller]:
    """Return where the call of an intercom stands, and who rings; None for a state unknown."""
    caller = block(document, "callerInfo")
    written = text(caller.get("status")) if document.get("verFlag") == _STATUS_IS_THE_CALLERS else None
    return CALL_STATES.get(written or text(document.get("callStatus")) or ""), parse_caller(caller)


def parse_caller(caller: Mapping[str, object]) -> CloudCaller:
    """Return who rings."""
    return CloudCaller(
        building=integer(caller.get("buildingNo")),
        floor=integer(caller.get("floorNo")),
        zone=integer(caller.get("zoneNo")),
        unit=integer(caller.get("unitNo")),
        number=integer(caller.get("devNo")),
        kind=integer(caller.get("devType")),
        locks=integer(caller.get("lockNum")),
    )


def parse_area(entry: Mapping[str, object]) -> CloudArea | None:
    """Return an alarm area; None without its id."""
    area_id = integer(entry.get("groupId"))
    if area_id is None:
        return None
    mode = integer(entry.get("mode"))
    return CloudArea(
        id=area_id,
        name=text(entry.get("groupName")),
        mode=None if mode is None else AreaMode.from_code(mode),
        kind=integer(entry.get("groupType")),
        created=_moment(entry.get("createTime")),
        modified=_moment(entry.get("modifyTime")),
    )


def _moment(value: object) -> datetime | None:
    """Return a time written in milliseconds."""
    written = integer(value)
    try:
        return None if written is None else datetime.fromtimestamp(written / _MILLISECONDS, UTC)
    except (OverflowError, OSError, ValueError):
        return None


# ------------------------------------------------------------ its messages

_CALL_EVENTS: Final[dict[str, CallStatus]] = {
    "3": CallStatus.RINGING,
    "4": CallStatus.IDLE,
    "20": CallStatus.IDLE,
    "21": CallStatus.ON_CALL,
    "100": CallStatus.ON_CALL,
}
"""What happened to a call, in a message of type 3."""
_PEEPHOLE_STATES: Final[dict[str, CallStatus]] = {
    "1": CallStatus.RINGING,
    "2": CallStatus.ON_CALL,
    "3": CallStatus.IDLE,
}
"""Where a call stands, in a message of type 14."""


def parse_message(message: Mapping[str, object]) -> CloudMessage:
    """Read a message of the app's cloud. What it is about is in ``ext``: fields between commas, or JSON."""
    written = message.get("ext")
    found = _parse_extension(written, message) if isinstance(written, str) else None
    return found or CloudMessage(CloudMessageKind.OTHER, content=message)


def _parse_extension(written: str, message: Mapping[str, object]) -> CloudMessage | None:
    """Read what a message is about; None for what is not known."""
    if written.startswith("{"):
        status = unpacked(written)
        topic = text(status.get("x-type"))
        if topic is None:
            return None
        serial = (text(status.get("deviceSerial")) or "").partition("-")[0]
        return CloudMessage(CloudMessageKind.STATUS, serial or None, topic=topic, content=status)
    match written.split(","):
        case ["1", _, serial, channel, alarm, *_] if integer(alarm) is not None:
            return CloudMessage(
                CloudMessageKind.ALARM,
                serial,
                integer(channel),
                alarm=integer(alarm),
                text=text(message.get("alert")),
                content=message,
            )
        case ["3", event, _, serial, channel, *_] if event in _CALL_EVENTS:
            state = _CALL_EVENTS[event]
        case ["14", _, serial, channel, _, _, event, *_] if event in _PEEPHOLE_STATES:
            state = _PEEPHOLE_STATES[event]
        case ["99", _, "deviceOffline", *rest]:
            gone = text(unpacked(",".join(rest)).get("deviceSerial"))
            return CloudMessage(CloudMessageKind.OFFLINE, gone, content=message) if gone else None
        case _:
            return None
    return CloudMessage(CloudMessageKind.CALL, serial, integer(channel), call=state, content=message)
