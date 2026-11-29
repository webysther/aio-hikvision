"""The video intercom of a door station: its doors, inputs, outputs, settings and speaker.

The calls of a door station are SIP (``aiohikvision.sip``); everything else a door station does
for its indoor station is here, on one authenticated link:

- what it is (model, serial, firmware), and which doors, inputs and speaker it has;
- opening a door (its lock relay);
- how loaded it is (CPU, open video sessions);
- its settings: image, volumes, how long each door stays open, its voice prompt;
- its picture and streams are those of any device: ``Device.streaming`` (``Streaming``);
- talking through its speaker outside a call (two-way audio). One talk at a time: a new one
  takes the speaker over, and the previous one ends as ``TalkEnd.REPLACED``.
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.model.features import adjust, health, inputs, intercom, outputs
from aiohikvision.isapi.model.features import talk as two_way
from aiohikvision.isapi.model.features.image import ImageCapability, ImageSetting, ImageValue
from aiohikvision.isapi.model.features.inputs import Input
from aiohikvision.isapi.model.features.outputs import Output, OutputUse
from aiohikvision.isapi.model.features.talk import TalkChannel, TalkEnd, TalkError, TwoWayAudio
from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.identity import Identity  # the dataclasses read their annotations

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiohikvision.isapi.wire.link import IsapiLink

# The camera and the audio of a door station are its channel 1.
CAMERA_CHANNEL = "1"
# The setting sources of a door station: the image of its camera (one of ``adjust.SOURCES``,
# whose others belong to cameras and recorders: strobe, siren, park action, two-way audio
# volumes), and ``adjust.DOOR_STATION_SOURCES``.
SETTING_SOURCES = ("image", "audio", "door", "access")


class NotADoorStation(HikvisionError):  # noqa: N818  # a name users catch since 0.1
    """The device answers ISAPI, but it is no video door station."""

    translation_key = "not_door_station"


class NotALock(HikvisionError):  # noqa: N818  # a name users catch since 0.1
    """The output of the door drives no lock (a doorbell, or nothing): it cannot open."""

    translation_key = "not_a_lock"

    def __init__(self, door: int, use: OutputUse) -> None:
        """Say which door, and what its output drives instead."""
        super().__init__(f"the output of door {door} drives no lock: {use}")
        self.door = door
        self.use = use


@dataclass(frozen=True, slots=True)
class DoorStationInfo:
    """What a door station is and what it has."""

    identity: Identity
    # The doors its relays open (1 and 2 on a DS-KD8003), from its remote control capabilities.
    doors: tuple[int, ...]
    # Whether it answers /ISAPI/VideoIntercom/callStatus.
    call_status: bool
    # Its speaker, if it plays G.711 (the sound a browser sends).
    talk: TalkChannel | None
    # What its outputs drive (the output of door N is output N); empty when it does not say.
    outputs: tuple[Output, ...] = ()
    # What its inputs read (door contact, exit button); empty when it does not say.
    inputs: tuple[Input, ...] = ()

    def output_of(self, door: int) -> Output | None:
        """Return the output that drives a door, if the door station lists it."""
        return next((output for output in self.outputs if output.number == door), None)

    @property
    def locks(self) -> tuple[int, ...]:
        """The doors that open: those whose output drives a lock, or all when unknown."""
        return tuple(
            door
            for door in self.doors
            if (output := self.output_of(door)) is None or output.use is OutputUse.ELECTRIC_LOCK
        )


@dataclass(frozen=True, slots=True)
class DoorStationHealth:
    """How loaded a door station is; None where it does not say."""

    cpu_percent: int | None = None
    # Clients streaming its video (RTSP or HTTP); each one costs the door station CPU.
    video_sessions: int | None = None


@dataclass(frozen=True, slots=True)
class Setting:
    """A setting a door station offers: which one, on which channel, and its choices or range.

    ``key`` is one of ``adjust.BY_KEY``; the channel is the camera, or the number of a door.
    """

    key: str
    channel: str
    capability: ImageCapability

    @property
    def spec(self) -> ImageSetting:
        """How the setting is read and written: its platform, its source, its unit."""
        return adjust.BY_KEY[self.key]

    @property
    def ref(self) -> tuple[str, str]:
        """The setting and its channel, as its value is found among the values."""
        return (self.key, self.channel)


@coded(IDLE=1, RINGING=2, ON_CALL=3)
class CallStatus(CodedEnum):
    """Where a door station's call stands, as ``/ISAPI/VideoIntercom/callStatus`` says."""

    IDLE = "idle"
    RINGING = "ringing"
    ON_CALL = "on_call"

    @classmethod
    def of(cls, written: str | None) -> CallStatus | None:
        """Return the status a door station wrote; None for one it did not, or one unknown."""
        return next((status for status in cls if status.value == written), None)


class Intercom:
    """The video intercom of a door station, on the link of its device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the door station through the link of its device."""
        self.link = link
        self.info: DoorStationInfo | None = None
        self._talk: TwoWayAudio | None = None
        self._talk_lock = asyncio.Lock()

    @property
    def host(self) -> str:
        """Return the address of the door station."""
        return self.link.endpoint.host

    async def read(self, identity: Identity) -> DoorStationInfo:
        """Read what the door station has; refuse a device that is no door station."""
        capabilities = await intercom.read_capabilities(self.link)
        if capabilities is None and (identity.device_type or "").upper() != "VIS":
            msg = f"{identity.model} is no video intercom"
            raise NotADoorStation(msg)
        self.info = DoorStationInfo(
            identity=identity,
            doors=capabilities.doors if capabilities else (),
            call_status=bool(capabilities and capabilities.has_call_status),
            talk=await two_way.read(self.link),
            outputs=await outputs.read_outputs(self.link),
            inputs=await inputs.read_inputs(self.link),
        )
        return self.info

    async def read_outputs(self) -> tuple[Output, ...]:
        """Read again what the outputs drive: its web page can change it at any time.

        Also proves the device answers, as ``check`` does (it raises the same faults).
        """
        read = await outputs.read_outputs(self.link)
        if self.info is not None:
            self.info = replace(self.info, outputs=read)
        return read

    async def read_inputs(self) -> tuple[Input, ...]:
        """Read again what the inputs read: its web page can change it at any time."""
        read = await inputs.read_inputs(self.link)
        if self.info is not None:
            self.info = replace(self.info, inputs=read)
        return read

    async def read_health(self) -> DoorStationHealth:
        """How loaded the door station is now: its CPU, and how many clients stream from it.

        Its memory is left out: cameras report it on a scale nobody documents.
        """
        status = await health.read_status(self.link, memory_in_mb=False)
        return DoorStationHealth(
            cpu_percent=status.cpu_percent if status is not None else None,
            video_sessions=await health.read_session_count(self.link),
        )

    def _setting_channels(self, source: str) -> tuple[str, ...]:
        """Return the channels of a source: each door for the doors, the camera otherwise."""
        if source == "door":
            doors = self.info.doors if self.info is not None and self.info.doors else (1,)
            return tuple(str(door) for door in doors)
        return (CAMERA_CHANNEL,)

    async def read_settings(self) -> tuple[Setting, ...]:
        """Return the settings the door station offers, from its capabilities.

        Read them once: they do not change while it runs.
        """
        found: list[Setting] = []
        for source in SETTING_SOURCES:
            for channel in self._setting_channels(source):
                offered = await adjust.source_of(source).read_capabilities(self.link, channel)
                found.extend(Setting(key, channel, capability) for key, capability in offered.items())
        return tuple(found)

    async def read_setting_values(self, settings: tuple[Setting, ...]) -> dict[tuple[str, str], ImageValue]:
        """Return the values of these settings now, by ``Setting.ref``.

        One the device did not answer is left out.
        """
        wanted: dict[tuple[str, str], set[str]] = {}
        for setting in settings:
            wanted.setdefault((setting.spec.source, setting.channel), set()).add(setting.key)
        values: dict[tuple[str, str], ImageValue] = {}
        for (source, channel), keys in wanted.items():
            read = await adjust.source_of(source).read_values(self.link, channel, keys)
            for key, value in (read or {}).items():
                values[(key, channel)] = value
        return values

    async def write_setting(self, setting: Setting, field: str, value: str) -> None:
        """Change a setting and read it back; a value the device does not keep raises ``VerifyMismatch``.

        ``field`` is the element its value was read from.
        """
        await adjust.write(self.link, setting.channel, setting.key, field, value)

    async def open_door(self, door: int = 1) -> None:
        """Pulse the lock relay of a door; a door whose output drives no lock raises NotALock."""
        output = self.info.output_of(door) if self.info else None
        if output is not None and output.use is not OutputUse.ELECTRIC_LOCK:
            raise NotALock(door, output.use)
        await intercom.remote_open_door(self.link, door)

    async def call_status(self) -> CallStatus | None:
        """Return whether the door station is idle, ringing or in a call; None if it does not say."""
        return CallStatus.of(await intercom.read_call_status(self.link))

    @property
    def talking(self) -> TwoWayAudio | None:
        """The open talk, if any."""
        return self._talk

    async def talk(self, on_end: Callable[[TalkEnd], None]) -> TwoWayAudio:
        """Open the speaker, ending the talk already there; ``on_end`` hears why it ended."""
        channel = self.info.talk if self.info is not None else None
        if channel is None:
            msg = "no_talk"
            raise TalkError(msg)
        async with self._talk_lock:
            if self._talk is not None:
                await self._talk.close(TalkEnd.REPLACED)

            def ended(reason: TalkEnd) -> None:
                if self._talk is session:  # pragma: no branch  # not when it ends before it is the open one
                    self._talk = None
                on_end(reason)

            session = TwoWayAudio(self.link, channel, ended)
            await session.open()
            self._talk = session
            return session

    async def close(self) -> None:
        """End the talk, if one is open: its owner went away."""
        if self._talk is not None:
            with contextlib.suppress(HikvisionError):
                await self._talk.close(TalkEnd.UNLOADED)
