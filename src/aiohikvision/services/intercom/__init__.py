"""The video intercom of a door station: its doors, inputs, outputs, settings and speaker.

The calls of a door station are SIP (``aiohikvision.sip``); everything else a door station does
for its indoor station is here, on one authenticated link:

- what it is (model, serial, firmware), and which doors, inputs, call buttons and speaker it has;
- opening a door (its lock relay), and holding it open;
- what its access log tells: how each door opened, and its alarms (``read_access_events``);
- who it lets in: its persons and their cards (``Intercom.people``: ``People``), and which of
  its door passwords are set, setting and removing the public ones (``read_door_passwords``);
- its place in a building's intercom and the stations it is linked to (``Intercom.station``), its
  call buttons, those its touch screen draws too, and their week (``Intercom.buttons``), the phones
  it calls for each room (``Intercom.phone_book``) and its lifts (``Intercom.lifts``);
- the device of a call, in the numbering of a building's intercom (``read_caller``);
- its VoIP line, which calls an indoor station over SIP, and pointing it at a SIP server; the
  account of each line, password included, calling by P2P and the codecs (``Intercom.voip``);
- how loaded it is (CPU, open video sessions), and the time it keeps (``read_clock``);
- its settings: image, volumes, how long each door stays open, its voice prompt, its touch screen,
  the number each call button calls and when the buttons light up, the date and name written
  over its picture, the video and sound of each stream (codec, resolution, frame rate,
  bitrate, quality, I-frame interval, sound codec);
- the pictures its touch screen shows while nobody uses it (``Intercom.screen``: ``Screen``);
- the ringback tone a visitor hears while it rings (``read_ringback``, ``set_ringback``);
- its picture and streams are those of any device: ``Device.streaming`` (``Streaming``);
- its rings, and whether each was answered, for one that calls another indoor station (``rings``);
- talking through its speaker outside a call (two-way audio). One talk at a time: a new one
  takes the speaker over, and the previous one ends as ``TalkEnd.REPLACED``.
"""

from __future__ import annotations

import asyncio
import contextlib
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from aiohikvision.behaviours import Behaviours, TalkChannelState, TalkPath
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import BadCredentials, LockedOut, Unsupported
from aiohikvision.models.calls import (
    CallStatus as CallStatus,  # noqa: TC001  # re-exported: its public home since 0.1
)
from aiohikvision.models.identity import Identity, says_door_station  # the dataclasses read their annotations
from aiohikvision.parsers.system import TIME, parse_clock
from aiohikvision.services import health
from aiohikvision.services._port import port_of, through_port
from aiohikvision.services._untried import untried
from aiohikvision.services.intercom import caller, door_mode, inputs, outputs, overview, pins, ringback, voip
from aiohikvision.services.intercom import capabilities as intercom
from aiohikvision.services.intercom import talk as two_way
from aiohikvision.services.intercom._port import read_call_status
from aiohikvision.services.intercom.access_log import AccessEvent, AccessLog, DoorMode, access_event_of
from aiohikvision.services.intercom.call_buttons import CallButtons
from aiohikvision.services.intercom.inputs import Input
from aiohikvision.services.intercom.lifts import Lifts
from aiohikvision.services.intercom.limits import IntercomSetting, read_limits
from aiohikvision.services.intercom.outputs import Output, OutputUse
from aiohikvision.services.intercom.people import People
from aiohikvision.services.intercom.phone_book import PhoneBook
from aiohikvision.services.intercom.rings import FAILED_READS, READ_EVERY, UNANSWERED_AFTER, RingTimeline
from aiohikvision.services.intercom.screen import Screen, SubModule
from aiohikvision.services.intercom.station import Station
from aiohikvision.services.intercom.talk import TalkChannel, TalkEnd, TalkError, TwoWayAudio
from aiohikvision.services.intercom.voip_account import Voip
from aiohikvision.services.settings import Setting, Settings
from aiohikvision.services.settings import buttons as call_buttons
from aiohikvision.services.settings import doors as door_params

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, Callable
    from datetime import timedelta

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.calls import Ring
    from aiohikvision.models.intercom import FieldLimits
    from aiohikvision.models.settings import SettingValue
    from aiohikvision.models.system import Clock
    from aiohikvision.sdk.alarms import AlarmChannel
    from aiohikvision.services.intercom.caller import CallerInfo
    from aiohikvision.services.intercom.overview import Limits, Overview
    from aiohikvision.services.intercom.pins import DoorPassword
    from aiohikvision.services.intercom.ringback import RingbackLimits, RingbackTone
    from aiohikvision.services.intercom.voip import VoipLine

# The camera and the audio of a door station are its channel 1.
CAMERA_CHANNEL = "1"
# The streams of its camera: main and sub (a DS-KD8003 offers these two); one a door station
# does not have offers no setting.
STREAM_CHANNELS = ("101", "102")
# The setting sources of a door station: the image of its camera (one of ``settings.SOURCES``,
# whose others belong to cameras and recorders: strobe, siren, park action, two-way audio
# volumes), and ``settings.DOOR_STATION_SOURCES``; ``screen`` is asked of each sub module,
# ``button`` of each call button and ``stream`` of each stream.
SETTING_SOURCES = (
    "image",
    "audio",
    "door",
    "access",
    "screen",
    "calls",
    "priority",
    "motion",
    "button",
    "backlight",
    "overlays",
    "stream",
    "reader",
)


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


def _doors(capabilities: intercom.IntercomCapabilities | None, identity: Identity) -> tuple[int, ...]:
    """Return the doors that open: as the remote door control lists them, else one per lock.

    The lock count of ``deviceInfo`` is only a fallback: a device that lists its doors is
    taken at its word, as its relays may drive something other than a lock.
    """
    if capabilities is not None and capabilities.doors_listed:
        return capabilities.doors
    if identity.locks:
        return tuple(range(1, identity.locks + 1))
    return capabilities.doors if capabilities else ()


@dataclass(frozen=True, slots=True)
class DoorStationInfo:
    """What a door station is and what it has."""

    identity: Identity
    """Who it is: model, serial number, firmware."""
    doors: tuple[int, ...]
    """The doors its relays open (1 and 2 on a DS-KD8003), from its remote control capabilities."""
    call_status: bool
    """Whether it answers ``/ISAPI/VideoIntercom/callStatus``."""
    talk: TalkChannel | None
    """Its speaker, if it plays G.711 (the sound a browser sends); None otherwise."""
    outputs: tuple[Output, ...] = ()
    """What its outputs drive (the output of door N is output N); empty when it does not say."""
    inputs: tuple[Input, ...] = ()
    """What its inputs read (door contact, exit button); empty when it does not say."""
    door_names: tuple[tuple[int, str], ...] = ()
    """The name of each door, as its web page sets it (door number, name); a door without one is
    left out. A DS-KD8003 names them ``Door1`` and ``Door2`` until someone changes them."""
    sub_modules: tuple[SubModule, ...] = ()
    """The modules plugged into it (a DS-KD-TDM touch screen); empty when it lists none."""
    call_buttons: tuple[int, ...] = ()
    """Its call buttons, by id (``keyCfg``: one on a DS-KD8003); empty when it lists none."""
    door_commands: tuple[str, ...] = ()
    """The commands its doors' remote control takes (``open``, ``close``, ``alwaysOpen`` and
    ``resume`` on a DS-KD8003); empty when it does not say."""

    def door_name(self, door: int) -> str | None:
        """Return the name the door station gives a door, if it gives one."""
        return next((name for number, name in self.door_names if number == door), None)

    @property
    def holds_doors_open(self) -> bool:
        """Whether its remote control holds a door open, and brings it back to normal."""
        return {door_mode.HOLD_OPEN, door_mode.RESUME} <= set(self.door_commands)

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
    """How busy its CPU is, in percent."""
    video_sessions: int | None = None
    """How many clients stream its video (RTSP or HTTP); each one costs the door station CPU."""


class Intercom:
    """The video intercom of a door station, on the link of its device."""

    def __init__(self, link: IsapiLink, behaviours: Behaviours | None = None) -> None:
        """Talk to the door station through the link of its device, the way its behaviours say."""
        self.link = link
        self.behaviours = behaviours or Behaviours()
        self.settings = Settings(link)
        """Its settings (level 2), which ``read_settings`` and ``write_setting`` go through."""
        self.screen = Screen(link)
        """The pictures its touch screen shows, and the text over them."""
        self.access_log = AccessLog(link)
        """Its access log, which ``read_access_events`` reads on from where it stood."""
        self.people = People(link)
        """The persons it lets in and their cards: searched, added, changed and removed."""
        self.station = Station(link)
        """What it is in the building's intercom: its number, the stations it is linked to."""
        self.buttons = CallButtons(link)
        """Its call buttons, those its touch screen draws too, and when each does what."""
        self.phone_book = PhoneBook(link)
        """The phones it calls for each room."""
        self.voip = Voip(link)
        """Whom it calls over standard SIP: the account of each line, the numbers it calls by P2P."""
        self.lifts = Lifts(link)
        """The lifts it calls for a visitor."""
        self.info: DoorStationInfo | None = None
        # How many persons, cards and log entries it can hold: read with the first overview
        self._limits: Limits | None = None
        self._talk: TwoWayAudio | None = None
        self._talk_lock = asyncio.Lock()

    @property
    def host(self) -> str:
        """Return the address of the door station."""
        return self.link.endpoint.host

    async def read(self, identity: Identity) -> DoorStationInfo:
        """Read what the door station has; refuse a device that is no door station.

        One whose capabilities say nothing of the intercom is taken at its word: its ``deviceType``
        (``VIS``, ``EmbeddedNetVIS``, ``Talkback``), ``subDeviceType`` or model; an indoor station,
        which may say ``VIS`` or ``DVR``, is none.
        """
        capabilities = await intercom.read_capabilities(self.link)
        if capabilities is None and not says_door_station(
            identity.device_type, identity.sub_type, identity.model
        ):
            msg = f"{identity.model} is no video intercom"
            raise NotADoorStation(msg)
        doors = _doors(capabilities, identity)
        self.info = DoorStationInfo(
            identity=identity,
            doors=doors,
            call_status=bool(capabilities and capabilities.has_call_status),
            talk=await self._read_talk(),
            outputs=await outputs.read_outputs(self.link),
            inputs=await inputs.read_inputs(self.link),
            door_names=await self._read_door_names(doors),
            sub_modules=await self.screen.sub_modules(),
            call_buttons=await call_buttons.read_call_buttons(self.link),
            door_commands=capabilities.door_commands if capabilities else (),
        )
        return self.info

    async def _read_talk(self) -> TalkChannel | None:
        """Read what its speaker takes: over ISAPI, or over port 8000, which carries no ISAPI audio.

        None through the cloud, which carries no sound, and over ISAPI for a device that refuses it.
        """
        port = through_port(self.link)
        if port is None:
            if self.behaviours.talk_path is TalkPath.NONE:
                return None
            return await two_way.read(self.link) if self.link.carries_streams else None
        from aiohikvision.sdk.voice import read_voice_channel  # noqa: PLC0415  # needs [sdk]

        return await read_voice_channel(port)

    def _new_talk(
        self,
        channel: TalkChannel,
        on_end: Callable[[TalkEnd], None],
        on_sound: Callable[[bytes], None] | None = None,
    ) -> TwoWayAudio:
        """Make the talk of the link: over ISAPI, or over port 8000."""
        port = through_port(self.link)
        if port is None:
            switch_on = self.behaviours.talk_channel is TalkChannelState.SWITCH_ON
            return TwoWayAudio(self.link, channel, on_end, switch_on=switch_on, on_sound=on_sound)
        from aiohikvision.sdk.voice import VoiceTalk  # noqa: PLC0415  # needs [sdk]

        return VoiceTalk(port, channel, on_end, on_sound)

    async def _read_door_names(self, doors: tuple[int, ...]) -> tuple[tuple[int, str], ...]:
        """Read the name of each door, leaving out the doors without one."""
        names = [(door, await door_params.read_name(self.link, door)) for door in doors]
        return tuple((door, name) for door, name in names if name is not None)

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

    async def read_health(self, *, cpu: bool = True) -> DoorStationHealth:
        """How loaded the door station is now: its CPU, and how many clients stream from it.

        Reading the CPU (``/ISAPI/System/status``) writes an operation to the door station's
        access log each time (a DS-KD8003: major 3, minor 120), and that log keeps only its
        latest entries: whoever polls it often passes ``cpu=False`` unless the CPU is wanted.
        Its memory is left out: cameras report it on a scale nobody documents.
        """
        status = await health.read_status(self.link, memory_in_mb=False) if cpu else None
        return DoorStationHealth(
            cpu_percent=status.cpu_percent if status is not None else None,
            video_sessions=await health.read_session_count(self.link),
        )

    async def read_video_clients(self) -> tuple[str, ...] | None:
        """Who takes its video sessions now: the address of each, again for each one it has.

        A door station serves few at a time (six on a DS-KV6113) and then refuses the next player: this
        tells which to close. None when it does not say.
        """
        return await health.read_session_clients(self.link)

    def _setting_channels(self) -> dict[str, tuple[str, ...]]:
        """Return the channels of each source: each door, sub module, call button, stream, or the camera."""
        doors = self.info.doors if self.info is not None and self.info.doors else (1,)
        modules = self.info.sub_modules if self.info is not None else ()
        buttons = self.info.call_buttons if self.info is not None else ()
        by_source = {
            "door": tuple(str(door) for door in doors),
            "screen": tuple(str(m.id) for m in modules),
            "button": tuple(str(button) for button in buttons),
            "stream": STREAM_CHANNELS,
        }
        return {source: by_source.get(source, (CAMERA_CHANNEL,)) for source in SETTING_SOURCES}

    async def read_settings(self) -> tuple[Setting, ...]:
        """Return the settings the door station offers, from its capabilities.

        Read them once: they do not change while it runs.
        """
        return await self.settings.offered(self._setting_channels())

    async def read_setting_values(self, settings: tuple[Setting, ...]) -> dict[tuple[str, str], SettingValue]:
        """Return the values of these settings now, by ``Setting.ref``; one not answered is left out."""
        return await self.settings.values(settings)

    async def write_setting(
        self,
        setting: Setting,
        value: bool | int | str,  # noqa: FBT001  # the value of a switch
        *,
        current: SettingValue | None = None,
    ) -> tuple[str, ...]:
        """Change a setting to a typed value and read it back (``Settings.write``).

        ``current`` is its value as read: its element is the one written. Returns the keys of
        the other settings the change made with it, to read again.
        """
        return await self.settings.write(setting, value, current=current)

    async def open_door(self, door: int = 1) -> None:
        """Pulse the lock relay of a door; a door whose output drives no lock raises NotALock.

        Through port 8000, a door station without the ISAPI request is sent the port's own command;
        over HTTP, door 1 is opened by its video intercom, if it can.
        """
        self._check_lock(door)
        try:
            await intercom.remote_open_door(self.link, door)
        except Unsupported:
            port = through_port(self.link)
            if port is None:
                if door != 1:
                    raise
                await intercom.open_first_door(self.link)
                return
            from aiohikvision.sdk import intercom as commands  # noqa: PLC0415  # needs [sdk]

            await commands.open_door(port, door)

    def _check_lock(self, door: int) -> None:
        """Raise NotALock when the door's output is listed and drives something other than a lock."""
        output = self.info.output_of(door) if self.info else None
        if output is not None and output.use is not OutputUse.ELECTRIC_LOCK:
            raise NotALock(door, output.use)

    async def hold_door_open(self, door: int = 1, *, held: bool = True) -> None:
        """Hold a door open (its lock stays open), or bring it back to normal (``held=False``).

        A door whose output drives no lock raises NotALock.
        """
        self._check_lock(door)
        await door_mode.hold_door_open(self.link, door, held=held)

    def alarms(self) -> AlarmChannel:
        """Listen to what the door station reports as it happens, over port 8000 (``connect(sdk=True)``).

        A call that rings or ends, a door opened and how, a tamper, a door left open: use it in
        ``async with`` and iterate over it (:mod:`aiohikvision.sdk.alarms`). Over HTTP the access log
        tells these (:meth:`read_access_events`), and this raises Unsupported. It is a connection of its
        own next to that of ``hik.events``: a device takes a few of them at once.
        """
        port = port_of(self.link, "the alarm channel")
        from aiohikvision.sdk.alarms import AlarmChannel  # noqa: PLC0415  # needs [sdk]

        return AlarmChannel(port)

    async def read_clock(self) -> Clock | None:
        """Read the time the door station keeps (what it stamps its access log with)."""
        return parse_clock(await self.link.read_xml(TIME, optional=True))

    async def read_door_modes(self) -> dict[int, DoorMode]:
        """Read whether each door follows its lock or is held; empty when it does not say."""
        return await door_mode.read_door_modes(self.link)

    async def read_overview(self) -> Overview:
        """Read what the home page of its web page shows: capacity, network, linked devices.

        Persons, cards, fingerprints and access log entries, each out of how many it can hold;
        its wired network and Hik-Connect; the door stations and indoor stations linked to it.
        What it does not say is None. None of these reads goes into its access log.
        """
        if self._limits is None:
            self._limits = await overview.read_limits(self.link)
        return await overview.read_overview(self.link, self._limits)

    async def read_access_events(self) -> tuple[AccessEvent, ...]:
        """Read what its access log tells since the last read: how doors opened, its alarms.

        The first read only marks where the log stands, and returns nothing. Raises
        HikvisionError; ``Unsupported`` on the first read when it keeps no access log.
        """
        frames = await self.access_log.poll()
        return tuple(event for frame in frames if (event := access_event_of(frame)) is not None)

    async def read_limits(
        self, setting: IntercomSetting, number: int | None = None
    ) -> dict[str, FieldLimits] | None:
        """Read what it takes in each field of a setting (``limits.read_limits``); None if it does not say."""
        return await read_limits(self.link, setting, number)

    async def read_door_passwords(self) -> tuple[DoorPassword, ...]:
        """Read which of its door passwords are set (never what they are); empty when it does not say."""
        return await pins.read_door_passwords(self.link)

    async def set_door_password(self, name: str, code: str, *, lock: int = 1, alias: str = "") -> None:
        """Set a public door password (``public1`` to ``public16``) not set yet, read back (a write).

        ``code`` is 4 to 6 digits, never logged; ``lock`` the lock it opens. ``ValueError``
        before anything is sent when it is set already (remove it first) or an argument would
        be refused; ``VerifyMismatch`` when it does not stick.
        """
        await pins.set_door_password(self.link, name, code, lock=lock, alias=alias)

    async def remove_door_passwords(self, *names: str) -> None:
        """Remove public door passwords, with the password of this account (a write)."""
        await pins.remove_door_passwords(self.link, names)

    async def read_caller(self) -> CallerInfo | None:
        """Read the device of the call, in the numbering of a building's intercom; None if it does not say."""
        return await caller.read_caller(self.link)

    async def read_voip_line(self, line: int = voip.FIRST_LINE) -> VoipLine | None:
        """Read a VoIP line (the first is the one its web page shows); None without standard SIP."""
        return await voip.read_voip_line(self.link, line)

    async def read_p2p(self) -> bool | None:
        """Read whether its VoIP lines call by P2P instead of registering; None if it does not say."""
        return await voip.read_p2p(self.link)

    async def read_voip_first(self) -> bool | None:
        """Read whether its VoIP line rings first (``callPriority``); None if none calls it."""
        return await voip.read_voip_first(self.link)

    async def ring_voip_first(self) -> None:
        """Have its VoIP line ring with the first targets, and read it back (a write).

        The first priority keeps its other targets: they ring together.
        """
        await voip.ring_voip_first(self.link)

    async def point_voip_line(
        self, server: str, port: int, *, line: int = voip.FIRST_LINE, number: str = voip.DEFAULT_NUMBER
    ) -> None:
        """Have a VoIP line register with a SIP server, and read it back (``voip.point_voip_line``).

        The line is turned on and P2P off; a line without a number registers as ``number``.
        Its name, password and expiry stay as they are: ``voip.register()`` sets a whole account.
        """
        await voip.point_voip_line(self.link, server, port, line=line, number=number)

    async def read_ringback_limits(self) -> RingbackLimits | None:
        """Read what its ringback tone may be; None when it has no ringback tone to import."""
        return await ringback.read_limits(self.link)

    async def read_ringback(self) -> RingbackTone | None:
        """Read the ringback tone a visitor hears while it rings; None when it has none set."""
        return await ringback.read_tone(self.link)

    async def set_ringback(self, name: str, wav: bytes) -> None:
        """Import a WAV as its ringback tone, enabled, and read it back (a write).

        ``ValueError`` before anything is sent when the file is no WAV or too large, or the
        name is empty or too long (``read_ringback_limits``); ``Unsupported`` when it imports
        none; ``VerifyMismatch`` when it does not keep it. A ``.wav`` ending leaves the name.
        """
        await ringback.set_tone(self.link, name, wav)

    @untried
    async def remove_ringback(self) -> None:
        """Delete its ringback tone, leaving it with none, and read it back (a write)."""
        await ringback.remove_tone(self.link)

    async def call_status(self) -> CallStatus | None:
        """Return whether the door station is idle, ringing or in a call; None if it does not say.

        ``ON_CALL`` is not "answered": a ring nobody answers turns into a call while the visitor
        leaves a message (a DS-KB8113-IME1(B), V2.2.60, reportedly rings 31 s, then is on a call
        31 s more), so only how long it rang tells an answer from a miss. And it can stay
        ``IDLE`` while the door rings an indoor station (reported on a DS-KV6113). To know that
        the door rings, and whether a call was answered, be its SIP server (``CallServer``);
        :meth:`rings` tells both from this status alone, where it can.
        """
        return await read_call_status(self.link)

    async def rings(
        self, *, every: float = READ_EVERY, unanswered_after: timedelta = UNANSWERED_AFTER
    ) -> AsyncGenerator[Ring]:
        """Yield each ring as it starts, then how it ended, from the call status alone.

        For a door station that calls an indoor station or a phone, and posts no event of it. The
        status is read ``every`` so many seconds. One that rings for ``unanswered_after`` was
        missed: the default is for what was measured on a DS-KB8113-IME1(B), V2.2.60, which rings
        31 seconds when nobody answers; log ``Ring.lasted`` of some you miss to set yours.
        Raises ``Unsupported`` when the door station does not say its call status, and what a read
        raises once :data:`FAILED_READS` in a row failed. Some never say they ring (reported on a
        DS-KV6113): be their SIP server, or read ``hik.events`` through port 8000.
        """
        timeline = RingTimeline(unanswered_after)
        loop = asyncio.get_running_loop()
        failed = 0
        while True:
            started = loop.time()
            try:
                status = await self.call_status()
            except (BadCredentials, LockedOut):
                raise
            except HikvisionError:
                failed += 1
                if failed >= FAILED_READS:
                    raise
            else:
                if status is None and timeline.status is None:
                    msg = "the door station does not say its call status"
                    raise Unsupported(msg)
                failed = 0
                ring = timeline.follow(status, started) if status is not None else None
                if ring is not None:
                    yield ring
            await asyncio.sleep(max(every - (loop.time() - started), 0))

    @property
    def talking(self) -> TwoWayAudio | None:
        """The open talk, if any."""
        return self._talk

    async def talk(
        self, on_end: Callable[[TalkEnd], None], on_sound: Callable[[bytes], None] | None = None
    ) -> TwoWayAudio:
        """Open the speaker, ending the talk already there; ``on_end`` hears why it ended.

        ``on_sound`` gets what its microphone hears meanwhile, as it comes: G.711 in the talk's
        ``codec``. Without a talk, the sound of its stream (``camera.live(audio=True)``) is for that.
        """
        channel = self.info.talk if self.info is not None else None
        if channel is None:
            msg = "no_talk"
            raise TalkError(msg)
        async with self._talk_lock:
            if self._talk is not None:
                await self._talk.close(TalkEnd.REPLACED)

            def ended(reason: TalkEnd) -> None:
                """Forget the talk if it is still the open one, then tell the owner why it ended."""
                if self._talk is session:  # pragma: no branch  # not when it ends before it is the open one
                    self._talk = None
                on_end(reason)

            session = self._new_talk(channel, ended, on_sound)
            await session.open()
            self._talk = session
            return session

    async def close(self) -> None:
        """End the talk, if one is open: its owner went away."""
        if self._talk is not None:
            with contextlib.suppress(HikvisionError):
                await self._talk.close(TalkEnd.UNLOADED)
