"""The sound of a door in a browser over WebRTC, both ways: what a page does with one RTCPeerConnection.

The page makes the offer, with its microphone, and :class:`BrowserSound` the answer. The sound stays
the door's G.711, which every browser speaks (RFC 7874): it is passed on, never encoded again.

In a call over SIP::

    browser = BrowserSound(call.microphone.codec, on_sound=call.push)
    answer = await browser.answer(offer)  # to the page: {type: "answer", sdp: answer}
    ...
    browser.play(sound)  # from the CallServer's on_audio

Outside one, through the speaker of the door::

    talk = await door.talk(on_end, on_sound=lambda sound: browser.play(sound))
    browser = BrowserSound(talk.codec, on_sound=talk.send)

The picture goes another way: ``camera.live()`` and ``call.watch()`` give it as WebCodecs takes it.
It needs aiortc (the ``[webrtc]`` extra).
"""

from __future__ import annotations

import asyncio
import fractions
import logging
from collections import deque
from typing import TYPE_CHECKING, Final, cast

from aiohikvision._extras import require

require("webrtc")

from aiortc import (  # noqa: E402  # after the check of the extra that installs it
    MediaStreamTrack,
    RTCConfiguration,
    RTCPeerConnection,
    RTCRtpSender,
    RTCSessionDescription,
)
from aiortc.mediastreams import MediaStreamError  # noqa: E402
from aiortc.sdp import candidate_from_sdp  # noqa: E402
from av import Packet  # noqa: E402

from aiohikvision.media import g711  # noqa: E402

if TYPE_CHECKING:
    from collections.abc import Callable, Coroutine, Sequence

    from aiortc import RTCIceServer
    from av import AudioFrame
    from av.stream import Stream

_LOGGER = logging.getLogger(__name__)

LAWS: Final = {"G.711ulaw": (g711.PCMU, "audio/PCMU"), "G.711alaw": (g711.PCMA, "audio/PCMA")}
"""The payload type and the MIME type of each law, by its name in ISAPI and in ``AudioSender.codec``."""
MAX_WAITING: Final = 100
"""Frames of the door kept for the browser (2 s): past them the oldest are dropped."""
SILENT_GAP: Final = 1600
"""Samples (200 ms) past which a pause of the door counts as silence on the browser's clock; below, it is
the network's delay, which the browser makes up for (a door's packets come up to about 100 ms late)."""
_CANDIDATE: Final = "candidate:"


class _DoorTrack(MediaStreamTrack):
    """The door's sound as a track: the frames as they come, with the time they were heard at."""

    kind = "audio"

    def __init__(self) -> None:
        """Start without a sound."""
        super().__init__()
        self._frames: deque[bytes] = deque(maxlen=MAX_WAITING)
        self._arrived = asyncio.Event()
        self._started: float | None = None
        self._samples = 0

    def push(self, frame: bytes) -> None:
        """Queue 20 ms of sound."""
        self._frames.append(frame)
        self._arrived.set()

    async def recv(self) -> Packet[Stream]:
        """Return the next frame, encoded as it came, once there is one."""
        while not self._frames:
            self._arrived.clear()
            await self._arrived.wait()
        now = asyncio.get_running_loop().time()
        if self._started is None:
            self._started = now
        elapsed = round((now - self._started) * g711.RATE)
        if elapsed - self._samples > SILENT_GAP:
            self._samples = elapsed
        packet = Packet(self._frames.popleft())
        packet.pts = self._samples
        packet.time_base = fractions.Fraction(1, g711.RATE)
        self._samples += g711.FRAME_SAMPLES
        return packet


class BrowserSound:
    """One browser that hears a door and talks to it, over WebRTC."""

    def __init__(
        self,
        codec: str = "G.711ulaw",
        on_sound: Callable[[bytes], None] | None = None,
        *,
        on_end: Callable[[], None] | None = None,
        ice_servers: Sequence[RTCIceServer] = (),
    ) -> None:
        """Speak the G.711 of the door, named as ``call.microphone.codec`` and ``talk.codec`` name it.

        ``on_sound`` gets what the browser's microphone hears, 20 ms at a time, in that G.711. A muted
        microphone sends silence, which is left out: a door station that plays something hears nothing.
        ``on_end`` is told when the browser goes away. ``ice_servers`` are aiortc's: none by default, so
        nothing leaves your network; a browser outside it needs one.
        """
        if codec not in LAWS:
            msg = f"G.711 expected ({', '.join(LAWS)}), not {codec}"
            raise ValueError(msg)
        self.codec = codec
        self._payload_type, self._mime_type = LAWS[codec]
        self._silence = bytes([g711.SILENCE[self._payload_type]])
        self._on_sound = on_sound
        self._on_end = on_end
        self._track = _DoorTrack()
        self._rest = b""
        self._heard = b""
        self._ended = False
        self._tasks: set[asyncio.Task[None]] = set()
        # Told of no server, aiortc would ask one of Google's for our address
        self._peer = RTCPeerConnection(RTCConfiguration(iceServers=list(ice_servers)))
        self._peer.on("track", self._hear)
        self._peer.on("connectionstatechange", self._state_changed)

    @property
    def connected(self) -> bool:
        """Whether the browser hears and is heard now."""
        return bool(self._peer.connectionState == "connected")

    async def answer(self, offer: str) -> str:
        """Return the SDP that answers the offer of a page, our addresses included.

        Raises :class:`ValueError` for an offer without sound, or from a browser that does not speak the
        door's G.711: nothing is left open then.
        """
        try:
            return await self._answer(offer)
        except BaseException:
            await self.close()
            raise

    async def _answer(self, offer: str) -> str:
        """Answer an offer with the door's sound in its own law, and no other codec."""
        line = self._peer.addTransceiver(self._track, "sendrecv")
        # Before the offer is taken: that is when aiortc settles the codecs
        line.setCodecPreferences(
            [
                codec
                for codec in RTCRtpSender.getCapabilities("audio").codecs
                if codec.mimeType == self._mime_type
            ]
        )
        await self._peer.setRemoteDescription(RTCSessionDescription(sdp=offer, type="offer"))
        if line.mid is None or line.stopped:
            msg = f"the offer has no sound in {self.codec}"
            raise ValueError(msg)
        await self._peer.setLocalDescription(await self._peer.createAnswer())
        return str(self._peer.localDescription.sdp)

    async def add_candidate(self, candidate: str, mid: str | None = None, line: int | None = None) -> None:
        """Take an address the page found after its offer: ``candidate``, ``sdpMid``, ``sdpMLineIndex``.

        An empty one says there are no more. A page that waits for its addresses before sending its
        offer has none to send.
        """
        if not candidate:
            await self._peer.addIceCandidate(None)
            return
        found = candidate_from_sdp(candidate.removeprefix(_CANDIDATE))
        found.sdpMid, found.sdpMLineIndex = mid, line
        await self._peer.addIceCandidate(found)

    def play(self, sound: bytes) -> None:
        """Send the browser what the door hears, in pieces of any size; nothing until it is connected."""
        if not self.connected:
            return
        sound = self._rest + sound
        whole = len(sound) - len(sound) % g711.FRAME_SAMPLES
        for start in range(0, whole, g711.FRAME_SAMPLES):
            self._track.push(sound[start : start + g711.FRAME_SAMPLES])
        self._rest = sound[whole:]

    async def close(self) -> None:
        """Leave the browser, and tell ``on_end`` once."""
        if self._ended:
            return
        self._ended = True
        self._track.stop()
        await self._peer.close()
        if self._on_end is not None:
            self._on_end()

    def _state_changed(self) -> None:
        """Leave a browser that went away."""
        if self._peer.connectionState in {"failed", "closed"}:
            self._start(self.close())

    def _hear(self, track: MediaStreamTrack) -> None:
        """Hand on the microphone of the browser."""
        if track.kind == "audio" and self._on_sound is not None:
            self._start(self._listen(track, self._on_sound))

    def _start(self, work: Coroutine[None, None, None]) -> None:
        """Do some work for a callback of aiortc, which does not wait for it."""
        task = asyncio.get_running_loop().create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _listen(self, track: MediaStreamTrack, on_sound: Callable[[bytes], None]) -> None:
        """Hand on each 20 ms of the microphone, until the browser stops it."""
        while True:
            try:
                heard = cast("AudioFrame", await track.recv())  # all a track of sound gives
            except MediaStreamError:
                return
            for frame in self._frames_of(heard):
                on_sound(frame)

    def _frames_of(self, heard: AudioFrame) -> list[bytes]:
        """Return the whole 20 ms frames so far, back in the door's G.711, without those of silence."""
        pcm = bytes(heard.planes[0])[: heard.samples * g711.SAMPLE_BYTES]
        self._heard += g711.encode(pcm, self._payload_type)
        whole = len(self._heard) - len(self._heard) % g711.FRAME_SAMPLES
        frames = g711.frames(self._heard[:whole], self._payload_type)
        self._heard = self._heard[whole:]
        return [frame for frame in frames if frame.strip(self._silence)]
