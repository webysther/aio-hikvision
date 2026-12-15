"""The documents of a station of a building's intercom (``/ISAPI/VideoIntercom/``) as models.

Some are XML and some JSON, without a rule; an address not set is written ``0.0.0.0``, ``::``, a
room not set 0: none of them is taken for a value.
"""

from __future__ import annotations

import ipaddress
import json
import re
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.xmlview import XmlError
from aiohikvision.isapi.wire.xmlview import parse as parse_xml
from aiohikvision.models.intercom import (
    CallButton,
    CloudCalls,
    FieldLimits,
    LiftControl,
    LinkedStation,
    Nametag,
    PhoneEntry,
    PrivateSip,
    StationKind,
    StationLinks,
    StationNumber,
    Voice,
)
from aiohikvision.models.plans import ButtonPlanMode
from aiohikvision.parsers._json import flag, integer, text

if TYPE_CHECKING:
    from collections.abc import Iterator

    from aiohikvision.isapi.wire.xmlview import XmlNode

LINK_ELEMENTS: Final = {
    LinkedStation.MAIN_DOOR_STATION: "MainOutdoorAddress",
    LinkedStation.INDOOR_STATION: "MainRoomAddress",
    LinkedStation.MASTER_STATION: "ManageAddress",
    LinkedStation.SIP_SERVER: "SIPServerAddress",
    LinkedStation.CENTER: "CenterAddress",
}
"""The element of ``relatedDeviceAddress`` that holds the address of each device."""
SIP_UNITS: Final = {
    "outdoor": LinkedStation.MAIN_DOOR_STATION,
    "indoor": LinkedStation.INDOOR_STATION,
    "manage": LinkedStation.MASTER_STATION,
    "sip": LinkedStation.SIP_SERVER,
}
"""The device each ``unitType`` of ``deviceCommunication`` stands for."""
CLOUD_CALLS: Final = {0: CloudCalls.DEFAULT, 1: CloudCalls.TEAM, 2: CloudCalls.PERSONAL}
"""The service each ``callEZVIZType`` stands for."""
NO_IPV4: Final = "0.0.0.0"  # noqa: S104  # an address not set, nothing listens on it
NO_IPV6: Final = "::"
_HOST_NAME: Final = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?")


def root(document: object, name: str) -> dict[str, Any] | None:
    """Return the object a JSON document holds under its root; None when it holds none."""
    body = document.get(name) if isinstance(document, dict) else None
    return body if isinstance(body, dict) else None


def objects(value: object) -> list[dict[str, Any]]:
    """Return the objects of a JSON list; none when it is no list."""
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []


# ---------------------------------------------------------------- what a field takes


def parse_limits(document: str) -> dict[str, FieldLimits]:
    """Return what a device takes in each field, from any capability document, XML or JSON.

    A field is named by its path under the root (``callNumber``, ``ServerAddressList/id``); one
    the document says nothing about is left out. Empty for what is no document.
    """
    try:
        if document.lstrip().startswith("<"):
            found = _xml_limits(parse_xml(document), "")
        else:
            body = json.JSONDecoder().raw_decode(document.lstrip())[0]
            found = (
                limits
                for value in (body.values() if isinstance(body, dict) else ())
                for limits in _json_limits(value, "")
            )
        return dict(found)
    except (ValueError, XmlError):
        return {}


def _xml_limits(node: XmlNode, path: str) -> Iterator[tuple[str, FieldLimits]]:
    for child in node.children():
        here = f"{path}{child.name}"
        limits = FieldLimits(
            integer(child.attrs.get("min")), integer(child.attrs.get("max")), tuple(child.options(""))
        )
        if limits != FieldLimits():
            yield here, limits
        yield from _xml_limits(child, f"{here}/")


def _json_limits(value: object, path: str) -> Iterator[tuple[str, FieldLimits]]:
    if not isinstance(value, dict):
        return
    options = value.get("@opt")
    listed = options if isinstance(options, list) else (text(options) or "").split(",")
    limits = FieldLimits(
        integer(value.get("@min")),
        integer(value.get("@max", value.get("maxSize"))),
        tuple(option for each in listed if (option := _option(each))),
    )
    if path and limits != FieldLimits():
        yield path.rstrip("/"), limits
    for name, member in value.items():
        yield from _json_limits(member, f"{path}{name}/")


def _option(value: object) -> str | None:
    """Return an option as text, a flag as ``true`` or ``false``."""
    return str(value).lower() if isinstance(value, bool) else text(value)


# ---------------------------------------------------------------- the station


def parse_number(document: XmlNode | None) -> StationNumber | None:
    """Return the place of a station in the building; None without a document."""
    if document is None:
        return None
    kind = document.text("unitType")
    return StationNumber(
        kind=next((known for known in StationKind if known.value == kind), None),
        community=document.text("communityNumber"),
        period=document.numeric("periodNumber"),
        building=document.numeric("buildingNumber"),
        unit=document.numeric("unitNumber"),
        floor=document.numeric("floorNumber"),
        room=document.numeric("roomNumber"),
        index=document.numeric("deviceIndex"),
    )


def address_fields(address: str | None) -> dict[str, str]:
    """Return the members that hold an address, whose kind follows from it; None stands for none.

    Raise ``ValueError`` for what is neither an IP address nor a host name.
    """
    if address is None:
        return {"addressingFormatType": "ipaddress", "ipAddress": NO_IPV4}
    try:
        version = ipaddress.ip_address(address).version
    except ValueError:
        if _HOST_NAME.fullmatch(address) is None:
            msg = "neither an IP address nor a host name"
            raise ValueError(msg) from None
        return {"addressingFormatType": "hostname", "hostName": address}
    name = "ipAddress" if version == 4 else "ipv6Address"  # noqa: PLR2004  # the version of IP
    return {"addressingFormatType": "ipaddress", name: address}


def address_of(kind: object, host: object, ipv4: object, ipv6: object) -> str | None:
    """Return the address a device holds in one of three members; None when it is not set."""
    if (text(kind) or "").lower() == "hostname":
        return text(host)
    return next(
        (found for value in (ipv4, ipv6) if (found := text(value)) not in (None, NO_IPV4, NO_IPV6)), None
    )


def parse_links(document: XmlNode | None) -> StationLinks | None:
    """Return the devices a station is linked to; None without a document."""
    if document is None:
        return None
    held = {
        station: node
        for station, element in LINK_ELEMENTS.items()
        if (node := document.first(element)) is not None
    }
    found = {
        station: address_of(
            node.text("addressingFormatType"),
            node.text("hostName"),
            node.text("ipAddress"),
            node.text("ipv6Address"),
        )
        for station, node in held.items()
    }
    return StationLinks(
        {station: address for station, address in found.items() if address is not None},
        tuple(held),
        document.numeric("centerPort") or None,
    )


def parse_private_sip(document: object) -> PrivateSip | None:
    """Return how a station registers with the others; None when the document does not say."""
    body = root(document, "DeviceCommunication")
    if body is None:
        return None
    found = {
        station: address_of(
            entry.get("addressingFormatType"),
            entry.get("hostName"),
            entry.get("ipAddress"),
            entry.get("ipv6Address"),
        )
        for entry in objects(body.get("ServerAddressList"))
        if (station := SIP_UNITS.get(text(entry.get("unitType")) or "")) is not None
    }
    return PrivateSip(
        text(body.get("regNumber")),
        integer(body.get("localPort")) or None,
        {station: address for station, address in found.items() if address is not None},
        tuple(found),
        flag(body.get("isPasswordConfigured")),
    )


def parse_locks(document: XmlNode | None) -> dict[int, bool] | None:
    """Return whether each lock is online, by its number; None without a document."""
    if document is None:
        return None
    nodes = [
        (node.numeric("lockID"), node.text("lockStatus")) for node in document.all("lockStatusList/node")
    ]
    return {lock: status.lower() == "online" for lock, status in nodes if lock is not None and status}


def parse_voice(document: object) -> Voice | None:
    """Return whether a station listens and speaks; None when the document does not say."""
    body = root(document, "Voice")
    if body is None:
        return None
    return Voice(flag(body.get("enableSpeechRecognition")), flag(body.get("enableVoiceBroadcast")))


# ---------------------------------------------------------------- call buttons


def parse_button(node: XmlNode | None) -> CallButton | None:
    """Return a call button; None for a document without its id."""
    number = node.numeric("id") if node is not None else None
    if node is None or number is None:
        return None
    mode = node.text("callMethod")
    return CallButton(
        id=number,
        mode=next((known for known in ButtonPlanMode if known.value == mode), None),
        number=node.numeric("callNumber") or None,
        label=node.text("customInfo"),
        calls_center=node.flag("enableCallCenter"),
        template=node.numeric("templateNo"),
        sub_module=node.numeric("moduleId"),
    )


def parse_buttons(document: XmlNode | None) -> tuple[CallButton, ...]:
    """Return the call buttons of a list, in its order."""
    nodes = document.all("KeyCfg") if document is not None else []
    return tuple(button for node in nodes if (button := parse_button(node)) is not None)


def parse_nametags(document: object) -> tuple[Nametag, ...] | None:
    """Return what each button of a nametag module calls; None when the document does not say."""
    body = root(document, "CallCfg")
    if body is None:
        return None
    return tuple(
        Nametag(button, integer(entry.get("roomNumber")) or None)
        for entry in objects(body.get("KeyBindings"))
        if (button := integer(entry.get("buttonNumber"))) is not None
    )


# ---------------------------------------------------------------- phone book and lifts


def parse_phones(body: dict[str, Any]) -> tuple[PhoneEntry, ...]:
    """Return the entries of a page of the phone book."""
    return tuple(
        PhoneEntry(
            id=number,
            room=text(entry.get("roomNo")) or "",
            numbers=tuple(
                phone
                for item in objects(entry.get("phoneNumbers", entry.get("PhoneNumbers")))
                if (phone := text(item.get("phoneNumber"))) is not None
            ),
            period=integer(entry.get("periodNumber")),
            building=integer(entry.get("buildingNumber")),
            unit=integer(entry.get("unitNumber")),
        )
        for entry in objects(body.get("PhoneNumberRecords"))
        if (number := text(entry.get("id"))) is not None
    )


def parse_lift(document: object) -> LiftControl | None:
    """Return how a door station reaches a lift controller; None when the document does not say."""
    body = root(document, "ElevatorControlCfg")
    if body is None:
        return None
    server = root(body, "ServerAddress") or {}
    return LiftControl(
        enabled=flag(body.get("enable")),
        model=text(body.get("deviceType")),
        address=address_of(
            server.get("addressingFormatType"), server.get("hostName"), server.get("ipAddress"), None
        ),
        port=integer(body.get("serverPort")) or None,
        basements=integer(body.get("numOfNegFloors")),
    )
