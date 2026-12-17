"""An indoor station: its scene, its alarm, its relays and the commands of its calls.

An indoor station (the screen in the home that a door station calls) answers ISAPI on the same
link as any device. What it does that a door station does not:

- its scene, the mode the household is in (``/ISAPI/VideoIntercom/scene/nowMode``): at home,
  out, asleep, or a custom one; its capabilities list the ones it offers (``opt`` of
  ``nowMode``). Its capabilities show it with ``isSupportSceneManage``;
- its alarm, armed and disarmed from afar (``/ISAPI/SecurityCP/AlarmControlByPhone``,
  ``commandType`` ``setupAlarm`` or ``closeAlarm``, which a read gives back: the Hikvision
  Doorbell add-on reads it as the alarm's state). Its capabilities show it with
  ``isSupportAlarmControlByPhone``, which a DS-KD8003 door station (V3.7.3) answers false;
- its relays (the alarm outputs of ``deviceInfo``'s ``alarmOutNum``), switched by
  ``PUT /ISAPI/SecurityCP/control/outputs/<id>?format=json`` (``OutputsCtrl``, ``switch``
  ``open`` or ``close``) and read by ``POST /ISAPI/SecurityCP/status/outputStatus?format=json``
  (an ``OutputCond`` search; each ``Output`` ``on``, ``off``, ``notRelated``, ``offline``…). The
  relays are numbered from 0;
- the doors of the door station it is linked to, opened through it
  (``PUT /ISAPI/AccessControl/RemoteControl/door/<door>`` with ``controlType`` ``monitor``, as
  the Hikvision Doorbell add-on does);
- its calls: answered, rejected and hung up by ``callSignal`` (:mod:`.call_signal`), and where
  they stand by ``callStatus``.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, NotIsapi, Unsupported
from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.identity import Identity  # the dataclasses read their annotations
from aiohikvision.parsers.ids import seg
from aiohikvision.services._port import port_of
from aiohikvision.services.intercom import call_signal
from aiohikvision.services.intercom._json import block, integer, text
from aiohikvision.services.intercom._port import read_call_status, send_call_signal
from aiohikvision.services.intercom.call_signal import CallCommand
from aiohikvision.services.intercom.capabilities import open_door_from_indoor
from aiohikvision.services.write import patch_and_verify

if TYPE_CHECKING:
    from datetime import datetime

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.calls import CallStatus
    from aiohikvision.sdk.calls import Ring

INTERCOM_CAPABILITIES_PATH: Final = "/ISAPI/VideoIntercom/capabilities"
SCENE_PATH: Final = "/ISAPI/VideoIntercom/scene/nowMode"
SCENE_CAPABILITIES_PATH: Final = "/ISAPI/VideoIntercom/scene/nowMode/capabilities"
ALARM_PATH: Final = "/ISAPI/SecurityCP/AlarmControlByPhone"
RELAY_PATH: Final = "/ISAPI/SecurityCP/control/outputs/{relay}?format=json"
RELAY_STATUS_PATH: Final = "/ISAPI/SecurityCP/status/outputStatus?format=json"

RELAY_PAGE: Final = 32
"""How many relays one status search asks for: more than an indoor station has (a device given
more than it can return answers what it can, and says ``MORE``)."""
MAX_RELAY_PAGES: Final = 8
"""The most status searches one read makes: a device that keeps saying ``MORE`` stops there."""
_UNKNOWN_SEARCH: Final = frozenset({400, 404, 501})
"""The HTTP statuses of a device refusing a search it does not know (as the door station's
searches are refused)."""
_MORE: Final = "MORE"
"""``responseStatusStrg`` of a search with more results after this page."""
_ARM: Final = "setupAlarm"
_DISARM: Final = "closeAlarm"
_SWITCH_ON: Final = "open"
_SWITCH_OFF: Final = "close"


@coded(AT_HOME=1, OUT=2, ASLEEP=3, CUSTOM=4)
class Scene(CodedEnum):
    """The mode the household of an indoor station is in (its ``nowMode``)."""

    AT_HOME = "at_home"
    """At home (``atHome``)."""
    OUT = "out"
    """Gone out (``goOut``)."""
    ASLEEP = "asleep"
    """Gone to bed (``goToBed``)."""
    CUSTOM = "custom"
    """The scene the household set up itself (``custom``)."""

    @property
    def written(self) -> str:
        """Return the scene as the indoor station spells it (``goToBed``)."""
        return _SCENES[self]

    @classmethod
    def of(cls, written: str | None) -> Scene | None:
        """Return the scene an indoor station wrote; None for none, or one this library does not know."""
        clean = (written or "").strip().lower()
        return next((scene for scene, spelling in _SCENES.items() if spelling.lower() == clean), None)


_SCENES: Final[dict[Scene, str]] = {
    Scene.AT_HOME: "atHome",
    Scene.OUT: "goOut",
    Scene.ASLEEP: "goToBed",
    Scene.CUSTOM: "custom",
}


@dataclass(frozen=True, slots=True)
class Relay:
    """A relay of an indoor station and whether it is on."""

    id: int
    """Its number, as the indoor station numbers it: from 0."""
    name: str | None = None
    """The name it gives the relay; None when it gives none."""
    on: bool | None = None
    """Whether the relay is on; None when it is not linked, offline, or the device does not say."""


@dataclass(frozen=True, slots=True)
class IndoorStationInfo:
    """What an indoor station is and offers."""

    identity: Identity
    """Who it is: model, serial number, firmware."""
    scenes: tuple[Scene, ...] = ()
    """The scenes it offers; empty when it does not say."""
    alarm: bool = False
    """Whether its alarm is armed and disarmed from afar (``isSupportAlarmControlByPhone``)."""
    relays: tuple[int, ...] = ()
    """Its relays, by number from 0: those its status lists, else one per alarm output of
    ``deviceInfo``; empty when it says neither."""
    call_commands: tuple[CallCommand, ...] = ()
    """The commands its calls take (``answer``, ``reject``, ``hangUp``…); empty when it does not say."""
    call_status: bool = False
    """Whether it says where its call stands (``isSupportCallStatus``)."""


def parse_scene(document: XmlNode | None) -> Scene | None:
    """Return the scene of a ``SceneNowMode`` document; None when it holds none this library knows."""
    return Scene.of(document.text("nowMode")) if document is not None else None


def parse_scenes(capabilities: XmlNode | None) -> tuple[Scene, ...]:
    """Return the scenes the capabilities offer (``opt`` of ``nowMode``), unknown ones left out."""
    if capabilities is None:
        return ()
    scenes = (Scene.of(option) for option in capabilities.options("nowMode"))
    return tuple(dict.fromkeys(scene for scene in scenes if scene is not None))


def parse_alarm(document: XmlNode | None) -> bool | None:
    """Return whether the alarm is armed (``setupAlarm``); None when the document does not say."""
    written = (document.text("commandType") or "").strip().lower() if document is not None else ""
    return {_ARM.lower(): True, _DISARM.lower(): False}.get(written)


def _relay_on(status: str | None) -> bool | None:
    """Return whether a relay's ``status`` says it is on; None for any other (``notRelated``, ``offline``)."""
    return {"on": True, "off": False}.get((status or "").strip().lower())


def parse_relays(document: object) -> tuple[Relay, ...]:
    """Return the relays of an ``OutputSearch`` answer, in its order; an entry without an id is left out."""
    entries = block(document, "OutputSearch").get("OutputList")
    relays = []
    for entry in entries if isinstance(entries, list) else ():
        output = block(entry, "Output")
        number = integer(output.get("id"))
        if number is None:
            continue
        relays.append(Relay(number, text(output.get("name")), _relay_on(text(output.get("status")))))
    return tuple(relays)


def _more(document: object) -> bool:
    """Return whether a search answer says more results follow this page."""
    return text(block(document, "OutputSearch").get("responseStatusStrg")) == _MORE


def _relay_query(position: int) -> dict[str, Any]:
    """Return the ``OutputCond`` of a page of the relays' status, from ``position``."""
    return {
        "OutputCond": {
            "searchID": uuid.uuid4().hex,
            "searchResultPosition": position,
            "maxResults": RELAY_PAGE,
            "outputModuleNo": 0,
        }
    }


class Indoor:
    """The controls of an indoor station, on the link of its device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the indoor station through the link of its device."""
        self.link = link
        self.info: IndoorStationInfo | None = None

    @property
    def host(self) -> str:
        """Return the address of the indoor station."""
        return self.link.endpoint.host

    async def read(self, identity: Identity) -> IndoorStationInfo:
        """Read what the indoor station offers: its scenes, alarm, relays and call commands."""
        intercom = await self.link.read_xml(INTERCOM_CAPABILITIES_PATH, optional=True)
        relays = tuple(relay.id for relay in await self.read_relays())
        # relayNum counts the relays themselves; an alarm output only stands in for one
        counted = identity.relays or identity.outputs
        if not relays and counted:
            relays = tuple(range(counted))
        self.info = IndoorStationInfo(
            identity=identity,
            scenes=parse_scenes(await self.link.read_xml(SCENE_CAPABILITIES_PATH, optional=True)),
            alarm=intercom is not None and intercom.flag("isSupportAlarmControlByPhone") is True,
            relays=relays,
            call_commands=await call_signal.read_call_commands(self.link),
            call_status=intercom is not None and intercom.flag("isSupportCallStatus") is True,
        )
        return self.info

    async def read_scene(self) -> Scene | None:
        """Read the scene the household is in; None when the indoor station does not say."""
        return parse_scene(await self.link.read_xml(SCENE_PATH, optional=True))

    async def set_scene(self, scene: Scene) -> None:
        """Change the scene, and read it back (a write): ``VerifyMismatch`` when it does not stick."""
        await patch_and_verify(self.link, SCENE_PATH, {"nowMode": scene.written})

    async def read_alarm(self) -> bool | None:
        """Read whether its alarm is armed; None when it does not say."""
        return parse_alarm(await self.link.read_xml(ALARM_PATH, optional=True))

    async def set_alarm(self, *, armed: bool) -> None:
        """Arm its alarm, or disarm it (``armed=False``), and read it back (a write)."""
        await patch_and_verify(self.link, ALARM_PATH, {"commandType": _ARM if armed else _DISARM})

    async def read_relays(self) -> tuple[Relay, ...]:
        """Read its relays and whether each is on; empty when it does not say.

        The status is a search: its pages are read while the device says more follow, up to
        :data:`MAX_RELAY_PAGES`. A device without it (refused, unsupported) has none to read.
        """
        relays: list[Relay] = []
        for _ in range(MAX_RELAY_PAGES):
            document = await self._search_relays(len(relays))
            page = parse_relays(document)
            relays.extend(page)
            if not page or not _more(document):
                break
        return tuple(relays)

    async def _search_relays(self, position: int) -> object:
        """Return one page of the relays' status; None when the device does not take the search."""
        query = json.dumps(_relay_query(position))
        try:
            reply = await self.link.call(
                "POST", RELAY_STATUS_PATH, body=query, content_type="application/json"
            )
        except (Unsupported, Forbidden):
            return None
        except DeviceRejected as err:
            # A search it does not know is refused; one it fails on is its own trouble
            if err.status in _UNKNOWN_SEARCH:
                return None
            raise
        try:
            return json.JSONDecoder().raw_decode(reply.text.lstrip())[0]
        except ValueError as err:
            message = f"{RELAY_STATUS_PATH}: invalid JSON"
            raise NotIsapi(message) from err

    async def set_relay(self, relay: int, *, on: bool) -> None:
        """Switch a relay (numbered from 0) on or off (a write); the device's refusal is raised."""
        body = {"OutputsCtrl": {"switch": _SWITCH_ON if on else _SWITCH_OFF}}
        await self.link.call(
            "PUT",
            RELAY_PATH.format(relay=seg(str(relay))),
            body=json.dumps(body),
            content_type="application/json",
        )

    async def open_door(self, door: int = 1) -> None:
        """Open a door of the door station it is linked to (a write); its refusal is raised."""
        await open_door_from_indoor(self.link, door)

    async def notify(
        self, title: str, text: str, *, picture: bytes | None = None, at: datetime | None = None
    ) -> str:
        """Show a notice on its screen (a write), through port 8000 only; return the notice's number.

        ``title``: 63 UTF-8 bytes at most, without line breaks; ``text``: 1023 at most; ``picture``: a
        JPEG of 512 KiB at most. ``ValueError`` before anything is sent for what does not fit. ``at``:
        when it happened, in the station's own time; now, in this machine's, when not given.
        ``Unsupported`` on a device connected over HTTP: no ISAPI request is known for it.
        """
        port = port_of(self.link, "a notice")
        from aiohikvision.sdk import intercom  # noqa: PLC0415  # needs [sdk]

        return await intercom.notify(port, title, text, picture=picture, at=at)

    def ring(
        self, *, room: int = 0, floor: int = 0, entrance: int = 0, building: int = 0, number: int = 0
    ) -> Ring:
        """Ring it, through port 8000 only: ``async with indoor.ring() as ring: await ring.wait(60)``.

        ``ring.wait()`` returns what the household does (a :class:`~.call_signal.CallCommand`:
        ``ANSWER``, ``REJECT``…); leaving the ``async with`` ends the call. Without numbers it is this
        indoor station that rings; with them, the one of that apartment: ``entrance`` is the unit of the
        building, and ``number`` tells the extensions of an apartment apart. ``Unsupported`` on a
        device connected over HTTP: no ISAPI request is known for it.
        """
        port = port_of(self.link, "a ring")
        from aiohikvision.sdk.calls import Apartment, Ring  # noqa: PLC0415  # needs [sdk]

        return Ring(
            port, Apartment(room=room, floor=floor, entrance=entrance, building=building, number=number)
        )

    async def call_status(self) -> CallStatus | None:
        """Return whether the indoor station is idle, ringing or in a call; None if it does not say."""
        return await read_call_status(self.link)

    async def answer_call(self) -> None:
        """Answer the call that rings (``callSignal`` ``answer``; a write).

        ``NoCall`` when the indoor station says none does.
        """
        await send_call_signal(self.link, CallCommand.ANSWER)

    async def reject_call(self) -> None:
        """Refuse the call that rings (``callSignal`` ``reject``; a write).

        ``NoCall`` when the indoor station says none does.
        """
        await send_call_signal(self.link, CallCommand.REJECT)

    async def hang_up(self) -> None:
        """End the call in progress (``callSignal`` ``hangUp``; a write).

        ``NoCall`` when the indoor station says there is none.
        """
        await send_call_signal(self.link, CallCommand.HANG_UP)
