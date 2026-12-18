"""What a device is and answers, to send to aiohikvision: the capability report.

``await device.report()`` reads the documents that describe a device, with GET only, and
returns them anonymized (:class:`~aiohikvision.isapi.wire.anonymize.Anonymizer`), with what
the library makes of them and what it is missing:

- the domains the device shows, and how this library covers each;
- its behaviours, and what decided each (a rule, with where it was seen, or the default);
- the values it did not recognise, and the documents that failed;
- what the device offers and this library cannot do yet (:mod:`aiohikvision.uncovered`).

Attached to an issue (``python -m aiohikvision report`` writes it to a file), it becomes the
fixture and the rules that support the device. A path containing a word of
:data:`NEVER_READ` is never requested: those GETs act, or hand out secrets.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any, Final

from aiohikvision import __version__
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.anonymize import Anonymizer
from aiohikvision.isapi.wire.faults import BadCredentials, Forbidden, LockedOut, Unsupported, detail
from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.capabilities import Domain, Support
from aiohikvision.models.streaming import AudioCodec, VideoCodec
from aiohikvision.uncovered import UncoveredWrite, offered

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.device import Device

NEVER_READ: Final = (
    "reboot",
    "factoryreset",
    "shutdown",
    "activate",
    "challenge",
    "updatefirmware",
    "onlineupgrade",
    "eaglefocusing",
    "ptzctrl",
    "/search",
    "configurationdata",
    "diagnoseddata",
    "dumpdata",
    "fileexport",
    "channelconfig",
    "download",
    "audiodata",
    "alertstream",
    "qrcode",
    "email",
    "certificate",
    "security/users",
    "userpermission",
    "lockedusers",
    "questionconfiguration",
    "secretkey",
    "ezviz",
    "ehome",
    "mailing",
    "ftp",
    "ddns",
    "httphosts",
    "socketip",
    "network/interfaces",
    "wireless",
    "picture",
    "userinfo",
    "cardinfo",
    "facedata",
    "acsevent",
    "deviceid",
)
"""Words (in lower case) of the paths a report never reads.

These GETs act (reboot, calibrate, store a PTZ position, scan the
network), or hand out secrets and personal data (configuration exports, the microphone,
pictures, users, cards, faces, the access log, keys, Wi-Fi, the intercom address).
"""
READ_ANYWAY: Final = ("/isapi/accesscontrol/acsevent/capabilities",)
"""Paths (in lower case, without their query) read though a word of :data:`NEVER_READ` is in them: they
say what a resource takes, and hold none of it (the searches of the access log, not its entries)."""

REPORT_PATHS: Final[tuple[tuple[str, Domain | None], ...]] = (
    ("/ISAPI/System/deviceInfo", None),
    ("/ISAPI/System/capabilities", None),
    ("/ISAPI/System/status", None),
    ("/ISAPI/System/time/capabilities", None),
    ("/ISAPI/Security/capabilities", None),
    ("/ISAPI/Security/adminAccesses", None),
    ("/ISAPI/Security/illegalLoginLock", None),
    ("/ISAPI/Streaming/channels", Domain.STREAMING),
    ("/ISAPI/Streaming/status", Domain.STREAMING),
    ("/ISAPI/System/Video/inputs/channels", Domain.STREAMING),
    ("/ISAPI/System/Video/inputs/channels/1/VCAResource", Domain.STREAMING),
    ("/ISAPI/System/Video/inputs/channels/1/VCAResource/capabilities", Domain.STREAMING),
    ("/ISAPI/Image/channels", Domain.STREAMING),
    ("/ISAPI/Image/channels/1/capabilities", Domain.STREAMING),
    ("/ISAPI/Image/channels/1", Domain.STREAMING),
    ("/ISAPI/Image/channels/1/supplementLight", Domain.STREAMING),
    ("/ISAPI/System/IO/capabilities", Domain.IO),
    ("/ISAPI/System/IO/inputs", Domain.IO),
    ("/ISAPI/System/IO/inputs/capabilities", Domain.IO),
    ("/ISAPI/System/IO/outputs", Domain.IO),
    ("/ISAPI/System/IO/outputs/capabilities", Domain.IO),
    ("/ISAPI/System/IO/status", Domain.IO),
    ("/ISAPI/System/Audio/capabilities", Domain.TWO_WAY_AUDIO),
    ("/ISAPI/System/Audio/AudioIn/channels/1/capabilities", Domain.TWO_WAY_AUDIO),
    ("/ISAPI/System/Audio/AudioOut/channels/1/capabilities", Domain.TWO_WAY_AUDIO),
    ("/ISAPI/System/TwoWayAudio/channels", Domain.TWO_WAY_AUDIO),
    ("/ISAPI/System/TwoWayAudio/channels/1/capabilities", Domain.TWO_WAY_AUDIO),
    ("/ISAPI/Event/capabilities", Domain.EVENTS),
    ("/ISAPI/Event/channels/capabilities", Domain.EVENTS),
    ("/ISAPI/Event/triggers", Domain.EVENTS),
    ("/ISAPI/Event/triggersCap", Domain.EVENTS),
    ("/ISAPI/Event/notification/subscribeEventCap", Domain.EVENTS),
    ("/ISAPI/Smart/capabilities", Domain.SMART),
    ("/ISAPI/ContentMgmt/capabilities", None),
    ("/ISAPI/Intelligent/capabilities", None),
    ("/ISAPI/System/Network/capabilities", None),
    ("/ISAPI/Traffic/capabilities", None),
    ("/ISAPI/Thermal/capabilities", Domain.THERMAL),
    ("/ISAPI/SecurityCP/capabilities", Domain.ALARM_PANEL),
    ("/ISAPI/ContentMgmt/Storage", None),
    ("/ISAPI/ContentMgmt/InputProxy/channels", None),
    ("/ISAPI/ContentMgmt/StreamingProxy/channels", None),
    ("/ISAPI/VideoIntercom/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/callStatus?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/operationTime", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/callSignal/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/WorkStatus", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/deviceCommunication/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/keyCfg/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/keyCfg/1/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/keyCfg/weekPlan/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/SubModules/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/PhoneNumberRecords/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/Elevators/1/ControlCfg/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/callElevator/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/IntercomProtocolType/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/workMode/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/Configuration/autoSync/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/callCfg/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/streamSwitch/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/Configurations/voice/capabilities?format=json", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/passwordAuthentication/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/remoteOpenDoor/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/ring/capabilities", Domain.VIDEO_INTERCOM),
    ("/ISAPI/VideoIntercom/scene/nowMode/capabilities", Domain.INDOOR_STATION),
    ("/ISAPI/VideoIntercom/scene/nowMode", Domain.INDOOR_STATION),
    ("/ISAPI/SecurityCP/AlarmControlByPhone", Domain.INDOOR_STATION),
    ("/ISAPI/AccessControl/capabilities", Domain.ACCESS_CONTROL),
    ("/ISAPI/AccessControl/RemoteControl/door/capabilities", Domain.ACCESS_CONTROL),
    ("/ISAPI/AccessControl/AcsCfg/capabilities", Domain.ACCESS_CONTROL),
    # The searches of the access log a firmware takes: a DS-KV6124 (V3.9.0) refused one (aiohikvision #2)
    ("/ISAPI/AccessControl/AcsEvent/capabilities?format=json", Domain.ACCESS_CONTROL),
)
"""The documents a report reads, GET only, each with the domain it belongs to: those of a
domain the capabilities say the device lacks are not asked. Each stream adds its capabilities.
"""


@coded(ANSWERED=1, UNSUPPORTED=2, FORBIDDEN=3, FAILED=4)
class Outcome(CodedEnum):
    """What became of a request of the report."""

    ANSWERED = "answered"
    """The device sent the document."""
    UNSUPPORTED = "unsupported"
    """The device has no such resource (404, notSupport…): a result too."""
    FORBIDDEN = "forbidden"
    """The account may not read it."""
    FAILED = "failed"
    """Another error: worth a look."""


@coded(SERVICE=1, DOOR_STATION=2, NONE=3, INDOOR_STATION=4)
class Coverage(CodedEnum):
    """How this library covers a domain."""

    SERVICE = "service"
    """A service of :class:`~aiohikvision.Device`."""
    DOOR_STATION = "door_station"
    """``DoorStation`` and the services of ``Device``."""
    NONE = "none"
    """Not yet: a report of such a device shows what to build."""
    INDOOR_STATION = "indoor_station"
    """``IndoorStation`` and the services of ``Device``."""


COVERAGE: Final[dict[Domain, Coverage]] = {
    Domain.STREAMING: Coverage.SERVICE,
    Domain.VIDEO_INTERCOM: Coverage.DOOR_STATION,
    Domain.ACCESS_CONTROL: Coverage.DOOR_STATION,
    Domain.TWO_WAY_AUDIO: Coverage.SERVICE,
    Domain.IO: Coverage.SERVICE,
    Domain.EVENTS: Coverage.SERVICE,
    Domain.SMART: Coverage.SERVICE,
    Domain.PTZ: Coverage.SERVICE,
    Domain.HOLIDAYS: Coverage.SERVICE,
    Domain.ALARM_PANEL: Coverage.SERVICE,
    Domain.INDOOR_STATION: Coverage.INDOOR_STATION,
    Domain.THERMAL: Coverage.SERVICE,
}
"""How this library covers each domain on the device it is typical of; :func:`coverage` says it of a
device."""

PATTERN_SERVES: Final[dict[Coverage, frozenset[Domain]]] = {
    Coverage.DOOR_STATION: frozenset(
        {Domain.VIDEO_INTERCOM, Domain.ACCESS_CONTROL, Domain.EVENTS, Domain.IO, Domain.TWO_WAY_AUDIO}
    ),
    Coverage.INDOOR_STATION: frozenset({Domain.INDOOR_STATION, Domain.VIDEO_INTERCOM, Domain.IO}),
}
"""What ``DoorStation`` serves on a door station (its calls, doors, alarms, inputs and outputs, and
speaker) and ``IndoorStation`` on an indoor station (its scenes and alarm, calls and relays), besides
the services of ``Device``."""


def coverage(device: Device) -> dict[Domain, Coverage]:
    """Return how this library covers each domain a device may have, by what serves it on that device.

    On a door station or an indoor station, its pattern (``DoorStation``, ``IndoorStation``) serves the
    domains of :data:`PATTERN_SERVES`. Any other domain, and every domain of another device, is served
    by the services of ``Device``: a camera's events, inputs and outputs, and its speaker's volumes
    (settings) are ``service``.
    """
    from aiohikvision.patterns.hikvision import Kind  # noqa: PLC0415  # it imports this module

    patterns = {Kind.DOOR_STATION: Coverage.DOOR_STATION, Kind.INDOOR_STATION: Coverage.INDOOR_STATION}
    pattern = patterns.get(Kind.of_identity(device.identity, device.capabilities))

    def covered(domain: Domain) -> Coverage:
        if pattern is not None and domain in PATTERN_SERVES[pattern]:
            return pattern
        typical = COVERAGE[domain]
        # A pattern's domain on another device: the services of Device serve it
        return Coverage.SERVICE if typical in PATTERN_SERVES else typical

    return {
        domain: covered(domain)
        for domain in Domain
        if device.capabilities.support(domain) is not Support.ABSENT
    }


def readable(path: str) -> bool:
    """Return whether a report may read a path.

    None of :data:`NEVER_READ` is in it, or it is :data:`READ_ANYWAY`.
    """
    lowered = path.lower()
    return lowered.partition("?")[0] in READ_ANYWAY or not any(word in lowered for word in NEVER_READ)


@dataclass(frozen=True, slots=True)
class ReportEntry:
    """A document the report asked for, and what came of it."""

    path: str
    """The path asked for, with its query."""
    outcome: Outcome
    """What came of it."""
    body: str | None = None
    """The document, anonymized, when the device answered."""
    error: str | None = None
    """What went wrong, anonymized, when its outcome is :attr:`Outcome.FAILED`; None otherwise."""


@dataclass(frozen=True, slots=True)
class CapabilityReport:
    """What a device is and answers, anonymized, and what this library makes of it."""

    library: str
    """The version of this library that made the report."""
    device: dict[str, str | None]
    """What the device is: its ``model``, ``firmware``, ``device_type`` and ``hardware``; None where it does
    not say."""
    domains: dict[str, str]
    """Whether the device has each domain (:class:`~aiohikvision.models.capabilities.Support`), by domain."""
    coverage: dict[str, str]
    """How this library covers each domain the device may have (:class:`Coverage`), by domain."""
    behaviours: dict[str, dict[str, Any]]
    """Each behaviour of the device by name: its ``value``, what ``decided_by`` it, and the model (or glob) of
    the ``rule`` that did, or None."""
    unknown: tuple[str, ...]
    """What this library did not recognise, in words: a codec of a stream. A model no rule knows is not
    in it: its behaviours say they are the defaults."""
    entries: tuple[ReportEntry, ...] = field(default=())
    """Each document asked for, in the order asked."""
    not_covered: tuple[UncoveredWrite, ...] = ()
    """What its capabilities announce and this library cannot do yet. Not all of it: only the writes whose
    capability flag is known."""
    signed_in: str | None = None
    """How its requests got in: ``digest``, ``basic``, ``session``, ``sdk`` (port 8000) or ``cloud``; None
    when the device asks for no account."""

    @property
    def failed(self) -> tuple[ReportEntry, ...]:
        """Return the documents that failed for another reason than being absent."""
        return tuple(entry for entry in self.entries if entry.outcome is Outcome.FAILED)

    def as_dict(self) -> dict[str, Any]:
        """Return the report as JSON data."""
        return {
            "library": self.library,
            "device": self.device,
            "signed_in": self.signed_in,
            "domains": self.domains,
            "coverage": self.coverage,
            "behaviours": self.behaviours,
            "unknown": list(self.unknown),
            "failed": [entry.path for entry in self.failed],
            "not_covered": [
                {"method": write.method, "path": write.path, "does": write.does} for write in self.not_covered
            ],
            "documents": [
                {"path": entry.path, "outcome": entry.outcome, "body": entry.body, "error": entry.error}
                for entry in self.entries
            ],
        }

    def to_json(self) -> str:
        """Return the report as indented JSON, to attach to an issue."""
        return json.dumps(self.as_dict(), indent=2, ensure_ascii=False)


async def collect_report(device: Device, *, secrets: Iterable[str] = ()) -> CapabilityReport:
    """Read the documents of a device and return them anonymized, with what is missing.

    ``secrets`` are masked wherever they appear (the address and the account are added). A
    refused login stops the report at once: the device's lockout is never approached.
    """
    identity = device.identity
    anonymizer = Anonymizer(
        (
            *secrets,
            *device.link.secrets,
            identity.serial,
            identity.mac or "",
            identity.device_id or "",
        )
    )
    paths = [path for path, domain in REPORT_PATHS if _asked(device, domain)]
    streams = await device.streaming.streams() if device.streaming else ()
    paths += [f"/ISAPI/Streaming/channels/{stream.id.isapi}/capabilities" for stream in streams]
    entries = [await _read(device, path, anonymizer) for path in paths if readable(path)]
    unknown = [
        f"stream {stream.id.isapi}: video codec not recognised"
        for stream in streams
        if stream.video is not None and stream.video.codec is VideoCodec.OTHER
    ] + [
        f"stream {stream.id.isapi}: sound codec not recognised"
        for stream in streams
        if stream.audio is AudioCodec.OTHER
    ]
    return CapabilityReport(
        library=__version__,
        device={
            "model": identity.model,
            "firmware": str(identity.firmware),
            "device_type": identity.device_type,
            "hardware": identity.hardware,
        },
        domains={domain: device.capabilities.support(domain) for domain in Domain},
        coverage=dict(coverage(device).items()),
        behaviours={
            name: {
                "value": getattr(device.behaviours, name),
                "decided_by": decision.source,
                "rule": decision.rule.match.model if decision.rule else None,
            }
            for name, decision in device.resolved.decisions.items()
        },
        unknown=tuple(unknown),
        entries=tuple(entries),
        not_covered=offered(entry.body for entry in entries if entry.body),
        signed_in=device.link.auth_scheme,
    )


def _asked(device: Device, domain: Domain | None) -> bool:
    """Return whether a document of a domain is asked for: unless the capabilities say the device lacks it."""
    return domain is None or device.capabilities.support(domain) is not Support.ABSENT


async def _read(device: Device, path: str, anonymizer: Anonymizer) -> ReportEntry:
    """Return what came of reading a document, anonymized.

    A refused login is raised, to stop the report before the device locks the account out; any other error is
    the entry's outcome.
    """
    try:
        text = await device.link.read_text(path)
    except (BadCredentials, LockedOut):
        raise
    except Unsupported:
        return ReportEntry(path, Outcome.UNSUPPORTED)
    except Forbidden:
        return ReportEntry(path, Outcome.FORBIDDEN)
    except HikvisionError as err:
        return ReportEntry(path, Outcome.FAILED, error=anonymizer.text(detail(err)))
    return ReportEntry(path, Outcome.ANSWERED, body=anonymizer.text(text or ""))
