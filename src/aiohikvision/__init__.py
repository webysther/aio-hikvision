"""One asyncio library for Hikvision devices, on the local network or through Hikvision's cloud.

Cameras, recorders, door and indoor stations, access control and alarm panels, over ISAPI, RTSP,
SIP and RTP, port 8000 (the one of Hikvision's SDK) and the cloud of Hik-Connect.

Install only the parts you use. ``pip install aiohikvision`` has no dependency: the models,
the behaviours of the devices (``aiohikvision.behaviours``) and the errors. The extras add the
rest, and a name of a part without its extra raises :class:`MissingExtra` with how to install
it:

- ``aiohikvision[isapi]``: :class:`HikvisionClient` and :class:`Device`, the HTTP API of
  every device (``aiohikvision.isapi``);
- ``aiohikvision[cgi]``: the cameras of before ISAPI, by Hikvision's CGI (``aiohikvision.cgi``);
- ``aiohikvision[rtp]``: RTP and G.711, the sound of calls (``aiohikvision.rtp``);
- ``aiohikvision[rtsp]``: the live video of the streams, for WebCodecs players, read with PyAV
  (``aiohikvision.rtsp``: :class:`LiveHub`), and the video of a call read with PyAV
  (``VideoSource.PYAV``);
- ``aiohikvision[sip]``: the SIP calls of door stations (``aiohikvision.sip``, see
  DEVICES.md, Door stations: calls over SIP);
- ``aiohikvision[video]``: the video of a call, received with aiortc (``VideoSource.AIORTC``);
- ``aiohikvision[webrtc]``: the sound of a door in a browser, both ways (:class:`BrowserSound`);
- ``aiohikvision[sdk]``: ISAPI through port 8000, the one of Hikvision's SDK, in Python and
  without the SDK (``connect(..., sdk=True)``, ``aiohikvision.sdk``);
- ``aiohikvision[cloud]``: a device through Hikvision's cloud, by the user and password of the
  Hik-Connect app or the keys of Hik-Connect for Teams (:class:`CloudAccount`,
  :func:`connect_cloud`, ``aiohikvision.cloud``);
- ``aiohikvision[all]``: everything.
"""

from __future__ import annotations

import importlib
from typing import TYPE_CHECKING, Any, Final

from aiohikvision._extras import require
from aiohikvision.behaviours import (
    AlertStream,
    BehaviourPatch,
    Behaviours,
    CallStatusRead,
    DoorNumber,
    Measured,
    PacketTime,
    SearchClock,
    TalkChannelState,
    TalkPath,
    TriggerSource,
)
from aiohikvision.behaviours.rules import KNOWN_RULES, Match, Resolved, Rule, VersionRange, resolve
from aiohikvision.errors import HikvisionError, MissingExtra, NotImplementedYet, SessionsExhausted
from aiohikvision.media.webcodecs import AudioChunk, AudioConfig, DecoderConfig, VideoChunk
from aiohikvision.models.calls import CallStatus, Ring, RingState
from aiohikvision.models.capabilities import Capabilities, Domain, Support
from aiohikvision.models.cloud import (
    CloudDevice,
    CloudMessage,
    CloudMessageKind,
    CloudRegion,
    HikConnectDevice,
)
from aiohikvision.models.detections import Analysis, Detection, DetectionExclusion
from aiohikvision.models.events import (
    EventSource,
    EventState,
    SubscribedEvent,
    Subscription,
    SubscriptionLimits,
    Trigger,
)
from aiohikvision.models.firmware import Firmware
from aiohikvision.models.identity import Identity
from aiohikvision.models.io import Port, PortKind
from aiohikvision.models.media import ImageSetting, Preset, Recording, TextOverlay
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.models.streaming import AudioCodec, Stream, StreamId, StreamKind, VideoCodec, VideoFormat
from aiohikvision.models.system import AlarmServer, Clock, Disk, Holiday, Protocol, ProxyChannel
from aiohikvision.models.voip import AccountRefused, P2pNumber, VoipAccount

if TYPE_CHECKING:
    from aiohikvision.client import HikvisionClient
    from aiohikvision.cloud.account import CloudAccount
    from aiohikvision.cloud.app.route import HikConnectApp
    from aiohikvision.cloud.routes import CloudRoute
    from aiohikvision.cloud.statuses import CaptchaNeeded, VerificationCodeNeeded
    from aiohikvision.cloud.teams import HikConnectTeams
    from aiohikvision.device import Device
    from aiohikvision.isapi.wire.faults import (
        BadCredentials,
        DeviceRejected,
        Forbidden,
        InsecureAuth,
        LockedOut,
        NotIsapi,
        SdkPortOnly,
        Unreachable,
        Unsupported,
    )
    from aiohikvision.patterns.door_station import DoorStation
    from aiohikvision.patterns.events import EventMonitor
    from aiohikvision.patterns.hikvision import (
        Camera,
        Channel,
        Hikvision,
        Kind,
        Supports,
        connect,
        connect_cloud,
    )
    from aiohikvision.patterns.indoor_station import IndoorStation
    from aiohikvision.rtp.pacing import AudioSender, AudioSenderStats, Packetizer
    from aiohikvision.rtp.packets import RtpPacket, RtpParser
    from aiohikvision.rtp.receiver import Dropped, ReceiverStats, RtpReceiver
    from aiohikvision.rtp.webrtc import BrowserSound
    from aiohikvision.rtsp.live import LiveHub, LiveView, SessionBudget
    from aiohikvision.rtsp.source import RtspAuthFailed, RtspError, UnsupportedCodec
    from aiohikvision.services.detections import DetectionExcluded
    from aiohikvision.services.events import Events
    from aiohikvision.services.intercom import (
        DoorStationHealth,
        DoorStationInfo,
        Intercom,
        NotADoorStation,
        NotALock,
    )
    from aiohikvision.services.intercom.access_log import AccessEvent, AccessKind, DoorMode
    from aiohikvision.services.intercom.call_signal import CallCommand, NoCall
    from aiohikvision.services.intercom.indoor import Indoor, IndoorStationInfo, Relay, Scene
    from aiohikvision.services.intercom.inputs import Input, InputUse
    from aiohikvision.services.intercom.outputs import Output, OutputUse
    from aiohikvision.services.intercom.overview import Capacity, LinkedDevices, Overview
    from aiohikvision.services.intercom.ringback import RingbackLimits, RingbackTone
    from aiohikvision.services.intercom.screen import (
        PictureRefused,
        Screen,
        ScreenLimits,
        ScreenPicture,
        ScreenProgram,
        ScreenText,
        SubModule,
    )
    from aiohikvision.services.intercom.talk import TalkEnd, TalkError, TwoWayAudio
    from aiohikvision.services.intercom.voip import VoipLine
    from aiohikvision.services.intercom.voip_account import Voip
    from aiohikvision.services.settings import Setting, Settings
    from aiohikvision.services.settings.image import ImageConflict
    from aiohikvision.services.streaming import Streaming
    from aiohikvision.services.write import VerifyMismatch, patch_and_verify, patch_json_and_verify
    from aiohikvision.sip.calls import Call, CallError, CallServer, CallState, EndReason
    from aiohikvision.sip.extension import (
        Extension,
        ExtensionAccount,
        ExtensionState,
        RegisteredDevice,
        indoor_extension,
    )
    from aiohikvision.sip.history import CallHistory, CallOutcome, PastCall
    from aiohikvision.sip.profiles import SipPeerProfile
    from aiohikvision.sip.registrar import Registrar, Registration
    from aiohikvision.sip.transport import Transport, is_keepalive
    from aiohikvision.sip.video_options import VideoAnswer, VideoSource

__version__ = "0.3.0b10"

_LAZY: Final[dict[str, tuple[str, str]]] = {
    **dict.fromkeys(("HikvisionClient",), ("aiohikvision.client", "isapi")),
    **dict.fromkeys(("Device",), ("aiohikvision.device", "isapi")),
    "CloudAccount": ("aiohikvision.cloud.account", "cloud"),
    "CloudRoute": ("aiohikvision.cloud.routes", "cloud"),
    "HikConnectApp": ("aiohikvision.cloud.app.route", "cloud"),
    "HikConnectTeams": ("aiohikvision.cloud.teams", "cloud"),
    **dict.fromkeys(("CaptchaNeeded", "VerificationCodeNeeded"), ("aiohikvision.cloud.statuses", "cloud")),
    **dict.fromkeys(
        ("connect", "connect_cloud", "Hikvision", "Camera", "Channel", "Kind", "Supports"),
        ("aiohikvision.patterns.hikvision", "isapi"),
    ),
    **dict.fromkeys(("EventMonitor",), ("aiohikvision.patterns.events", "isapi")),
    **dict.fromkeys(("Streaming",), ("aiohikvision.services.streaming", "isapi")),
    **dict.fromkeys(("Events",), ("aiohikvision.services.events", "isapi")),
    **dict.fromkeys(
        (
            "BadCredentials",
            "DeviceRejected",
            "Forbidden",
            "InsecureAuth",
            "LockedOut",
            "NotIsapi",
            "SdkPortOnly",
            "Unreachable",
            "Unsupported",
        ),
        ("aiohikvision.isapi.wire.faults", "isapi"),
    ),
    **dict.fromkeys(
        (
            "DoorStationHealth",
            "DoorStationInfo",
            "Intercom",
            "NotADoorStation",
            "NotALock",
        ),
        ("aiohikvision.services.intercom", "isapi"),
    ),
    **dict.fromkeys(
        ("DoorStation",),
        ("aiohikvision.patterns.door_station", "isapi"),
    ),
    **dict.fromkeys(("IndoorStation",), ("aiohikvision.patterns.indoor_station", "isapi")),
    **dict.fromkeys(("CallCommand", "NoCall"), ("aiohikvision.services.intercom.call_signal", "isapi")),
    **dict.fromkeys(
        ("Indoor", "IndoorStationInfo", "Relay", "Scene"), ("aiohikvision.services.intercom.indoor", "isapi")
    ),
    **dict.fromkeys(("Setting", "Settings"), ("aiohikvision.services.settings", "isapi")),
    "DetectionExcluded": ("aiohikvision.services.detections", "isapi"),
    "ImageConflict": ("aiohikvision.services.settings.image", "isapi"),
    **dict.fromkeys(
        ("VerifyMismatch", "patch_and_verify", "patch_json_and_verify"),
        ("aiohikvision.services.write", "isapi"),
    ),
    **dict.fromkeys(("Input", "InputUse"), ("aiohikvision.services.intercom.inputs", "isapi")),
    **dict.fromkeys(("Output", "OutputUse"), ("aiohikvision.services.intercom.outputs", "isapi")),
    **dict.fromkeys(
        ("Capacity", "LinkedDevices", "Overview"), ("aiohikvision.services.intercom.overview", "isapi")
    ),
    **dict.fromkeys(("RingbackLimits", "RingbackTone"), ("aiohikvision.services.intercom.ringback", "isapi")),
    **dict.fromkeys(
        (
            "PictureRefused",
            "Screen",
            "ScreenLimits",
            "ScreenPicture",
            "ScreenProgram",
            "ScreenText",
            "SubModule",
        ),
        ("aiohikvision.services.intercom.screen", "isapi"),
    ),
    **dict.fromkeys(
        ("TalkEnd", "TalkError", "TwoWayAudio"), ("aiohikvision.services.intercom.talk", "isapi")
    ),
    **dict.fromkeys(("VoipLine",), ("aiohikvision.services.intercom.voip", "isapi")),
    **dict.fromkeys(("Voip",), ("aiohikvision.services.intercom.voip_account", "isapi")),
    **dict.fromkeys(
        ("AccessEvent", "AccessKind", "DoorMode"), ("aiohikvision.services.intercom.access_log", "isapi")
    ),
    **dict.fromkeys(("Dropped", "ReceiverStats", "RtpReceiver"), ("aiohikvision.rtp.receiver", "rtp")),
    **dict.fromkeys(("RtpPacket", "RtpParser"), ("aiohikvision.rtp.packets", "rtp")),
    **dict.fromkeys(("AudioSender", "AudioSenderStats", "Packetizer"), ("aiohikvision.rtp.pacing", "rtp")),
    **dict.fromkeys(("LiveHub", "LiveView", "SessionBudget"), ("aiohikvision.rtsp.live", "rtsp")),
    **dict.fromkeys(
        ("RtspAuthFailed", "RtspError", "UnsupportedCodec"), ("aiohikvision.rtsp.source", "rtsp")
    ),
    **dict.fromkeys(
        ("CallError", "CallServer", "CallState", "Call", "EndReason"), ("aiohikvision.sip.calls", "sip")
    ),
    **dict.fromkeys(
        ("Extension", "ExtensionAccount", "ExtensionState", "RegisteredDevice", "indoor_extension"),
        ("aiohikvision.sip.extension", "sip"),
    ),
    **dict.fromkeys(("CallHistory", "CallOutcome", "PastCall"), ("aiohikvision.sip.history", "sip")),
    "BrowserSound": ("aiohikvision.rtp.webrtc", "webrtc"),
    **dict.fromkeys(("Registrar", "Registration"), ("aiohikvision.sip.registrar", "sip")),
    **dict.fromkeys(("Transport", "is_keepalive"), ("aiohikvision.sip.transport", "sip")),
    **dict.fromkeys(("SipPeerProfile",), ("aiohikvision.sip.profiles", "sip")),
    **dict.fromkeys(("VideoAnswer", "VideoSource"), ("aiohikvision.sip.video_options", "sip")),
}
"""The names of the parts behind an extra: their module, and the extra that installs what it needs."""


def __getattr__(name: str) -> Any:  # noqa: ANN401  # any name of the parts behind an extra
    """Import a name of a part on first use, saying which extra it needs when it is missing."""
    if name not in _LAZY:
        msg = f"module 'aiohikvision' has no attribute {name!r}"
        raise AttributeError(msg)
    module, extra = _LAZY[name]
    require(extra)
    value = getattr(importlib.import_module(module), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    """List the names of the package, those behind an extra too."""
    return sorted(__all__)


__all__ = [
    "KNOWN_RULES",
    "AccessEvent",
    "AccessKind",
    "AccountRefused",
    "AlarmServer",
    "AlertStream",
    "Analysis",
    "AudioChunk",
    "AudioCodec",
    "AudioConfig",
    "AudioSender",
    "AudioSenderStats",
    "BadCredentials",
    "BehaviourPatch",
    "Behaviours",
    "BrowserSound",
    "Call",
    "CallCommand",
    "CallError",
    "CallHistory",
    "CallOutcome",
    "CallServer",
    "CallState",
    "CallStatus",
    "CallStatusRead",
    "Camera",
    "Capabilities",
    "Capacity",
    "CaptchaNeeded",
    "Channel",
    "Clock",
    "CloudAccount",
    "CloudDevice",
    "CloudMessage",
    "CloudMessageKind",
    "CloudRegion",
    "CloudRoute",
    "DecoderConfig",
    "Detection",
    "DetectionExcluded",
    "DetectionExclusion",
    "Device",
    "DeviceRejected",
    "Disk",
    "Domain",
    "DoorMode",
    "DoorNumber",
    "DoorStation",
    "DoorStationHealth",
    "DoorStationInfo",
    "Dropped",
    "EndReason",
    "EventMonitor",
    "EventSource",
    "EventState",
    "Events",
    "Extension",
    "ExtensionAccount",
    "ExtensionState",
    "Firmware",
    "Forbidden",
    "HikConnectApp",
    "HikConnectDevice",
    "HikConnectTeams",
    "Hikvision",
    "HikvisionClient",
    "HikvisionError",
    "Holiday",
    "Identity",
    "ImageConflict",
    "ImageSetting",
    "Indoor",
    "IndoorStation",
    "IndoorStationInfo",
    "Input",
    "InputUse",
    "InsecureAuth",
    "Intercom",
    "Kind",
    "LinkedDevices",
    "LiveHub",
    "LiveView",
    "LockedOut",
    "Match",
    "Measured",
    "MissingExtra",
    "NoCall",
    "NotADoorStation",
    "NotALock",
    "NotImplementedYet",
    "NotIsapi",
    "Output",
    "OutputUse",
    "Overview",
    "P2pNumber",
    "PacketTime",
    "Packetizer",
    "PastCall",
    "PictureRefused",
    "Port",
    "PortKind",
    "Preset",
    "Protocol",
    "ProxyChannel",
    "ReceiverStats",
    "Recording",
    "RegisteredDevice",
    "Registrar",
    "Registration",
    "Relay",
    "Resolved",
    "Ring",
    "RingState",
    "RingbackLimits",
    "RingbackTone",
    "RtpPacket",
    "RtpParser",
    "RtpReceiver",
    "RtspAuthFailed",
    "RtspError",
    "Rule",
    "Scene",
    "Screen",
    "ScreenLimits",
    "ScreenPicture",
    "ScreenProgram",
    "ScreenText",
    "SdkPortOnly",
    "SearchClock",
    "SessionBudget",
    "SessionsExhausted",
    "Setting",
    "SettingCapability",
    "SettingKind",
    "SettingSpec",
    "SettingValue",
    "Settings",
    "SipPeerProfile",
    "Stream",
    "StreamId",
    "StreamKind",
    "Streaming",
    "SubModule",
    "SubscribedEvent",
    "Subscription",
    "SubscriptionLimits",
    "Support",
    "Supports",
    "TalkChannelState",
    "TalkEnd",
    "TalkError",
    "TalkPath",
    "TextOverlay",
    "Transport",
    "Trigger",
    "TriggerSource",
    "TwoWayAudio",
    "Unreachable",
    "Unsupported",
    "UnsupportedCodec",
    "VerificationCodeNeeded",
    "VerifyMismatch",
    "VersionRange",
    "VideoAnswer",
    "VideoChunk",
    "VideoCodec",
    "VideoFormat",
    "VideoSource",
    "Voip",
    "VoipAccount",
    "VoipLine",
    "__version__",
    "connect",
    "connect_cloud",
    "indoor_extension",
    "is_keepalive",
    "patch_and_verify",
    "patch_json_and_verify",
    "resolve",
]
