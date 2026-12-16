"""Calls from a door station: ringing, audio, optional video, and hangup.

The call and microphone go over SIP. The door's picture normally comes over RTSP; with
``video=VideoAnswer.RECEIVE`` (for every call, or per call with ``answer(..., video=...)``) its
H.264 stream comes over the call's RTP instead, received by the chosen ``VideoSource`` (only then
is it imported), and its viewers read it with ``call.watch()``. Its sound
also comes over RTP when the server is given ``on_audio``; otherwise the door is asked to
send none (``a=sendonly``).
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from aiosipua import IncomingCall, SipUAC, SipUAS
from aiosipua.header_codec import parse_address, parse_uri
from aiosipua.sdp_negotiate import negotiate_sdp
from aiosipua.sdp_video import negotiate_video_sdp

from aiohikvision._extras import require
from aiohikvision.errors import MissingExtra
from aiohikvision.rtp.pacing import AudioSender
from aiohikvision.rtp.packets import VIDEO_CLOCK_RATE, ParseRtp, RtpParser
from aiohikvision.rtp.ports import NoFreePort, UdpPorts
from aiohikvision.rtp.receiver import RtpReceiver
from aiohikvision.sip.extension import Extension, Outgoing
from aiohikvision.sip.messages import SERVER, response
from aiohikvision.sip.profiles import SipPeerProfile
from aiohikvision.sip.video_options import VideoAnswer, VideoCallSession, VideoSource

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiosipua import SdpMessage, SipRequest
    from aiosipua.sdp import MediaDescription

    from aiohikvision.behaviours import PacketTime
    from aiohikvision.rtp.video import VideoItem
    from aiohikvision.rtsp.live import LiveView
    from aiohikvision.sip.call_video import (
        CallVideo,  # noqa: TC004  # a dataclass does not evaluate postponed annotations
    )
    from aiohikvision.sip.extension import ExtensionAccount
    from aiohikvision.sip.registrar import Registrar
    from aiohikvision.sip.transport import Transport

_LOGGER = logging.getLogger(__name__)
# Ended calls kept in CallServer.calls, newest last, for whoever looks back at them; the
# older ones are forgotten.
KEPT_ENDED_CALLS = 20

G711 = (0, 8)
RTCP_ADDRESS_FIELDS: Final = 4
_LOCK_NUM = re.compile(rb"<lockNum>\s*(\d+)\s*</lockNum>")
DIGITS: Final = "0123456789*#ABCD"
"""The keys of a phone."""
DIGIT_MILLISECONDS: Final = 160
"""How long a key is said to be pressed: as a phone's quick press."""
_DIRECTIONS = ("sendrecv", "sendonly", "recvonly", "inactive")


class CallState(StrEnum):
    """Where a call is."""

    RINGING = "ringing"
    ANSWERED = "answered"
    ENDED = "ended"


class EndReason(StrEnum):
    """Why a call ended."""

    CANCELLED = "cancelled"
    """The door stopped ringing: the visitor gave up, or its ring time ran out."""
    DOOR_HUNG_UP = "door_hung_up"
    """The door hung up: the visitor did, or its talk time (``talkTime``) ran out."""
    HUNG_UP = "hung_up"
    """We hung up."""
    REJECTED = "rejected"
    """We refused the call; the door shows "busy"."""
    LOST = "lost"
    """The door never confirmed our answer (no ACK)."""
    STOPPED = "stopped"
    """The call server stopped."""


class CallError(Exception):
    """A command for a call that is not there, or not in the right state for it."""


@dataclass(eq=False)
class Call:
    """A call from a door station."""

    id: str
    """The SIP Call-ID: every command names the call, so a late click cannot touch the next one."""
    door: str
    """The address of the door station."""
    callee: str
    """The number it called, e.g. the name its screen shows."""
    caller: str
    """The door's display name, or its own number."""
    state: CallState = CallState.RINGING
    """Where the call is: ringing until answered, rejected or ended."""
    end_reason: EndReason | None = None
    """Why the call ended; None until it does."""
    lock_count: int | None = None
    """How many locks the door says it can open (its ``<locknumXML>`` MESSAGE)."""
    started_at: float = field(default_factory=time.monotonic)
    """When the door called, in seconds of :func:`time.monotonic`."""
    answered_at: float | None = None
    """When we answered, in seconds of :func:`time.monotonic`; None while not answered."""
    ended_at: float | None = None
    """When the call ended, in seconds of :func:`time.monotonic`; None while it lasts."""
    microphone: AudioSender | None = field(default=None, repr=False)
    """Our microphone to the door, while the call is answered."""
    sound: RtpReceiver | None = field(default=None, repr=False)
    """The door's sound, while the call is answered, when the server hands it on."""
    _video: VideoCallSession | None = field(default=None, repr=False)
    """The receiver of the door's video, while an answered call asked for it."""
    _video_feed: CallVideo | None = field(default=None, repr=False)
    """The viewers of the call's video (:meth:`watch`), while it is received."""
    _incoming: IncomingCall | None = field(default=None, repr=False)
    """The SIP stack's side of the call, which answers, rejects and hangs it up."""

    def push(self, frame: bytes) -> None:
        """Send a 20 ms G.711 frame of the microphone to the door, if the call is answered."""
        if self.microphone is not None and self.state is CallState.ANSWERED:
            self.microphone.push(frame)

    def request_keyframe(self) -> None:
        """Ask the door for a fresh video key picture, for example when a viewer joins."""
        if self._video is not None and self.state is CallState.ANSWERED:
            self._video.request_keyframe()

    @property
    def receives_video(self) -> bool:
        """Whether the door's video comes with the call: answered with it, and not over."""
        return self._video_feed is not None

    def watch(self, max_lag: int | None = None) -> LiveView:
        """Return a viewer of the call's video: enter it, then read it, as a stream's (``LiveView``).

        It starts from the last key picture, and ends with the call. ``max_lag`` is as for
        :class:`~aiohikvision.rtsp.live.LiveHub`. Raises :class:`CallError` when the call has no
        video (answered without it, or over).
        """
        if self._video_feed is None:
            msg = f"Call {self.id} has no video"
            raise CallError(msg)
        # Imported here: a call's video needs PyAV, which a call without it does not load
        from aiohikvision.rtsp.live import MAX_LAG_PICTURES, LiveView  # noqa: PLC0415

        lag = MAX_LAG_PICTURES if max_lag is None else max_lag
        return LiveView(self._video_feed, self.id, audio=False, max_lag=lag)


class CallServer:
    """The callee of door stations: it rings, and answers, rejects and hangs up on command.

    One call per door at a time: a second INVITE from a door that is in a call gets 486. It can also
    be an extension of another SIP server (:meth:`register`), and takes its calls as a door's.
    """

    def __init__(
        self,
        transport: Transport,
        *,
        advertise: str,
        rtp_host: str = "0.0.0.0",  # noqa: S104 (the door station is on the LAN)
        on_change: Callable[[Call], None] | None = None,
        on_audio: Callable[[Call, bytes], None] | None = None,
        video: VideoAnswer = VideoAnswer.NONE,
        video_source: VideoSource = VideoSource.AIORTC,
        rtp_parser: RtpParser = RtpParser.STDLIB,
        on_video: Callable[[Call, VideoItem], None] | None = None,
        registrar: Registrar | None = None,
        user_agent: str = SERVER,
        profiles: dict[str, SipPeerProfile] | None = None,
        rtp_ports: range | None = None,
    ) -> None:
        """Serve calls on a transport; ``advertise`` is our address as the doors reach it.

        ``on_audio`` takes the door's sound of each answered call: G.711 payloads in the law of
        ``call.microphone.codec``, in order. ``profiles`` says, by address, how each peer wants its
        calls (``SipPeerProfile.of(device.behaviours)``); a peer without one gets the default.
        A profile may choose its own ``rtp_parser`` and ``video_source``, in place of these.
        ``video=VideoAnswer.RECEIVE`` receives the door's H.264 video with every call (or ask
        for it per call: ``answer(call_id, video=...)``), with ``video_source`` (a strategy:
        aiortc, or PyAV); ``call.watch()`` reads it, and ``on_video`` takes its WebCodecs items
        too. A video source that is not installed raises
        :class:`~aiohikvision.errors.MissingExtra` here when every call receives video.
        ``rtp_parser`` chooses what reads the door's sound (the standard library by default); one
        that is not installed raises :class:`~aiohikvision.errors.MissingExtra` here.
        ``rtp_ports`` keeps the sound and the picture of the calls on those UDP ports, for a container
        without the host's network or a firewall: a call takes one, and two more with its video.
        Any free port otherwise.
        """
        if video is VideoAnswer.RECEIVE:
            require(video_source.extra)
        self.transport = transport
        self.advertise = advertise
        self.rtp_host = rtp_host
        self._ports = UdpPorts(rtp_ports)
        self._on_change = on_change
        self._on_audio = on_audio
        self.video_answer = video
        self.video_source = video_source
        self.rtp_parser = rtp_parser
        self._parse_rtp = rtp_parser.load()
        # The parsers loaded for the peers that choose their own, by choice
        self._parsers: dict[RtpParser, ParseRtp] = {rtp_parser: self._parse_rtp}
        self._on_video = on_video
        self._uas = SipUAS(
            transport, user_agent=user_agent, advertised_addr=(advertise, transport.local_addr[1])
        )
        self._uas.on_invite = self._on_invite
        self._uas.on_cancel = self._on_cancel
        self._uas.on_bye = self._on_bye
        self._uas.on_ack_timeout = self._on_ack_timeout
        # aiosipua 0.7 answers 405 to MESSAGE and has no public way to add a method
        self._uas._handlers["MESSAGE"] = self._on_message  # noqa: SLF001
        if registrar is not None:
            registrar.attach(self._uas)
        self.calls: dict[str, Call] = {}
        self.extensions: list[Extension] = []
        """The extensions registered with other servers (:meth:`register`)."""
        self._outgoing = Outgoing(transport)
        self.profiles: dict[str, SipPeerProfile] = profiles if profiles is not None else {}
        self._tasks: set[asyncio.Task[None]] = set()
        # Calls whose answer is under way: a second answer (another phone) is refused.
        self._answering: set[str] = set()

    async def start(self) -> None:
        """Bind the transport and listen."""
        await self._uas.start()
        port = self.transport.local_addr[1]
        udp = self.transport._udp_transport  # noqa: SLF001
        if port == 0 and udp is not None:
            port = udp.get_extra_info("sockname")[1]
        self._uas.advertised_addr = (self.advertise, port)

    def register(
        self, account: ExtensionAccount, *, on_change: Callable[[Extension], None] | None = None
    ) -> Extension:
        """Be an extension of another SIP server, whose calls to it then ring here.

        Once the server is started. It registers in its own time, and stays registered until
        :meth:`unregister` or :meth:`stop`: ``on_change`` hears of every change of its ``state``.
        """
        if self.transport._udp_transport is None:  # noqa: SLF001
            msg = "start the call server before registering with another"
            raise RuntimeError(msg)
        extension = Extension(account, self.transport, self._client(), on_change=on_change)
        if account.device is not None:
            self._outgoing.documents[extension.call_id] = account.device.document
        self.extensions.append(extension)
        extension.start()
        return extension

    def _client(self) -> SipUAC:
        """Return what sends our own requests and hears their answers, made when first needed."""
        if self._uas.uac is None:
            self._uas.uac = SipUAC(
                self._outgoing,  # type: ignore[arg-type]  # all a UAC uses of a transport
                advertised_addr=self._uas.advertised_addr,
            )
        return self._uas.uac

    async def unregister(self, extension: Extension) -> None:
        """Leave the server of an extension: its calls no longer come."""
        self.extensions.remove(extension)
        await extension.stop()
        self._outgoing.documents.pop(extension.call_id, None)

    async def stop(self) -> None:
        """Hang up what is answered, refuse what rings, leave other servers, and stop listening."""
        for call in list(self.calls.values()):
            if call.state is CallState.ENDED:
                continue
            if call.state is CallState.ANSWERED and call._incoming is not None:  # noqa: SLF001
                call._incoming.hangup()  # noqa: SLF001
            elif call.state is CallState.RINGING and call._incoming is not None:  # noqa: SLF001
                call._incoming.reject(480, "Temporarily Unavailable")  # noqa: SLF001
            await self._end(call, EndReason.STOPPED)
        await asyncio.gather(*(self.unregister(extension) for extension in list(self.extensions)))
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        await self._uas.stop()
        self._uas.uac = None  # it has the address we had

    def current(self, door: str) -> Call | None:
        """Return the call of a door station that has not ended, if any."""
        for call in self.calls.values():
            if call.door == door and call.state is not CallState.ENDED:
                return call
        return None

    async def answer(self, call_id: str, *, video: VideoAnswer | None = None) -> Call:
        """Answer a ringing call: 200 OK, and the microphone ready to talk.

        ``video`` says whether this call receives the door's video (the server's ``video`` when
        None). A video that cannot start (its source not installed, no port) leaves the call
        answered without it: ``call.receives_video`` tells.
        """
        call = self._live(call_id, CallState.RINGING)
        incoming = call._incoming  # noqa: SLF001
        offer = incoming.sdp_offer if incoming is not None else None
        remote_audio = offer.rtp_address if offer is not None else None
        if incoming is None or offer is None or remote_audio is None:
            msg = f"Call {call_id} has no audio to answer"
            raise CallError(msg)
        payload_type = _first_g711(offer)
        if payload_type is None:
            incoming.reject(488, "Not Acceptable Here")
            await self._end(call, EndReason.REJECTED)
            msg = "The door station offers no G.711: enable only G.711 in its SIP audio settings"
            raise CallError(msg)
        if call_id in self._answering:
            msg = f"Call {call_id} is already being answered"
            raise CallError(msg)
        self._answering.add(call_id)
        profile = self.profiles.get(call.door, SipPeerProfile())
        sound = self._sound_of(call, remote_audio[0], payload_type, profile)
        try:
            microphone, video_call, feed = await self._answer_media(
                call,
                incoming,
                offer,
                remote_audio,
                payload_type,
                profile,
                sound,
                self.video_answer if video is None else video,
            )
        finally:
            self._answering.discard(call_id)
        call.microphone = microphone
        call.sound = sound
        call._video = video_call  # noqa: SLF001
        call._video_feed = feed  # noqa: SLF001
        call.state = CallState.ANSWERED
        call.answered_at = time.monotonic()
        if video_call is not None:
            video_call.request_keyframe()
        _LOGGER.info("Answered call %s of door station %s", call.id, call.door)
        self._notify(call)
        return call

    async def _answer_media(
        self,
        call: Call,
        incoming: IncomingCall,
        offer: SdpMessage,
        remote_audio: tuple[str, int],
        payload_type: int,
        profile: SipPeerProfile,
        sound: RtpReceiver | None,
        video: VideoAnswer,
    ) -> tuple[AudioSender, VideoCallSession | None, CallVideo | None]:
        """Start media, accept the answer if the visitor is still there, and clean up on failure."""
        microphone = AudioSender(
            remote_audio,
            payload_type,
            packet=profile.packet,
            local=(self.rtp_host, 0),
            received=sound.received if sound is not None else None,
            ports=self._ports,
        )
        video_call: VideoCallSession | None = None
        feed: CallVideo | None = None
        try:
            try:
                await microphone.start()
            except NoFreePort as err:
                msg = f"Call {call.id} cannot be answered: {err.strerror}"
                raise CallError(msg) from err
            source = profile.video_source or self.video_source
            if (received := await self._video_of(call, offer, video, source)) is not None:
                video_call, feed = received
            if call.state is CallState.RINGING:
                answer = _answer(
                    offer,
                    self.advertise,
                    microphone.local_port,
                    payload_type,
                    profile.packet,
                    receive=sound is not None,
                    video_port=video_call.local_rtp_port if video_call is not None else None,
                    video_rtcp_port=video_call.local_rtcp_port if video_call is not None else None,
                )
                incoming.accept(answer)
        except BaseException:
            await microphone.close()
            if video_call is not None:
                await video_call.close()
            raise
        if call.state is not CallState.RINGING:
            await microphone.close()
            if video_call is not None:
                await video_call.close()
            msg = f"Call {call.id} ended before it was answered"
            raise CallError(msg)
        return microphone, video_call, feed

    async def reject(self, call_id: str, code: int = 486) -> Call:
        """Refuse a ringing call; with 486 the door shows "busy"."""
        call = self._live(call_id, CallState.RINGING)
        if call._incoming is not None:  # noqa: SLF001
            call._incoming.reject(code)  # noqa: SLF001
        await self._end(call, EndReason.REJECTED)
        return call

    async def hangup(self, call_id: str) -> Call:
        """Hang up an answered call (BYE)."""
        call = self._live(call_id, CallState.ANSWERED)
        if call._incoming is not None:  # noqa: SLF001
            call._incoming.hangup()  # noqa: SLF001
        await self._end(call, EndReason.HUNG_UP)
        return call

    def send_digit(self, call_id: str, digit: str) -> None:
        """Press a key of the phone during an answered call (SIP INFO): ``#`` asks to open the door.

        For a call of another server (:meth:`register`): an indoor station then opens the door of who
        calls, says the Asterisk guide of the Hikvision Doorbell add-on; never tried on one here. Nothing
        says whether it did. A door station of your own is opened by ``hik.door_station.open_door()``.
        """
        if len(digit) != 1 or digit not in DIGITS:
            msg = f"a key is one of {DIGITS}"
            raise ValueError(msg)
        incoming = self._live(call_id, CallState.ANSWERED)._incoming  # noqa: SLF001
        if incoming is None:
            return
        self._client().send_info(
            incoming.dialog,
            f"Signal={digit}\r\nDuration={DIGIT_MILLISECONDS}\r\n",
            "application/dtmf-relay",
            incoming.source_addr,
        )

    def _sound_of(
        self, call: Call, media_host: str, payload_type: int, profile: SipPeerProfile
    ) -> RtpReceiver | None:
        """Return the door's sound of a call, handed to ``on_audio``; None without it.

        It comes from the address of the door's SDP, which is the one it calls from, read by
        the parser of the door's profile, or the server's.
        """
        on_audio = self._on_audio
        if on_audio is None:
            return None
        return RtpReceiver(
            {call.door, media_host},
            payload_type,
            lambda packet: on_audio(call, packet.payload),
            parse=self._parser_of(call, profile),
        )

    def _parser_of(self, call: Call, profile: SipPeerProfile) -> ParseRtp:
        """Return the parser a door's profile chooses; the server's when it is not installed.

        The call matters more than the parser: one that cannot load leaves it to the server's.
        """
        chosen = profile.rtp_parser
        if chosen is None:
            return self._parse_rtp
        if chosen not in self._parsers:
            try:
                self._parsers[chosen] = chosen.load()
            except MissingExtra as err:
                _LOGGER.warning(
                    "Call %s reads its sound with %s, not %s: %s",
                    call.id,
                    self.rtp_parser.value,
                    chosen.value,
                    err,
                )
                return self._parse_rtp
        return self._parsers[chosen]

    async def _video_of(
        self, call: Call, offer: SdpMessage, video: VideoAnswer, source: VideoSource
    ) -> tuple[VideoCallSession, CallVideo] | None:
        """Start the video receiver of ``source`` when asked to and the offer carries H.264.

        A receiver that cannot start leaves the call without video: the call matters more.
        """
        if video is not VideoAnswer.RECEIVE:
            return None
        offered = offer.video
        remote_rtp = offer.video_rtp_address
        codec = _first_h264(offer)
        if offered is None or offered.port == 0 or remote_rtp is None or codec is None:
            return None
        payload_type, fmtp = codec
        remote_rtcp = _rtcp_address(offered, remote_rtp)
        sources = {call.door, remote_rtp[0]}
        on_video = self._on_video
        receiver: VideoCallSession | None = None
        try:
            require(source.extra)
            # Imported here: each source needs PyAV, and aiortc too, which a call without
            # video does not load
            from aiohikvision.sip import call_video  # noqa: PLC0415

            feed = call_video.CallVideo(lambda: receiver.request_keyframe() if receiver is not None else None)

            def deliver(item: VideoItem) -> None:
                """Hand a picture to the call's viewers, then to the server's ``on_video``."""
                feed.take(item)
                if on_video is not None:
                    on_video(call, item)

            receiver = await self._start_video(
                source, remote_rtp, remote_rtcp, sources, payload_type, fmtp, deliver
            )
        except (MissingExtra, OSError) as err:
            _LOGGER.warning("Call %s is answered without its video: %s", call.id, err)
            return None
        return receiver, feed

    async def _start_video(
        self,
        source: VideoSource,
        remote_rtp: tuple[str, int],
        remote_rtcp: tuple[str, int],
        sources: set[str],
        payload_type: int,
        fmtp: str,
        deliver: Callable[[VideoItem], None],
    ) -> VideoCallSession:
        """Open the receiver of a video source."""
        receiver: VideoCallSession
        if source is VideoSource.PYAV:
            from aiohikvision.sip.video_pyav import PyAvVideoCall  # noqa: PLC0415

            receiver = PyAvVideoCall(
                self.rtp_host, remote_rtp, remote_rtcp, sources, payload_type, fmtp, deliver, self._ports
            )
        else:
            from aiohikvision.sip.video import AiortcVideoCall  # noqa: PLC0415

            receiver = AiortcVideoCall(
                self.rtp_host, remote_rtp, remote_rtcp, sources, payload_type, deliver, self._ports
            )
        await receiver.start()
        return receiver

    def _live(self, call_id: str, state: CallState) -> Call:
        """Return the call of ``call_id`` if it is in ``state``; raise :class:`CallError` if not."""
        call = self.calls.get(call_id)
        if call is None or call.state is not state:
            msg = f"Call {call_id} is not {state.value}"
            raise CallError(msg)
        return call

    def _on_invite(self, incoming: IncomingCall) -> None:
        """Ring a new call (180), or answer busy (486) to a door already in a call.

        An INVITE of a call that has not ended is the door sending it again, because our answer
        was lost on the way (UDP): the call stays the one it was, and it hears its 180 again.
        """
        door = incoming.source_addr[0]
        known = self.calls.get(incoming.call_id)
        if known is not None and known.state is not CallState.ENDED and known._incoming is not None:  # noqa: SLF001
            self._repeated_invite(known, known._incoming)  # noqa: SLF001
            return
        callee = parse_uri(incoming.invite.uri).user or ""
        if self._busy(door, callee):
            _LOGGER.info("Door station %s called again during a call: busy", door)
            incoming.reject(486)
            return
        caller = parse_address(incoming.invite.get_header("from") or "")
        call = Call(
            id=incoming.call_id,
            door=door,
            callee=callee,
            caller=caller.display_name or caller.uri.user or door,
            _incoming=incoming,
        )
        self.calls[call.id] = call
        incoming.ringing()
        _LOGGER.info("Door station %s calls %s", door, call.callee)
        self._notify(call)

    def _busy(self, door: str, callee: str) -> bool:
        """Tell whether a door is in a call; another server has one for each extension."""
        several = door in self.transport.servers.values()
        return any(
            call.door == door and call.state is not CallState.ENDED and (not several or call.callee == callee)
            for call in self.calls.values()
        )

    def _repeated_invite(self, call: Call, original: IncomingCall) -> None:
        """Keep a call on its first INVITE when the door sends that INVITE again.

        aiosipua takes every INVITE of a dialog not yet confirmed for a new call, and files the
        new one under the Call-ID in place of the first: the ACK, BYE and CANCEL that follow
        would then reach a call we never answered. The first goes back in its place, and the
        door hears again what it last heard: 180 while it rings (an answered call's 200 is
        resent by aiosipua until the ACK comes).
        """
        self._uas._calls[call.id] = original  # noqa: SLF001
        _LOGGER.debug("Door station %s sent the INVITE of call %s again", call.door, call.id)
        if call.state is CallState.RINGING:
            original.ringing()

    def _on_cancel(self, request: SipRequest, _addr: tuple[str, int]) -> None:
        """End a ringing call the door stopped ringing."""
        call = self.calls.get(request.call_id or "")
        if call is not None and call.state is CallState.RINGING:
            self._end_now(call, EndReason.CANCELLED)

    def _on_bye(self, incoming: IncomingCall, _request: SipRequest) -> None:
        """End a call the door hung up, unless it already ended."""
        call = self.calls.get(incoming.call_id)
        if call is not None and call.state is not CallState.ENDED:
            self._end_now(call, EndReason.DOOR_HUNG_UP)

    def _on_ack_timeout(self, incoming: IncomingCall) -> None:
        """End as lost an answered call the door never confirmed with an ACK."""
        call = self.calls.get(incoming.call_id)
        if call is not None and call.state is CallState.ANSWERED:
            self._end_now(call, EndReason.LOST)

    def _on_message(self, request: SipRequest, addr: tuple[str, int]) -> None:
        """Take the door's ``<locknumXML>`` MESSAGE: in its own dialog or not, it is about its call."""
        self.transport.send_reply(response(request, 200, "OK"))
        found = _LOCK_NUM.search(request.body)
        call = self.calls.get(request.call_id or "") or self.current(addr[0])
        if found is not None and call is not None:
            call.lock_count = int(found.group(1))
            self._notify(call)

    def _end_now(self, call: Call, reason: EndReason) -> None:
        """End a call from a callback of the SIP stack, which cannot wait."""
        call.state = CallState.ENDED
        call.end_reason = reason
        call.ended_at = time.monotonic()
        call.sound = None
        media = [call.microphone, call._video]  # noqa: SLF001
        call.microphone = None
        call._video = None  # noqa: SLF001
        _end_video(call)
        for item in media:
            if item is not None:
                task = asyncio.get_running_loop().create_task(item.close())
                self._tasks.add(task)
                task.add_done_callback(self._tasks.discard)
        _LOGGER.info("Call %s of door station %s ended: %s", call.id, call.door, reason.value)
        self._notify(call)

    async def _end(self, call: Call, reason: EndReason) -> None:
        """End a call on our command, closing its media before saying so.

        The call is ENDED before the first await: a BYE or CANCEL of the door that comes while
        the media close finds it ended, and neither changes the reason nor notifies again.
        """
        call.state = CallState.ENDED
        call.end_reason = reason
        call.ended_at = time.monotonic()
        call.sound = None
        media = [call.microphone, call._video]  # noqa: SLF001
        call.microphone = None
        call._video = None  # noqa: SLF001
        _end_video(call)
        try:
            for item in media:
                if item is not None:
                    await item.close()
        finally:
            _LOGGER.info("Call %s of door station %s ended: %s", call.id, call.door, reason.value)
            self._notify(call)

    def _notify(self, call: Call) -> None:
        """Tell ``on_change`` that a call changed, forgetting the oldest ended calls first."""
        if call.state is CallState.ENDED:
            self._forget_old_calls()
        if self._on_change is not None:
            self._on_change(call)

    def _forget_old_calls(self) -> None:
        """Keep the latest ended calls only (KEPT_ENDED_CALLS): a door rings for years."""
        ended = [key for key, call in self.calls.items() if call.state is CallState.ENDED]
        for key in ended[: max(0, len(ended) - KEPT_ENDED_CALLS)]:
            del self.calls[key]


def _first_g711(offer: SdpMessage) -> int | None:
    """Return the first G.711 payload type the door offers, in its order of preference."""
    audio = offer.audio
    if audio is None:
        return None
    for codec in audio.codecs:
        if codec.payload_type in G711:
            return int(codec.payload_type)
    return None


def _first_h264(offer: SdpMessage) -> tuple[int, str] | None:
    """Return the first sendable H.264 format in the offer, in its preference order."""
    video = offer.video
    if video is None or video.direction not in {"sendrecv", "sendonly"}:
        return None
    for codec in video.codecs:
        if codec.encoding_name.lower() == "h264" and codec.clock_rate == VIDEO_CLOCK_RATE:
            return int(codec.payload_type), codec.fmtp or ""
    return None


def _rtcp_address(video: MediaDescription, remote_rtp: tuple[str, int]) -> tuple[str, int]:
    """Resolve the peer's RTCP endpoint from the video media attributes or RTP default."""
    if "rtcp-mux" in video.attributes:
        return remote_rtp
    values = video.attributes.get("rtcp", [])
    if values:
        parts = values[0].split()
        try:
            port = int(parts[0])
        except (IndexError, ValueError):
            port = remote_rtp[1] + 1
        if len(parts) >= RTCP_ADDRESS_FIELDS and parts[1] == "IN" and parts[2] in {"IP4", "IP6"}:
            return parts[3], port
        return remote_rtp[0], port
    return remote_rtp[0], remote_rtp[1] + 1


def _answer(
    offer: SdpMessage,
    address: str,
    port: int,
    payload_type: int,
    packet: PacketTime,
    *,
    receive: bool,
    video_port: int | None = None,
    video_rtcp_port: int | None = None,
) -> SdpMessage:
    """Build the media answer: G.711 and optional receive-only H.264 video."""
    events = [
        c for c in (offer.audio.codecs if offer.audio else []) if c.encoding_name.lower() == "telephone-event"
    ]
    telephone_event = int(events[0].payload_type) if events else 101
    answer, _ = negotiate_sdp(
        offer,
        address,
        port,
        supported_codecs=[payload_type],
        dtmf_payload_type=telephone_event,
        ptime=packet.milliseconds,
    )
    if answer.audio is not None:
        for direction in _DIRECTIONS:
            answer.audio.attributes.pop(direction, None)
        answer.audio.attributes["sendrecv" if receive else "sendonly"] = []
        answer.audio.attributes["ptime"] = [str(packet.milliseconds)]
    if video_port is not None and video_rtcp_port is not None:
        video_answer, _ = negotiate_video_sdp(
            offer,
            address,
            video_port,
            supported_video_codecs=["H264"],
        )
        video = video_answer.video
        index = next((i for i, media in enumerate(offer.media) if media is offer.video), None)
        if video is not None and index is not None:
            for direction in _DIRECTIONS:
                video.attributes.pop(direction, None)
            video.attributes["recvonly"] = []
            address_type = "IP6" if ":" in address else "IP4"
            video.attributes["rtcp"] = [f"{video_rtcp_port} IN {address_type} {address}"]
            answer.media[index] = video
    return answer


def _end_video(call: Call) -> None:
    """End the viewers of a call's video: the call is over."""
    feed, call._video_feed = call._video_feed, None  # noqa: SLF001
    if feed is not None:
        feed.end()
