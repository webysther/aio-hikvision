"""What a station is in a building's intercom, and whom it talks to (``/ISAPI/VideoIntercom/``).

A door station has a place in the numbering of a building (:meth:`Station.number`), is linked to
other devices by their addresses (:meth:`Station.links`), and registers with them by Hikvision's
own protocol, a private SIP (:meth:`Station.private_sip`): not its VoIP line, which is
``intercom.read_voip_line()``. The rest is how it works as an intercom: what it speaks, which
Hik-Connect service it calls the phones through, whether it passes its settings on.

A read gives None on a device without the document. A write changes only what it is asked to, and
reads it back: ``Unsupported`` on a device without it, ``VerifyMismatch`` when the device does not
keep it, ``ValueError`` before anything is sent for what no device takes. A password is sent as it
is, as Hikvision documents it, and never logged: prefer HTTPS.

Change these with care: a door station with another number, another protocol or other addresses
may no longer ring the indoor stations it rings now.
"""

from __future__ import annotations

import json
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, escape
from aiohikvision.models.intercom import IntercomProtocol, LinkedStation
from aiohikvision.parsers import intercom as parse
from aiohikvision.parsers._json import flag, integer
from aiohikvision.parsers.ids import seg
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch, patch_and_verify, patch_json_and_verify

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.intercom import (
        CallCamera,
        CloudCalls,
        PrivateSip,
        StationLinks,
        StationNumber,
        Voice,
    )

NUMBER: Final = "/ISAPI/VideoIntercom/deviceId"
LINKS: Final = "/ISAPI/VideoIntercom/relatedDeviceAddress"
PRIVATE_SIP: Final = "/ISAPI/VideoIntercom/deviceCommunication?format=json"
LOCKS: Final = "/ISAPI/VideoIntercom/WorkStatus"
WORK_MODE: Final = "/ISAPI/VideoIntercom/workMode"
PROTOCOL: Final = "/ISAPI/VideoIntercom/IntercomProtocolType"
SECURITY: Final = "/ISAPI/VideoIntercom/securityMode?format=json"
AUTO_SYNC: Final = "/ISAPI/VideoIntercom/Configuration/autoSync?format=json"
CLOUD: Final = "/ISAPI/VideoIntercom/callCfg?format=json"
CAMERA: Final = "/ISAPI/VideoIntercom/streamSwitch?format=json"
VOICE: Final = "/ISAPI/VideoIntercom/Configurations/voice?format=json"
PASSWORD: Final = "/ISAPI/VideoIntercom/passwordAuthentication"  # noqa: S105  # a path
RINGS: Final = "/ISAPI/VideoIntercom/ring"
PASSWORD_LENGTHS: Final = (8, 16)
"""The shortest and longest registration password (a DS-KD8003)."""
HIGHEST_PORT: Final = 65535
_CHECK_DOCUMENT: Final = (
    '<?xml version="1.0" encoding="UTF-8"?>'
    '<PasswordAuthenticationCfg version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
    "<password>{password}</password></PasswordAuthenticationCfg>"
)


def check_port(port: int | None) -> None:
    """Raise ``ValueError`` for a port that is none."""
    if port is not None and not 0 < port <= HIGHEST_PORT:
        msg = f"a port is between 1 and {HIGHEST_PORT}"
        raise ValueError(msg)


class Station:
    """A station of a building's intercom: its number, the devices it is linked to, how it works."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and change it through the link of its device."""
        self.link = link

    async def number(self) -> StationNumber | None:
        """Read where it sits in the numbering of the building."""
        return parse.parse_number(await self.link.read_xml(NUMBER, optional=True))

    @untried
    async def set_number(  # the parts of one number
        self,
        *,
        period: int | None = None,
        building: int | None = None,
        unit: int | None = None,
        floor: int | None = None,
        room: int | None = None,
        index: int | None = None,
        restart: bool = False,
    ) -> None:
        """Change where it sits in the numbering of the building; what is None stays as it is.

        To make a main station (``index`` 0) a sub one, or the other way round, the device
        restarts: that needs ``restart=True``, and is not read back.
        """
        asked = {
            "periodNumber": period,
            "buildingNumber": building,
            "unitNumber": unit,
            "floorNumber": floor,
            "roomNumber": room,
            "deviceIndex": index,
        }
        edits = {name: str(value) for name, value in asked.items() if value is not None}
        if not edits:
            msg = "nothing to change"
            raise ValueError(msg)
        if floor == 0:
            msg = "there is no floor 0: the ground floor is 1, the one below -1"
            raise ValueError(msg)
        document = RawDocument((await self.link.call("GET", NUMBER)).text)
        held = integer(document.get("deviceIndex"))
        restarts = index is not None and held is not None and (index == 0) is not (held == 0)
        if not restarts:
            await patch_and_verify(self.link, NUMBER, edits)
            return
        if not restart:
            msg = "the device restarts to become a main or a sub station: ask for it with restart=True"
            raise ValueError(msg)
        for element, value in edits.items():
            if not document.set(element, value):
                msg = f"{NUMBER} has no element {element}"
                raise Unsupported(msg)
        await self.link.write_xml(NUMBER, document.text)

    async def links(self) -> StationLinks | None:
        """Read the addresses of the devices it is linked to."""
        return parse.parse_links(await self.link.read_xml(LINKS, optional=True))

    @untried
    async def set_link(self, station: LinkedStation, address: str | None, *, port: int | None = None) -> None:
        """Link it to another device by its address or host name; None takes the link away.

        ``port`` is the management center's, the only one that has one here.
        """
        check_port(port)
        if port is not None and station is not LinkedStation.CENTER:
            msg = "only the management center has a port"
            raise ValueError(msg)
        element = parse.LINK_ELEMENTS[station]
        edits = {f"{element}/{name}": value for name, value in parse.address_fields(address).items()}
        if port is not None:
            edits["centerPort"] = str(port)
        await patch_and_verify(self.link, LINKS, edits)

    async def private_sip(self) -> PrivateSip | None:
        """Read how it registers with the other stations, by Hikvision's own protocol."""
        return parse.parse_private_sip(await self.link.read_json(PRIVATE_SIP, optional=True))

    @untried
    async def set_private_sip(
        self,
        *,
        addresses: dict[LinkedStation, str | None] | None = None,
        port: int | None = None,
        password: str | None = None,
    ) -> PrivateSip:
        """Change how it registers with the others, and return it as it reads back.

        ``addresses`` holds those to change, None to take one away; ``password`` is 8 to 16
        characters, and the device never gives it back: only whether one is set.
        """
        if not addresses and port is None and password is None:
            msg = "nothing to change"
            raise ValueError(msg)
        check_port(port)
        shortest, longest = PASSWORD_LENGTHS
        if password is not None and not shortest <= len(password) <= longest:
            msg = f"a registration password has {shortest} to {longest} characters"
            raise ValueError(msg)
        wanted = {station: parse.address_fields(address) for station, address in (addresses or {}).items()}
        document = await self.link.read_json(PRIVATE_SIP)
        body = parse.root(document, "DeviceCommunication")
        if body is None:
            msg = f"{PRIVATE_SIP} has no DeviceCommunication"
            raise Unsupported(msg)
        for station, fields in wanted.items():
            entry = next(
                (
                    entry
                    for entry in parse.objects(body.get("ServerAddressList"))
                    if parse.SIP_UNITS.get(str(entry.get("unitType"))) is station
                ),
                None,
            )
            if entry is None:
                msg = f"the station registers with no {station}"
                raise Unsupported(msg)
            entry.update(fields)
        if port is not None:
            body["localPort"] = port
        expected = parse.parse_private_sip(document)
        sent: dict[str, Any] = body if password is None else {**body, "regPassword": password}
        await self.link.call(
            "PUT",
            PRIVATE_SIP,
            body=json.dumps({"DeviceCommunication": sent}),
            content_type="application/json",
        )
        kept = await self.private_sip()
        if (
            kept is None
            or expected is None
            or (kept.addresses, kept.port) != (expected.addresses, expected.port)
            or (password is not None and kept.has_password is False)
        ):
            msg = "the station did not keep how it registers"
            raise VerifyMismatch(msg, 200, "verify", element="DeviceCommunication")
        return kept

    async def locks(self) -> dict[int, bool] | None:
        """Read whether each lock it drives is online, by its number."""
        return parse.parse_locks(await self.link.read_xml(LOCKS, optional=True))

    async def work_mode(self) -> str | None:
        """Read what it works as, as it writes it (``intercomMode``)."""
        document = await self.link.read_xml(WORK_MODE, optional=True)
        return document.text("deviceWorkMode") if document is not None else None

    @untried
    async def set_work_mode(self, mode: str) -> None:
        """Have it work as something else: one of the options of ``IntercomSetting.WORK_MODE``."""
        await patch_and_verify(self.link, WORK_MODE, {"deviceWorkMode": mode})

    async def protocol(self) -> IntercomProtocol | None:
        """Read what it speaks to the other stations; None also for one this library does not know."""
        document = await self.link.read_xml(PROTOCOL, optional=True)
        spoken = document.text("protocolType") if document is not None else None
        return next((known for known in IntercomProtocol if known.value == spoken), None)

    @untried
    async def set_protocol(self, protocol: IntercomProtocol) -> None:
        """Have it speak another protocol: it no longer reaches the stations that speak the old one."""
        await patch_and_verify(self.link, PROTOCOL, {"protocolType": protocol.value})

    async def security_version(self) -> int | None:
        """Read the version of its protocol's security: 1 is the one older stations understand."""
        body = parse.root(await self.link.read_json(SECURITY, optional=True), "SecurityMode")
        return integer(body.get("version")) if body is not None else None

    @untried
    async def set_security_version(self, version: int) -> None:
        """Change the version of its protocol's security (1 or 2 on a DS-KD8003).

        Every station it talks to must have the same: those that cannot no longer reach it.
        """
        await patch_json_and_verify(self.link, SECURITY, "SecurityMode", {"version": version})

    async def auto_sync(self) -> bool | None:
        """Read whether it passes its settings on to the stations linked to it."""
        body = parse.root(await self.link.read_json(AUTO_SYNC, optional=True), "AutoSync")
        return flag(body.get("enabled")) if body is not None else None

    @untried
    async def set_auto_sync(self, *, enabled: bool) -> None:
        """Have it pass its settings on to the stations linked to it, or not."""
        await patch_json_and_verify(self.link, AUTO_SYNC, "AutoSync", {"enabled": enabled})

    async def cloud_calls(self) -> CloudCalls | None:
        """Read which Hik-Connect service it calls the phones through."""
        body = parse.root(await self.link.read_json(CLOUD, optional=True), "callCfg")
        return parse.CLOUD_CALLS.get(integer(body.get("callEZVIZType")) or 0) if body else None

    @untried
    async def set_cloud_calls(self, service: CloudCalls) -> None:
        """Have it call the phones through another Hik-Connect service."""
        number = next(number for number, known in parse.CLOUD_CALLS.items() if known is service)
        await patch_json_and_verify(self.link, CLOUD, "callCfg", {"callEZVIZType": number})

    @untried
    async def show_camera(self, camera: CallCamera) -> None:
        """Have it show the picture of its own camera, or of the one added to it.

        Nothing tells which one it shows: it is not read back.
        """
        body = json.dumps({"StreamSwitch": {"operation": camera.value}})
        await self.link.call("PUT", CAMERA, body=body, content_type="application/json")

    async def voice(self) -> Voice | None:
        """Read whether it listens to what a visitor says, and speaks."""
        return parse.parse_voice(await self.link.read_json(VOICE, optional=True))

    @untried
    async def set_voice(self, *, recognition: bool | None = None, announcements: bool | None = None) -> None:
        """Have it listen to what a visitor says, or speak; what is None stays as it is."""
        asked = {"enableSpeechRecognition": recognition, "enableVoiceBroadcast": announcements}
        edits = {name: value for name, value in asked.items() if value is not None}
        if not edits:
            msg = "nothing to change"
            raise ValueError(msg)
        await patch_json_and_verify(self.link, VOICE, "Voice", edits)

    @untried
    async def check_password(self, password: str) -> None:
        """Have it check the password of the intercom: a wrong one raises what the device answers."""
        await self.link.write_xml(PASSWORD, _CHECK_DOCUMENT.format(password=escape(password)))

    @untried
    async def remove_ring(self, ring: int | None = None) -> None:
        """Remove a ring sound by its id, or every one of them.

        For the stations that keep several; the tone a visitor hears is ``remove_ringback``.
        """
        path = RINGS if ring is None else f"{RINGS}/ringID/{seg(str(ring))}"
        await self.link.call("DELETE", path)


__all__ = ["Station"]
