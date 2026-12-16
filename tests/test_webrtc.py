"""The door's sound in a browser: aiortc plays the page, on loopback."""

from __future__ import annotations

import asyncio
import fractions
from typing import TYPE_CHECKING

import pytest
from aiortc import (
    AudioStreamTrack,
    RTCConfiguration,
    RTCPeerConnection,
    RTCRtpSender,
    RTCSessionDescription,
)
from aiortc.mediastreams import MediaStreamError
from av import AudioFrame

from aiohikvision import BrowserSound
from aiohikvision.media import g711
from aiohikvision.rtp.webrtc import SILENT_GAP, _DoorTrack

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable

    from aiortc import MediaStreamTrack

TONE = g711.tone(440, 1.0)


async def until(condition: Callable[[], object]) -> None:
    """Wait for a condition to hold."""
    async with asyncio.timeout(10):
        while not condition():  # noqa: ASYNC110 (polls state that no event announces)
            await asyncio.sleep(0.01)


class Microphone(AudioStreamTrack):
    """A microphone that hears a tone, or nothing while it is muted."""

    def __init__(self) -> None:
        """Start muted."""
        super().__init__()
        self.muted = True
        self.tone = TONE

    async def recv(self) -> AudioFrame:
        """Return 20 ms of it."""
        frame = await super().recv()
        assert isinstance(frame, AudioFrame)
        if not self.muted:
            frame.planes[0].update(self.tone[: frame.samples * 2])
        return frame


class Page:
    """A page with its RTCPeerConnection."""

    def __init__(self) -> None:
        """Open its microphone."""
        self.peer = RTCPeerConnection(RTCConfiguration(iceServers=[]))
        self.microphone = Microphone()
        self.heard = bytearray()
        self.listening: asyncio.Task[None] | None = None
        self.peer.on("track", self._track)

    def _track(self, track: MediaStreamTrack) -> None:
        self.listening = asyncio.get_running_loop().create_task(self._listen(track))

    async def _listen(self, track: MediaStreamTrack) -> None:
        while True:
            try:
                frame = await track.recv()
            except MediaStreamError:
                return
            assert isinstance(frame, AudioFrame)
            self.heard += bytes(frame.planes[0])[: frame.samples * 2]

    async def offer(self) -> str:
        """Return its offer, once it knows its addresses."""
        self.peer.addTrack(self.microphone)
        await self.peer.setLocalDescription(await self.peer.createOffer())
        return str(self.peer.localDescription.sdp)

    async def take(self, answer: str) -> None:
        """Take the answer."""
        await self.peer.setRemoteDescription(RTCSessionDescription(sdp=answer, type="answer"))

    async def close(self) -> None:
        """Leave."""
        await self.peer.close()
        if self.listening is not None:
            await self.listening


@pytest.fixture
async def page() -> AsyncIterator[Page]:
    """Give a page, closed in the end."""
    page = Page()
    yield page
    await page.close()


@pytest.mark.parametrize(
    ("codec", "payload_type", "name"),
    [("G.711ulaw", g711.PCMU, "PCMU/8000"), ("G.711alaw", g711.PCMA, "PCMA/8000")],
)
async def test_both_ways(page: Page, codec: str, payload_type: int, name: str) -> None:
    """The door's G.711 reaches the page as it is, and the page's microphone comes in it."""
    said: list[bytes] = []
    ends: list[None] = []
    browser = BrowserSound(codec, said.append, on_end=lambda: ends.append(None))
    browser.play(b"\x00" * 160)  # nobody is there yet: dropped
    answer = await browser.answer(await page.offer())
    assert name in answer
    assert "opus" not in answer.lower()
    assert browser.codec == codec
    await page.take(answer)
    await until(lambda: browser.connected)

    sound = g711.encode(TONE, payload_type)
    browser.play(sound[:500])  # pieces of any size
    browser.play(sound[500:])  # a second in all: the page keeps the last of it waiting for more
    await until(lambda: len(page.heard) >= 3200 * 2)
    assert bytes(page.heard[: 3200 * 2]) == g711.decode(sound[:3200], payload_type)

    assert said == []  # muted: a page's silence never reaches the door
    # What the law can say exactly: FFmpeg, which is the page's encoder here, rounds the rest its own way
    page.microphone.tone = g711.decode(sound, payload_type)
    page.microphone.muted = False
    await until(lambda: len(said) >= 3)
    assert said[1] == sound[:160]

    await browser.close()
    await browser.close()
    assert ends == [None]
    assert not browser.connected


async def test_the_page_that_leaves(page: Page) -> None:
    """Whoever made the sound hears that it is over."""
    over = asyncio.Event()
    browser = BrowserSound(on_end=over.set)
    await page.take(await browser.answer(await page.offer()))
    await until(lambda: browser.connected)
    await page.close()
    await asyncio.wait_for(over.wait(), 10)
    assert not browser.connected


async def test_the_addresses_that_come_after_the_offer(page: Page) -> None:
    """A page may send its offer at once and each address as it finds it (trickle ICE)."""
    offer = await page.offer()
    lines = offer.split("\r\n")
    late = [line.removeprefix("a=") for line in lines if line.startswith("a=candidate:")]
    assert late
    early = "\r\n".join(line for line in lines if not line.startswith(("a=candidate:", "a=end-of-")))
    browser = BrowserSound()
    await page.take(await browser.answer(early))
    for candidate in late:
        await browser.add_candidate(candidate, "0", 0)
    await browser.add_candidate("")
    await until(lambda: browser.connected)
    await browser.close()


async def test_no_server_is_asked_for_our_address() -> None:
    """Unless one is given, aiortc's default (a STUN server of Google's) is not used."""
    browser = BrowserSound()
    assert vars(browser._peer)["_RTCPeerConnection__configuration"].iceServers == []
    await browser.close()


async def test_an_offer_without_sound() -> None:
    """A page that asks for video or data only has nothing to hear."""
    peer = RTCPeerConnection(RTCConfiguration(iceServers=[]))
    peer.createDataChannel("chat")
    await peer.setLocalDescription(await peer.createOffer())
    browser = BrowserSound()
    with pytest.raises(ValueError, match="no sound"):
        await browser.answer(peer.localDescription.sdp)
    await peer.close()


async def test_an_offer_without_g711(page: Page) -> None:
    """Every browser speaks it: one that does not is told, and nothing is left open."""
    page.peer.addTrack(page.microphone)
    page.peer.getTransceivers()[0].setCodecPreferences(
        [codec for codec in RTCRtpSender.getCapabilities("audio").codecs if codec.mimeType == "audio/opus"]
    )
    await page.peer.setLocalDescription(await page.peer.createOffer())
    ends: list[None] = []
    browser = BrowserSound(on_end=lambda: ends.append(None))
    with pytest.raises(ValueError, match=r"no sound in G\.711ulaw"):
        await browser.answer(page.peer.localDescription.sdp)
    assert ends == [None]


def test_another_codec_is_refused() -> None:
    """The library speaks G.711 only."""
    with pytest.raises(ValueError, match="not Opus"):
        BrowserSound("Opus")


async def test_a_pause_of_the_door_is_a_silence(monkeypatch: pytest.MonkeyPatch) -> None:
    """A late packet keeps its place in the sound; a long pause moves the time on."""
    track = _DoorTrack()
    loop = asyncio.get_running_loop()
    now = [100.0]
    monkeypatch.setattr(loop, "time", lambda: now[0])
    times = []
    for waited in (0.0, 0.1, 0.02, 1.0):
        now[0] += waited
        track.push(b"\x00" * 160)
        packet = await track.recv()
        assert packet.time_base == fractions.Fraction(1, 8000)
        times.append(packet.pts)
    assert times[:3] == [0, 160, 320]
    assert times[3] == round(1.12 * 8000) > 480 + SILENT_GAP
    track.stop()
