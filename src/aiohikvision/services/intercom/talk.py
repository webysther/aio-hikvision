"""Two-way audio: the channel a device plays sound from Home Assistant on, and how to open it.

The device lists its channels at /ISAPI/System/TwoWayAudio/channels, each with the codec it
expects. Talking is close (a previous session may still hold the channel), open, then one
PUT of audioData whose body is the sound itself, raw G.711 for as long as the talk lasts.

The sound is passed on as it comes, already encoded in the channel's G.711 variant (a
browser sends it 20 ms at a time): no decoding, no transcoding. Recorded sound (a greeting) is
played with ``TwoWayAudio.play``, which sends it at the pace the speaker plays it.

The channel goes the other way too: a GET of the same audioData answers with what the microphone of
the device hears, raw G.711 for as long as the talk lasts. ``on_sound`` takes it.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final, Protocol

import aiohttp

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.isapi.wire.xmlview import XmlError, XmlNode
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import patch_and_verify

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiohikvision.isapi.wire.link import IsapiLink

_LOGGER = scrubbed_logger(__name__)

PATH = "/ISAPI/System/TwoWayAudio/channels"
AUDIO_CHANNELS: Final = "/ISAPI/System/Audio/channels"
CGI_SOUND: Final = "audio/basic"
"""How a camera of before ISAPI is told what the sound is: G.711 mu-law, 8000 samples a second (RFC 2046)."""
CGI_HEAR: Final = "/TwowayAudio/receiveData"
"""Where a camera of before ISAPI gives what its microphone hears; what it plays goes to another name."""
# The codecs the browser encodes; devices offering only others (G.726, AAC) get no microphone.
CODECS = ("G.711ulaw", "G.711alaw")
# G.711 is one byte a sample, 8000 samples a second.
G711_BYTES_PER_SECOND: Final = 8000
# What play() sends at a time: 20 ms, as a browser does.
PLAY_FRAME: Final = 160


@dataclass(frozen=True, slots=True)
class TalkChannel:
    """A two-way audio channel and the G.711 variant it expects."""

    channel_id: str
    """Its id in ``/ISAPI/System/TwoWayAudio/channels`` (``1`` on a door station)."""
    codec: str
    """The G.711 variant it expects, as the device writes it: ``G.711ulaw`` or ``G.711alaw``."""

    @property
    def path(self) -> str:
        """The ISAPI path of the channel."""
        return f"{PATH}/{seg(self.channel_id)}"


def parse_channels(document: XmlNode | None) -> TalkChannel | None:
    """Return the first channel with a G.711 codec.

    Its ``enabled`` is not looked at: devices report it false while nobody talks.
    """
    if document is None:
        return None
    for node in document.children("TwoWayAudioChannel"):
        channel_id = node.text("id")
        codec = node.text("audioCompressionType")
        if channel_id and codec in CODECS:
            return TalkChannel(channel_id, codec)
    return None


async def read(link: IsapiLink) -> TalkChannel | None:
    """Read the two-way audio channel to talk through; None without one.

    A camera of before ISAPI lists its sound channels only, and takes one codec (``audio/basic``).
    """
    if link.cgi:
        sound = await link.read_xml(AUDIO_CHANNELS, optional=True)
        return TalkChannel("1", CODECS[0]) if sound is not None and sound.first("AudioChannel") else None
    document = await link.read_xml(PATH, optional=True)
    channel = parse_channels(document)
    if channel is None:
        # Why a device gets no microphone: no answer, or channels with other codecs
        _LOGGER.debug(
            "%s has no G.711 two-way audio channel: %s",
            link.endpoint.host,
            "no answer"
            if document is None
            else [
                (node.text("id"), node.text("audioCompressionType"))
                for node in document.children("TwoWayAudioChannel")
            ],
        )
    return channel


def session_id(document: XmlNode | None) -> str | None:
    """Return the session some firmwares hand out on open; audioData then names it."""
    return document.text("sessionId") if document is not None else None


class TalkEnd(StrEnum):
    """Why a talk ended."""

    STOPPED = "stopped"
    """The person stopped it, or left the page."""
    REPLACED = "replaced"
    """Someone else started talking to the device."""
    DEVICE = "device"
    """The device closed the connection."""
    UNLOADED = "unloaded"
    """The owner of the talk went away."""


class TalkError(Exception):
    """The talk could not start; ``reason`` names why, for the person."""

    def __init__(self, reason: str) -> None:
        """Keep why the talk could not start."""
        super().__init__(reason)
        self.reason = reason


class SoundWay(Protocol):
    """What carries the sound of a talk: the upload of ISAPI, or the voice of port 8000."""

    def write(self, data: bytes, /) -> bool:
        """Send sound; False when it was dropped."""

    async def wait_closed_by_device(self) -> None:
        """Return once the device ends it."""

    def close(self) -> None:
        """End it."""


class TwoWayAudio:
    """One open two-way audio session on a device: its speaker plays what is sent."""

    def __init__(
        self,
        link: IsapiLink,
        channel: TalkChannel,
        on_end: Callable[[TalkEnd], None],
        *,
        switch_on: bool = False,
        on_sound: Callable[[bytes], None] | None = None,
    ) -> None:
        """Prepare a session on a channel; ``on_end`` hears why it ended.

        ``on_sound`` gets what the device's microphone hears, in the channel's codec, in pieces of any
        size as they come: it must not raise. Without it, that sound is not asked for. A device that
        refuses it is talked to all the same: :attr:`hearing` tells.

        ``switch_on``: the device plays nothing while the channel is marked off, so it is switched
        on first (``TalkChannelState.SWITCH_ON``).
        """
        self.link = link
        self._switch_on = switch_on
        self._on_sound = on_sound
        self._ear: asyncio.Task[None] | None = None
        self.hearing = False
        """Whether what the device's microphone hears comes to ``on_sound`` now."""
        self.channel = channel
        self._on_end = on_end
        self._upload: SoundWay | None = None
        self._watch: asyncio.Task[None] | None = None
        self._ended = False
        self.sent = 0
        self.dropped = 0

    @property
    def codec(self) -> str:
        """The G.711 variant the speaker takes."""
        return self.channel.codec

    @property
    def ended(self) -> bool:
        """Whether the session is over."""
        return self._ended

    async def open(self) -> None:
        """Close what a previous session may have left open, open the channel, then the body."""
        path = self.channel.path
        with suppress(HikvisionError):
            await self.link.call("PUT", f"{path}/close")
        try:
            if self._switch_on:
                await self._switch_channel_on()
            reply = await self.link.call("PUT", f"{path}/open")
            session = None
            if reply.body:
                with suppress(XmlError):
                    session = session_id(reply.xml())
            data_path = f"{path}/audioData" + (f"?sessionId={session}" if session else "")
            self._upload = upload = (
                await self.link.open_upload(data_path, content_type=CGI_SOUND)
                if self.link.cgi
                else await self.link.open_upload(data_path)
            )
        except HikvisionError as err:
            _LOGGER.debug("Two-way audio did not open on %s: %r", self.link.endpoint.host, err)
            with suppress(HikvisionError):
                await self.link.call("PUT", f"{path}/close")
            msg = "talk_failed"
            raise TalkError(msg) from err
        self._watch = asyncio.get_running_loop().create_task(self._watch_device(upload))
        if self._on_sound is not None:
            self._ear = asyncio.get_running_loop().create_task(
                self._hear(CGI_HEAR if self.link.cgi else data_path, self._on_sound)
            )

    async def _hear(self, path: str, on_sound: Callable[[bytes], None]) -> None:
        """Hand on what the device hears until the talk ends, or the device stops sending it."""
        try:
            async with self.link.open_stream(path) as response:
                self.hearing = True
                async for sound in response.content.iter_any():
                    on_sound(sound)
            _LOGGER.debug("%s stopped sending what it hears", self.link.endpoint.host)
        except (HikvisionError, aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.warning("What %s hears does not come: %r", self.link.endpoint.host, err)
        finally:
            self.hearing = False

    async def _switch_channel_on(self) -> None:
        """Switch the channel on when the device marks it off; it stays on afterwards."""
        channel = await self.link.read_xml(self.channel.path)
        if channel is not None and channel.flag("enabled") is False:
            await patch_and_verify(self.link, self.channel.path, {"enabled": "true"})
            _LOGGER.info("The two-way audio channel of %s was off: switched on", self.link.endpoint.host)

    async def _watch_device(self, upload: SoundWay) -> None:
        """End the talk (:attr:`TalkEnd.DEVICE`) when the device closes the upload itself."""
        await upload.wait_closed_by_device()
        # close() cancels this task as it ends the talk, so it never wakes to a talk already
        # ended; the check stays in case another way of ending it comes along.
        if not self._ended:  # pragma: no branch
            _LOGGER.debug("%s ended the two-way audio", self.link.endpoint.host)
            await self.close(TalkEnd.DEVICE)

    def send(self, frame: bytes) -> None:
        """Pass a frame of sound on; frames the device cannot take yet are dropped."""
        if self._upload is None or self._ended:
            return
        if self._upload.write(frame):
            self.sent += len(frame)
        else:
            self.dropped += len(frame)

    async def play(self, sound: bytes) -> None:
        """Play recorded sound, in the channel's G.711 variant, at the pace the speaker plays it.

        It goes 20 ms at a time on an absolute clock: sent all at once, it would fill the
        backlog of the upload and the rest would be dropped. Returns once the last frame is
        sent, or as soon as the talk ends. Not while someone talks: the two would interleave.
        """
        loop = asyncio.get_running_loop()
        start = loop.time()
        for index, offset in enumerate(range(0, len(sound), PLAY_FRAME)):
            due = start + index * PLAY_FRAME / G711_BYTES_PER_SECOND
            if (delay := due - loop.time()) > 0:
                await asyncio.sleep(delay)
            if self._ended:
                return
            self.send(sound[offset : offset + PLAY_FRAME])

    async def close(self, reason: TalkEnd) -> None:
        """End the talk once: the socket, then the channel on the device."""
        if self._ended:
            return
        self._ended = True
        if self._upload is not None:
            self._upload.close()
        if self._ear is not None:
            self._ear.cancel()
        if self._watch is not None and self._watch is not asyncio.current_task():
            self._watch.cancel()
        await self._release()
        _LOGGER.debug(
            "Two-way audio on %s ended (%s): %d bytes sent, %d dropped",
            self.link.endpoint.host,
            reason,
            self.sent,
            self.dropped,
        )
        self._on_end(reason)

    async def _release(self) -> None:
        """Close the channel on the device."""
        with suppress(HikvisionError):
            await self.link.call("PUT", f"{self.channel.path}/close")
