"""A Hikvision device as an integration sees it: who it is, what it supports, its cameras.

::

    async with aiohikvision.connect("192.0.2.10", "admin", "password") as hik:
        print(hik.name, hik.model, hik.firmware, hik.kind, hik.supports)
        jpeg = await hik.camera.snapshot()
        url = await hik.camera.stream_url()
        async with hik.camera.live() as view:   # pictures for a browser's WebCodecs
            async for item in view: ...

What a device is and has is read once, when it connects, and answered by attributes; only
the verbs (``snapshot()``, ``stream_url()``, ``live()``, ``report()``, ``check()``) ask the device. Level 2
stays one step away: ``hik.device``.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Self

from aiohikvision.client import HikvisionClient
from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.capabilities import Capabilities, Domain, Support
from aiohikvision.models.identity import recorder_model, says_door_station, says_indoor_station
from aiohikvision.models.media import TextOverlay
from aiohikvision.models.streaming import Stream, StreamId, StreamKind
from aiohikvision.models.system import ProxyChannel
from aiohikvision.patterns.door_station import DoorStation
from aiohikvision.patterns.events import EventMonitor
from aiohikvision.patterns.indoor_station import IndoorStation
from aiohikvision.services.ptz import Ptz

if TYPE_CHECKING:
    import ssl
    from collections.abc import AsyncIterator, Awaitable, Callable, Generator, Iterable
    from datetime import datetime
    from types import TracebackType

    import aiohttp

    from aiohikvision.behaviours import BehaviourPatch
    from aiohikvision.behaviours.rules import Rule
    from aiohikvision.cloud.account import CloudAccount
    from aiohikvision.device import Device
    from aiohikvision.models.cloud import CloudDevice
    from aiohikvision.models.detections import Analysis, Detection, DetectionExclusion
    from aiohikvision.models.identity import Identity
    from aiohikvision.models.io import Port
    from aiohikvision.models.media import ImageSetting, Preset, Recording
    from aiohikvision.models.system import Disk
    from aiohikvision.report import CapabilityReport
    from aiohikvision.rtsp.live import LiveHub, LiveView
    from aiohikvision.services.streaming import Streaming

_RECORDER_TYPES = ("nvr", "dvr", "hvr", "dvs", "recorder")
"""Words of the ``deviceType`` of recorders (NVR, DVR, HybirdNVR as some write it…)."""
_REACHED_CAMERAS = "inputProxyNums"
"""How many IP cameras a device reaches, in its capabilities: a recorder's (a DS-7616NI-E2/16P that
says ``IPC`` counts 16); a camera counts none."""


@coded(CAMERA=1, RECORDER=2, DOOR_STATION=3, OTHER=4, INDOOR_STATION=5)
class Kind(CodedEnum):
    """What a device is."""

    CAMERA = "camera"
    """A camera: its ``deviceType`` names one, or it has video channels."""
    RECORDER = "recorder"
    """A recorder (NVR, DVR): its ``deviceType`` or its model names one, or it reaches IP cameras."""
    DOOR_STATION = "door_station"
    """A video intercom: its ``deviceType`` (``VIS``, ``EmbeddedNetVIS``, ``Talkback``),
    ``subDeviceType`` or model says so, or the calls are among its domains."""
    OTHER = "other"
    """Anything else, or a device that says too little to tell."""
    INDOOR_STATION = "indoor_station"
    """An indoor station: its capabilities show its scenes or its alarm armed from afar
    (:attr:`Domain.INDOOR_STATION`), or its ``subDeviceType`` (``indoor``) or model (``DS-KH``) says
    so, whatever its ``deviceType`` (``VIS``, as a door station's, or ``DVR`` on older firmware)."""

    @classmethod
    def of(
        cls,
        device_type: str | None,
        capabilities: Capabilities,
        *,
        model: str | None = None,
        sub_type: str | None = None,
    ) -> Kind:
        """Return what a device is, from who it says it is and, when that says little, its domains.

        Its ``subDeviceType`` and the start of its ``model`` come before its ``deviceType``, which
        older firmwares write wrong: indoor stations that say ``DVR``, recorders that say ``IPC``.
        """
        written = (device_type or "").lower()
        if capabilities.support(Domain.INDOOR_STATION) is Support.PRESENT or says_indoor_station(
            sub_type, model
        ):
            return cls.INDOOR_STATION
        if (
            says_door_station(device_type, sub_type, model)
            or capabilities.support(Domain.VIDEO_INTERCOM) is Support.PRESENT
        ):
            return cls.DOOR_STATION
        if (
            recorder_model(model)
            or capabilities.tree.count(_REACHED_CAMERAS)
            or any(word in written for word in _RECORDER_TYPES)
        ):
            return cls.RECORDER
        if (
            "camera" in written
            or "dome" in written
            or capabilities.support(Domain.STREAMING) is Support.PRESENT
        ):
            return cls.CAMERA
        return cls.OTHER

    @classmethod
    def of_identity(cls, identity: Identity, capabilities: Capabilities) -> Kind:
        """Return what a device is, from who it says it is (:meth:`of`) and its capabilities."""
        return cls.of(identity.device_type, capabilities, model=identity.model, sub_type=identity.sub_type)


def _known(support: Support) -> bool | None:
    """Turn a support into a flag: None when the device does not say."""
    return None if support is Support.UNKNOWN else support is Support.PRESENT


@dataclass(frozen=True, slots=True)
class Supports:
    """What a device supports, in short; None where it does not say."""

    snapshot: bool | None
    """Whether the device takes JPEG pictures of its cameras (``isSupportSnapshot``)."""
    streaming: bool | None
    """Whether it has video channels and streams (:attr:`Domain.STREAMING`); None for a door station
    whose capabilities show no video: its camera is the one it lists, if any."""
    events: bool | None
    """Whether it raises alarms and streams its events (:attr:`Domain.EVENTS`)."""
    smart: bool | None
    """Whether it has smart detections: line crossing, intrusion… (:attr:`Domain.SMART`)."""
    ptz: bool | None
    """Whether it pans, tilts and zooms (:attr:`Domain.PTZ`)."""
    two_way_audio: bool | None
    """Whether it plays sound sent to its speaker (:attr:`Domain.TWO_WAY_AUDIO`)."""
    intercom: bool | None
    """Whether it makes the calls of a door or indoor station (:attr:`Domain.VIDEO_INTERCOM`)."""
    doors: bool | None
    """Whether it controls doors and their locks (:attr:`Domain.ACCESS_CONTROL`)."""
    holidays: bool | None
    """Whether its schedules have holidays (:attr:`Domain.HOLIDAYS`)."""
    inputs: int | None
    """How many alarm inputs it has; None when neither its capabilities nor its deviceInfo count them."""
    outputs: int | None
    """How many relay outputs it has; None when neither its capabilities nor its deviceInfo count them."""

    @classmethod
    def of(cls, capabilities: Capabilities, identity: Identity | None = None) -> Supports:
        """Return what the capabilities of a device show.

        The inputs and outputs its capabilities do not count are those its deviceInfo counts
        (``identity``): ``alarmInNum`` and ``alarmOutNum``, for capabilities without ``IOCap``.
        """
        tree = capabilities.tree
        inputs = tree.count("IOInputPortNums")
        outputs = tree.count("IOOutputPortNums")
        return cls(
            snapshot=_known(tree.flag("isSupportSnapshot")),
            streaming=_known(capabilities.support(Domain.STREAMING)),
            events=_known(capabilities.support(Domain.EVENTS)),
            smart=_known(capabilities.support(Domain.SMART)),
            ptz=_known(capabilities.support(Domain.PTZ)),
            two_way_audio=_known(capabilities.support(Domain.TWO_WAY_AUDIO)),
            intercom=_known(capabilities.support(Domain.VIDEO_INTERCOM)),
            doors=_known(capabilities.support(Domain.ACCESS_CONTROL)),
            holidays=_known(capabilities.support(Domain.HOLIDAYS)),
            inputs=inputs if inputs is not None or identity is None else identity.inputs,
            outputs=outputs if outputs is not None or identity is None else identity.outputs,
        )


class Live:
    """The live sessions of a device's cameras: a hub made on first use, as it needs ``[rtsp]``."""

    def __init__(self) -> None:
        """Hold no hub yet."""
        self._hub: LiveHub | None = None

    @property
    def hub(self) -> LiveHub:
        """Return the hub, made now if not yet (raises ``MissingExtra`` without PyAV)."""
        if self._hub is None:
            from aiohikvision.rtsp.live import LiveHub  # noqa: PLC0415  # needs aiohikvision[rtsp]

            self._hub = LiveHub()
        return self._hub

    async def close(self) -> None:
        """End the live sessions, if any were opened."""
        if self._hub is not None:
            await self._hub.close()


class Camera:
    """A camera of a device: a video channel and its streams.

    A camera or a door station has one; a recorder has one per channel.
    """

    def __init__(
        self,
        streaming: Streaming,
        channel: int,
        streams: tuple[Stream, ...],
        device: Device,
        live: Live | None = None,
    ) -> None:
        """Make the camera of a channel, with the streams the device listed for it.

        ``live`` shares the live sessions among the cameras of a device; each camera has its own
        without one.
        """
        self.streaming = streaming
        self.device = device
        self._live = live or Live()
        self.channel = channel
        self.streams = streams
        self.name = next((stream.name for stream in streams if stream.name), None)
        """The name the device gives the channel, when it gives one."""

    @property
    def main(self) -> Stream | None:
        """Return the main stream, when the device listed it."""
        return self._of(StreamKind.MAIN)

    @property
    def sub(self) -> Stream | None:
        """Return the sub stream, lighter to play, when the device listed it."""
        return self._of(StreamKind.SUB)

    def _of(self, kind: StreamKind) -> Stream | None:
        return next((stream for stream in self.streams if stream.kind is kind), None)

    def _id(self, stream: StreamKind | StreamId) -> StreamId:
        """Return the id of a stream; one the device did not list gets the usual id of its kind."""
        if isinstance(stream, StreamId):
            return stream
        listed = self._of(stream)
        index = {StreamKind.MAIN: 1, StreamKind.SUB: 2, StreamKind.THIRD: 3}.get(stream, 1)
        return listed.id if listed else StreamId(self.channel, index)

    async def snapshot(
        self, stream: StreamKind | StreamId = StreamKind.MAIN, *, within: float | None = None
    ) -> bytes:
        """Return a JPEG of the camera now, of its main stream unless told another.

        ``within`` is how many seconds to wait for it (``Unreachable`` past them).
        """
        return await self.streaming.snapshot(self._id(stream), within=within)

    async def stream_url(
        self,
        stream: StreamKind | StreamId = StreamKind.MAIN,
        *,
        credentials: bool = True,
    ) -> str:
        """Return the RTSP address of the camera, its main stream unless told another.

        With ``credentials`` (the default) the account is in the address: keep it out of logs.
        """
        return await self.streaming.rtsp_url(self._id(stream), credentials=credentials)

    def live(self, stream: StreamKind | StreamId = StreamKind.MAIN, *, audio: bool = False) -> LiveView:
        """Return a viewer of the camera live, its main stream unless told another.

        Enter it and read it: a ``DecoderConfig``, then H.264 pictures (``VideoChunk``) and,
        with ``audio``, its G.711 sound (``AudioChunk``), as a browser's WebCodecs take them.
        Viewers of a stream share one RTSP session. When the device refuses the account, the
        device's link stops (``BadCredentials``) until it is replaced, so that no player nor
        request tries it again.
        """
        stream_id = self._id(stream)
        return self._live.hub.view(
            lambda: self.streaming.rtsp_url(stream_id), audio=audio, on_refused=self.streaming.rtsp_refused
        )

    @property
    def hub(self) -> LiveHub:
        """Return the live sessions this camera shares with the other cameras of its device."""
        return self._live.hub

    async def detections(self) -> dict[Detection, bool]:
        """Return each detection the camera runs, and whether it is on."""
        return await self.device.detections.states(self.channel)

    async def switch(self, detection: Detection, *, on: bool) -> None:
        """Switch a detection of the camera on or off (``Unsupported`` when it has none).

        ``DetectionExcluded`` when others that are on keep it from being switched on: it names them.
        """
        await self.device.detections.switch(detection, self.channel, on=on)

    async def exclusions(self, detection: Detection) -> tuple[DetectionExclusion, ...]:
        """Return the detections that are on and keep this one from being switched on."""
        return await self.device.detections.exclusions(detection, self.channel)

    async def analysis(self) -> Analysis | None:
        """Return the kind of analysis the camera runs, of those it can; None when it has no such choice."""
        return await self.device.detections.analysis(self.channel)

    async def recorded_days(self, year: int, month: int) -> tuple[int, ...] | None:
        """Return the days of a month with recordings of the camera."""
        return await self.device.recordings.days(self._track, year, month)

    async def recordings(self, start: datetime, end: datetime) -> tuple[Recording, ...]:
        """Return the recordings of the camera that overlap a period, oldest first."""
        return await self.device.recordings.search(self._track, start, end)

    def download(self, recording: Recording) -> AsyncIterator[bytes]:
        """Yield a recorded file, a piece at a time."""
        return self.device.recordings.download(recording)

    async def image(self) -> tuple[ImageSetting, ...]:
        """Return each setting of the camera's picture, with its range or choices and its value."""
        return await self.device.image.settings(self.channel)

    async def set_image(self, setting: ImageSetting, value: str | int) -> dict[str, str]:
        """Change one setting of the picture; return the other settings it changed with it.

        A feature in the way is switched off first: turning WDR on while HLC is on returns
        ``{"HLC/enabled": "false"}``. A choice that is one control with its section's switch
        (BLC's area) switches it too. Keys are ``str(ImageSetting)``; read :meth:`image` again
        to show them.
        """
        return await self.device.image.set(setting, value, self.channel)

    async def privacy_mask(self) -> bool | None:
        """Return whether the privacy mask is on; None for a camera without one."""
        return await self.device.image.privacy_mask(self.channel)

    async def set_privacy_mask(self, *, on: bool) -> None:
        """Turn the privacy mask on or off."""
        await self.device.image.set_privacy_mask(self.channel, on=on)

    async def text_overlays(self) -> tuple[TextOverlay, ...]:
        """Return the texts the camera can write over its picture, and whether each shows.

        Empty for a camera without them (a door station writes only its name and the date).
        """
        return await self.device.image.text_overlays(self.channel)

    async def set_text_overlay(
        self,
        overlay: TextOverlay | str | int = 1,
        *,
        text: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        """Change what a text over the picture writes, or whether it shows; overlay 1 unless told another.

        Nothing is written when nothing changes: refreshing a text on a timer is cheap.
        """
        overlay_id = overlay.id if isinstance(overlay, TextOverlay) else str(overlay)
        await self.device.image.set_text_overlay(overlay_id, self.channel, text=text, enabled=enabled)

    async def presets(self) -> tuple[Preset, ...]:
        """Return the PTZ presets of the camera; none for a camera without PTZ."""
        return await self._ptz().presets(self.channel)

    async def goto(self, preset: Preset | int) -> None:
        """Turn the camera to a preset."""
        await self._ptz().goto(preset if isinstance(preset, int) else preset.id, self.channel)

    async def move(self, *, pan: int = 0, tilt: int = 0, zoom: int = 0) -> None:
        """Move the camera on until :meth:`stop`: each speed from -100 to 100."""
        await self._ptz().move(self.channel, pan=pan, tilt=tilt, zoom=zoom)

    async def stop(self) -> None:
        """Stop the camera's move."""
        await self._ptz().stop(self.channel)

    async def step(self, direction: str) -> None:
        """Nudge the camera one step: ``pan_left``, ``tilt_up``, ``zoom_in``… (``Ptz.step``)."""
        await self._ptz().step(direction, self.channel)

    @property
    def _track(self) -> str:
        """The recordings of the camera: those of its main stream."""
        return self._id(StreamKind.MAIN).isapi

    def _ptz(self) -> Ptz:
        """Return the PTZ of the device; one that says it has none answers ``Unsupported`` itself."""
        return self.device.ptz or Ptz(self.device.link)

    def __repr__(self) -> str:
        """Show the channel and its streams."""
        listed = ", ".join(stream.id.isapi for stream in self.streams) or "no streams listed"
        return f"<Camera {self.channel}: {listed}>"


@dataclass(frozen=True, slots=True)
class Channel:
    """A camera of a device, and where it comes from: a recorder's proxy, or the device itself."""

    camera: Camera
    """The camera of the channel: its streams, snapshots and live video."""
    source: ProxyChannel | None
    """The camera a recorder reaches through its input proxy; None for a channel of the
    device itself (a camera's own, or a recorder's local input)."""

    @property
    def local(self) -> bool:
        """Whether the channel is the device's own, not a camera it reaches."""
        return self.source is None

    @property
    def online(self) -> bool | None:
        """Whether a proxied camera is reached now; None for a local channel, or unknown."""
        return self.source.online if self.source is not None else None

    @property
    def name(self) -> str | None:
        """The name the device gives the channel's camera, when it gives one."""
        return self.source.name if self.source is not None else None


class Hikvision:
    """A Hikvision device: who it is, what it supports, its cameras; ``device`` is level 2."""

    def __init__(
        self,
        device: Device,
        cameras: tuple[Camera, ...],
        events: EventMonitor | None = None,
        client: HikvisionClient | None = None,
        ports: tuple[Port, ...] = (),
        door_station: DoorStation | None = None,
        indoor_station: IndoorStation | None = None,
    ) -> None:
        """Make the device of what was read from it; :func:`connect` reads it."""
        self.device = device
        self.cameras = cameras
        self._live = cameras[0]._live if cameras else Live()  # noqa: SLF001  # one per device
        self.events = events
        """Its events; None when the device has none."""
        self.ports = ports
        """Its alarm inputs and relay outputs, a recorder's cameras' too."""
        self.door_station = door_station
        """Its doors, settings and speaker, when it is a door station; None otherwise."""
        self.indoor_station = indoor_station
        """Its scene, alarm, relays and calls, when it is an indoor station; None otherwise."""
        self.alarm_panel = device.alarm_panel
        """Its partitions, zones and peripherals, read now, armed, disarmed and bypassed, when it is
        an alarm panel (its capabilities show the security control, or its model or ``deviceType``
        names a panel: ``DS-PWA``/``DS-PHA``, ``PWA``/``PHA``); None otherwise, also when it sends
        no capabilities."""
        self._client = client
        identity = device.identity
        self.id = identity.stable_id
        self.name = identity.name
        self.model = identity.model
        self.serial = identity.serial
        self.firmware = identity.firmware
        self.kind = Kind.of_identity(identity, device.capabilities)
        self.supports = Supports.of(device.capabilities, identity)

    @classmethod
    async def from_device(cls, device: Device, client: HikvisionClient | None = None) -> Self:
        """Read the cameras (its streams, by channel) and the events of a device (level 2)."""
        kind = Kind.of_identity(device.identity, device.capabilities)
        cameras = await _cameras(device)
        # A recorder lists the triggers of all its channels; a camera of several, not always
        channels = () if kind is Kind.RECORDER else tuple(camera.channel for camera in cameras)
        events = (
            None
            if device.events is None
            else EventMonitor(device.events, await device.events.sources(channels))
        )
        ports = () if device.io is None else await device.io.ports()
        door_station = await DoorStation.from_device(device) if kind is Kind.DOOR_STATION else None
        indoor_station = await IndoorStation.from_device(device) if kind is Kind.INDOOR_STATION else None
        return cls(device, cameras, events, client, ports, door_station, indoor_station)

    @property
    def camera(self) -> Camera | None:
        """Return the first camera: the camera of a camera or of a door station."""
        return self.cameras[0] if self.cameras else None

    @property
    def hub(self) -> LiveHub:
        """Return the live sessions of its cameras, shared by their viewers (needs ``[rtsp]``)."""
        return self._live.hub

    async def channels(self) -> tuple[Channel, ...]:
        """Return each camera with where it comes from, read now (a recorder's: online or not).

        A recorder's proxied camera is matched by the channel that streams it; without its
        status, by the proxy's id. A camera matched by none is local.
        """
        proxies = await self.device.system.proxy_channels()
        by_channel = {proxy.channel if proxy.channel is not None else proxy.id: proxy for proxy in proxies}
        return tuple(Channel(camera, by_channel.get(camera.channel)) for camera in self.cameras)

    async def io_states(self) -> dict[Port, bool]:
        """Return whether each input is alarmed and each output on, read now."""
        return {} if self.device.io is None else await self.device.io.states(self.ports)

    async def set_output(self, port: Port, *, on: bool) -> None:
        """Turn a relay output on or off."""
        if self.device.io is not None:
            await self.device.io.switch(port, on=on)

    async def disks(self) -> tuple[Disk, ...]:
        """Return the disks the device records on, read now."""
        return await self.device.storage.disks()

    async def video_encryption(self) -> bool | None:
        """Return whether the device encrypts its video, read now; None when it does not say.

        A player needs the stream's key to show an encrypted stream.
        """
        return None if self.device.streaming is None else await self.device.streaming.encryption()

    async def reboot(self) -> None:
        """Restart the device: it is unreachable for a minute or two."""
        await self.device.system.reboot()

    async def report(self) -> CapabilityReport:
        """Return what the device is and answers, anonymized, to send to aiohikvision."""
        return await self.device.report()

    async def check(self) -> None:
        """Ask the device who it is: raises the fault of a device that is down or refuses us."""
        await self.device.check()

    async def close(self) -> None:
        """End a door station's talk and the live sessions, and close the session :func:`connect` opened.

        A session it was given stays open.
        """
        if self.door_station is not None:
            await self.door_station.close()
        await self._live.close()
        if self._client is not None:
            await self._client.close()

    async def __aenter__(self) -> Self:
        """Use the device in ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the session :func:`connect` opened."""
        await self.close()

    def __repr__(self) -> str:
        """Show what the device is."""
        return f"<Hikvision {self.kind} {self.model} {self.firmware}>"


async def _cameras(device: Device) -> tuple[Camera, ...]:
    """Make a camera per channel the streams name, sharing one :class:`Live`; channel 1 when none does.

    A device whose capabilities show no video, only a domain that implies it (a door station's
    calls), has the cameras of the streams it lists: none when it lists none.
    """
    streaming = device.streaming
    if streaming is None:
        return ()
    streams = await streaming.streams()
    assumed = [] if device.capabilities.implied(Domain.STREAMING) else [1]
    channels = sorted({stream.id.channel for stream in streams}) or assumed
    live = Live()
    return tuple(
        Camera(
            streaming,
            channel,
            tuple(stream for stream in streams if stream.id.channel == channel),
            device,
            live,
        )
        for channel in channels
    )


class Connecting:
    """The connection :func:`connect` or :func:`connect_cloud` makes: awaited, or used in ``async with``."""

    def __init__(self, client: HikvisionClient, reach: Callable[[], Awaitable[Device]]) -> None:
        """Hold the client, and how it reaches the device."""
        self._client = client
        self._reach = reach
        self._hik: Hikvision | None = None

    async def _connect(self) -> Hikvision:
        """Connect, closing the client's session when connecting fails."""
        try:
            self._hik = await Hikvision.from_device(await self._reach(), self._client)
        except BaseException:
            await self._client.close()
            raise
        return self._hik

    def __await__(self) -> Generator[Any, None, Hikvision]:
        """Connect: ``hik = await aiohikvision.connect(...)`` (then ``await hik.close()``)."""
        return self._connect().__await__()

    async def __aenter__(self) -> Hikvision:
        """Connect for an ``async with`` block."""
        return await self._connect()

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """End a door station's talk, and close the session the connection opened (not one given)."""
        if self._hik is not None:  # pragma: no branch  # entered only once connected
            await self._hik.close()


def connect(
    host: str,
    username: str,
    password: str,
    *,
    session: aiohttp.ClientSession | None = None,
    port: int | None = None,
    https: bool = False,
    ssl_context: ssl.SSLContext | None = None,
    trusted: bool = False,
    session_login: bool = False,
    allow_basic_over_http: bool = False,
    rtsp_port: int | None = None,
    sdk: bool = False,
    rules: Iterable[Rule] = (),
    overrides: BehaviourPatch | None = None,
) -> Connecting:
    """Connect to a Hikvision device; use it with ``async with``, or await it.

    It reads, once and with GET only, who the device is, what it supports and its cameras.
    Give it your application's ``session``; without one it opens its own, closed with the
    device. ``rules`` and ``overrides`` change how devices behave (``aiohikvision.behaviours``).
    ``session_login`` logs in as the device's web page does even when it offers digest.
    ``allow_basic_over_http`` sends basic authentication over plain HTTP to a device that offers
    nothing better (the password travels readable: a warning says so) instead of refusing it;
    it is about ISAPI only, as FFmpeg answers whatever challenge the device's RTSP makes.
    ``rtsp_port`` replaces the RTSP port the device reports, for one behind port forwarding or a
    proxy: every stream address and live session uses it.
    ``sdk`` sends the same requests through port 8000, the one of Hikvision's SDK, for a device
    whose web server is off or out of reach (``aiohikvision[sdk]``, no file of the SDK): reads
    and changes work, snapshots too; the event stream, downloads, files and two-way audio do
    not. Close the device, so that its session ends there too. Over HTTP whenever the device answers.
    """
    client = HikvisionClient(session, rules=rules, overrides=overrides)
    return Connecting(
        client,
        lambda: client.connect(
            host,
            username,
            password,
            port=port,
            https=https,
            ssl_context=ssl_context,
            trusted=trusted,
            session_login=session_login,
            allow_basic_over_http=allow_basic_over_http,
            rtsp_port=rtsp_port,
            sdk=sdk,
        ),
    )


def connect_cloud(
    account: CloudAccount,
    device: CloudDevice | str,
    *,
    verification_code: str | None = None,
    rules: Iterable[Rule] = (),
    overrides: BehaviourPatch | None = None,
) -> Connecting:
    """Connect to a device through Hikvision's cloud; use it as what :func:`connect` gives.

    ``account`` is a :class:`~aiohikvision.CloudAccount` (``aiohikvision[cloud]``), and ``device`` one of
    ``account.devices()``, or the serial number or the id of one. Reads and changes work as on the
    network; the event stream, live video, downloads, files and two-way audio do not go through ISAPI:
    ``account.at(device)`` and ``account.messages()`` have those of the Hik-Connect app.
    ``verification_code`` (on the label of the device) reads the pictures of one that encrypts them.
    Closing the device leaves the account open. Never tried with a real account: say whether it
    worked. ``rules`` and ``overrides`` are those of :func:`connect`.
    """
    client = HikvisionClient(account.session, rules=rules, overrides=overrides)
    return Connecting(
        client, lambda: client.connect_cloud(account, device, verification_code=verification_code)
    )
