"""How a device behaves where Hikvision devices differ: one named value per quirk.

Devices differ by model, and by firmware of the same model: a door station plays its sound
slowly unless it gets 40 ms packets, another answers its event stream with an empty 200.
Each such difference is a field of :class:`Behaviours`, whose value is a named enum and whose
default is what a generic Hikvision device does. :mod:`aiohikvision.behaviours.rules` sets the
values of a device from its model and firmware (``resolve``); the code that talks to the device
reads the value instead of testing models itself.
"""

from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, fields

from aiohikvision.models._coded import CodedEnum, coded


@coded(MS_20=1, MS_40=2)
class PacketTime(CodedEnum):
    """How much sound each RTP packet sent to the device carries."""

    MS_20 = "20ms"
    """The default of RFC 3551."""
    MS_40 = "40ms"
    """Door stations (``deviceType`` VIS): the one measured plays 20 ms packets slowly
    (DS-KD8003: DEVICES.md, Door stations: measured)."""

    @property
    def milliseconds(self) -> int:
        """Return the duration of a packet."""
        return {PacketTime.MS_20: 20, PacketTime.MS_40: 40}[self]


@coded(MULTIPART=1, NONE=2, SUBSCRIPTION=3)
class AlertStream(CodedEnum):
    """Where the events of a device are read: ``/ISAPI/Event/notification/alertStream``, or not there."""

    MULTIPART = "multipart"
    """A multipart stream of events, kept open."""
    NONE = "none"
    """No stream: a short answer, then the connection closes. The feed does not keep trying."""
    SUBSCRIPTION = "subscription"
    """The device is asked for its events (``/ISAPI/Event/notification/subscribeEvent``), and sends
    them in the answer: over HTTP, the door contacts of a DS-KV6124 come there, not on its alert stream.
    Through port 8000 its alarm channel brings them too, without the input."""


@coded(ADVERTISED=1, ALWAYS=2)
class CallStatusRead(CodedEnum):
    """When the call status of a door station (``/ISAPI/VideoIntercom/callStatus``) is read."""

    ADVERTISED = "advertised"
    """When the capabilities offer it (``isSupportCallStatus``)."""
    ALWAYS = "always"
    """Always: the device answers it without offering it."""


@coded(EVENT_TRIGGERS=1, TRIGGERS_CAP=2)
class TriggerSource(CodedEnum):
    """Where the events a device can notify, and how, are read."""

    EVENT_TRIGGERS = "event_triggers"
    """``/ISAPI/Event/triggers``."""
    TRIGGERS_CAP = "triggers_cap"
    """``/ISAPI/Event/triggersCap``: the device fails on ``/ISAPI/Event/triggers``."""


@coded(WALL_CLOCK=1, UTC=2)
class SearchClock(CodedEnum):
    """The clock of the times in a search of recordings (``/ISAPI/ContentMgmt/search``)."""

    WALL_CLOCK = "wall_clock"
    """The device's own clock, written as if it were UTC ("Z"): what most devices do."""
    UTC = "utc"
    """Real UTC."""


@coded(EVENT=1, ACCESS_LOG=2)
class DoorNumber(CodedEnum):
    """Where the door of an access controller event is read."""

    EVENT = "event"
    """The event's own ``doorNo``."""
    ACCESS_LOG = "access_log"
    """The entry of the access log for the same event: the event names door 1 whichever it was."""


@coded(AS_IS=1, SWITCH_ON=2)
class TalkChannelState(CodedEnum):
    """What a two-way audio channel marked off (``enabled`` false) needs before a talk."""

    AS_IS = "as_is"
    """Nothing: devices mark it off while nobody talks, and play the sound all the same."""
    SWITCH_ON = "switch_on"
    """To be switched on, once: the device leaves the factory with it off, and stays silent."""


@coded(ISAPI=1, NONE=2)
class TalkPath(CodedEnum):
    """Whether the speaker can be talked through outside a call, over ISAPI."""

    ISAPI = "isapi"
    """Through its two-way audio channel."""
    NONE = "none"
    """No: the device lists the channel and refuses to open it. Talk in a call over SIP, or
    through port 8000 (``connect(sdk=True)``)."""


@dataclass(frozen=True, slots=True)
class Behaviours:
    """How a device behaves; each default is what a generic Hikvision device does."""

    talk_packet: PacketTime = PacketTime.MS_20
    """How much sound each RTP packet sent to the device in a SIP call carries (its
    :class:`~aiohikvision.SipPeerProfile`)."""
    alert_stream: AlertStream = AlertStream.MULTIPART
    """Where the device's events are read: its alert stream, a subscription, or nowhere (no feed is run)."""
    call_status: CallStatusRead = CallStatusRead.ADVERTISED
    """When the door station's call status is read."""
    triggers: TriggerSource = TriggerSource.EVENT_TRIGGERS
    """Where the events the device notifies are read."""
    search_clock: SearchClock = SearchClock.WALL_CLOCK
    """How the times of a search of recordings are read and written."""
    door_number: DoorNumber = DoorNumber.EVENT
    """Where the door of an access controller event is read."""
    talk_channel: TalkChannelState = TalkChannelState.AS_IS
    """What a two-way audio channel marked off needs before a talk."""
    talk_path: TalkPath = TalkPath.ISAPI
    """Whether the speaker can be talked through over ISAPI, outside a call."""


@dataclass(frozen=True, slots=True)
class BehaviourPatch:
    """Some behaviours of :class:`Behaviours` to change; None leaves one as it is."""

    talk_packet: PacketTime | None = None
    """The new :attr:`Behaviours.talk_packet`; None leaves it."""
    alert_stream: AlertStream | None = None
    """The new :attr:`Behaviours.alert_stream`; None leaves it."""
    call_status: CallStatusRead | None = None
    """The new :attr:`Behaviours.call_status`; None leaves it."""
    triggers: TriggerSource | None = None
    """The new :attr:`Behaviours.triggers`; None leaves it."""
    search_clock: SearchClock | None = None
    """The new :attr:`Behaviours.search_clock`; None leaves it."""
    door_number: DoorNumber | None = None
    """The new :attr:`Behaviours.door_number`; None leaves it."""
    talk_channel: TalkChannelState | None = None
    """The new :attr:`Behaviours.talk_channel`; None leaves it."""
    talk_path: TalkPath | None = None
    """The new :attr:`Behaviours.talk_path`; None leaves it."""

    def apply(self, behaviours: Behaviours) -> Behaviours:
        """Return the behaviours with the ones of the patch changed."""
        return Behaviours(
            talk_packet=self.talk_packet or behaviours.talk_packet,
            alert_stream=self.alert_stream or behaviours.alert_stream,
            call_status=self.call_status or behaviours.call_status,
            triggers=self.triggers or behaviours.triggers,
            search_clock=self.search_clock or behaviours.search_clock,
            door_number=self.door_number or behaviours.door_number,
            talk_channel=self.talk_channel or behaviours.talk_channel,
            talk_path=self.talk_path or behaviours.talk_path,
        )

    def changes(self) -> dict[str, CodedEnum]:
        """Return the behaviours the patch changes, by name."""
        return {item.name: value for item in fields(self) if (value := getattr(self, item.name)) is not None}


@dataclass(frozen=True, slots=True)
class Measured:
    """Where a behaviour was seen: the device, its firmware, when, and who reported it."""

    model: str
    """The model of the device it was seen on, as its ``deviceInfo`` writes it."""
    firmware: str
    """The firmware version of that device (``V3.7.3``)."""
    on: dt.date
    """The day it was seen."""
    source: str
    """Who reported it and where it is written down: a document, an issue, a project."""
