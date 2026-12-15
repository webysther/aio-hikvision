"""Talking through a device over port 8000, for those without the two-way audio of ISAPI.

:class:`VoiceTalk` is the :class:`~aiohikvision.services.intercom.talk.TwoWayAudio` of this port: the
same calls, pace and endings, so that whoever talks does not know which of the two it got::

    channel = await read_voice_channel(link)
    if channel is not None:
        talk = VoiceTalk(link, channel, on_end)
        await talk.open()
        await talk.play(greeting)  # or talk.send(frame), as a person speaks
        await talk.close(TalkEnd.STOPPED)

The sound goes both ways on one connection: the device sends what its microphone hears from the moment
the voice opens. It goes to ``on_sound``, or nowhere; it is never logged nor kept. Neither way is
encrypted.
"""

from __future__ import annotations

import asyncio
from contextlib import suppress
from typing import TYPE_CHECKING, Final

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.link import UPLOAD_BACKLOG
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.sdk.frames import Status
from aiohikvision.sdk.statuses import fault_of
from aiohikvision.sdk.voice_frames import (
    G711_NAMES,
    VoiceCommand,
    codec_question,
    pack_sound,
    read_codec,
    read_sound,
    voice_request,
)
from aiohikvision.services._untried import untried
from aiohikvision.services.intercom.talk import TalkChannel, TalkError, TwoWayAudio

if TYPE_CHECKING:
    from collections.abc import Callable

    from aiohikvision.sdk.link import SdkLink
    from aiohikvision.sdk.session import Channel
    from aiohikvision.services.intercom.talk import TalkEnd

_LOGGER = scrubbed_logger(__name__)

SILENT_FOR: Final = 30.0
"""Seconds without a packet of the device after which the voice is lost, as for the SDK: a device sends
its microphone all along, silence included, and one unplugged never closes the connection."""


async def read_voice_channel(link: SdkLink, channel: int = 1) -> TalkChannel | None:
    """Read the codec of a voice channel; None unless it is G.711, the only one the library sends.

    ``channel`` is from 1. A device that refuses the question gets None too: the SDK then sends G.722.
    One known to take G.711 all the same can be talked to: give :class:`VoiceTalk` its channel.
    """
    status, body = await link.command(VoiceCommand.CODEC, codec_question(channel))
    codec = read_codec(body) if status == Status.OK else None
    if codec in G711_NAMES:
        return TalkChannel(str(channel), G711_NAMES[codec])
    _LOGGER.debug(
        "%s has no G.711 voice on port 8000: status %#x, codec %s", link.endpoint.host, status, codec
    )
    return None


class _Voice:
    """The open connection of a voice, used as the :class:`~aiohikvision.isapi.wire.link.Upload` of a talk."""

    def __init__(self, channel: Channel, on_sound: Callable[[bytes], None] | None) -> None:
        """Take the connection the device answered on."""
        self._channel = channel
        self._on_sound = on_sound
        # The end of the last sound written, shorter than a packet: it leaves with what comes next
        self._rest = b""

    def write(self, sound: bytes) -> bool:
        """Send sound; False when it was dropped, because the device lags or is gone."""
        packets, rest = pack_sound(self._rest + sound)
        if not self._channel.write(packets, UPLOAD_BACKLOG):
            return False
        self._rest = rest
        return True

    async def wait_closed_by_device(self) -> None:
        """Hand on what the microphone hears; return once the device closes the voice, or falls silent."""
        with suppress(HikvisionError, TimeoutError):
            while True:
                sound = read_sound(await self._channel.receive(SILENT_FOR))
                if sound and self._on_sound is not None:
                    self._on_sound(sound)

    def close(self) -> None:
        """Close the connection: the device ends the voice, as when the SDK stops it."""
        self._channel.close()


class VoiceTalk(TwoWayAudio):
    """One open voice on a device through port 8000: its speaker plays what is sent."""

    link: SdkLink

    def __init__(
        self,
        link: SdkLink,
        channel: TalkChannel,
        on_end: Callable[[TalkEnd], None],
        on_sound: Callable[[bytes], None] | None = None,
    ) -> None:
        """Prepare a voice on a channel (:func:`read_voice_channel`); ``on_end`` hears why it ended.

        ``on_sound`` gets what the device's microphone hears, in the channel's codec, as it comes: it
        must not raise. Without it, that sound is dropped unread.
        """
        super().__init__(link, channel, on_end)
        self._on_sound = on_sound

    @untried
    async def open(self) -> None:
        """Open the voice: the speaker and the microphone of the device, at once."""
        host = self.link.endpoint.host
        try:
            status, _, channel = await self.link.open_channel(
                VoiceCommand.TALK, voice_request(int(self.channel.channel_id)), changes=True
            )
            if (fault := fault_of(status)) is not None:
                channel.close()
                raise fault
        except HikvisionError as err:
            _LOGGER.debug("The voice did not open on %s: %r", host, err)
            msg = "talk_failed"
            raise TalkError(msg) from err
        self._upload = _Voice(channel, self._on_sound)
        self._watch = asyncio.get_running_loop().create_task(self._watch_device(self._upload))

    async def _release(self) -> None:
        """Do nothing more: closing its connection is all the device needs."""


__all__ = ["SILENT_FOR", "VoiceTalk", "read_voice_channel"]
