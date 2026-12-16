"""A stand-in for ``hikconnect.talk``: a :class:`Talk`, and the numbers of the codecs."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, Self

from aiohikvision.errors import HikvisionError
from aiohikvision.models.talk import TalkCodec
from aiohikvision.shim.hikconnect.exceptions import StreamError

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator
    from types import TracebackType

    from aiohikvision.cloud.app.talk import CloudTalk

CODECS: Final = tuple((codec.value, codec.code) for codec in TalkCodec)
"""The name and the number of each codec."""
CODEC_NAMES: Final = {number: name for name, number in CODECS}
DEFAULT_CODEC: Final = TalkCodec.G711_ULAW.code


class Talk:
    """An open talk. ``HikConnect.talk()`` gives it."""

    def __init__(self, talk: CloudTalk) -> None:
        """Speak through a talk of the library."""
        self._talk = talk
        self.codec: int = talk.codec.code
        """The number of the codec of both sides, which the device chose."""

    @property
    def codec_name(self) -> str:
        """The name of the codec."""
        return CODEC_NAMES[self.codec]

    async def send(self, audio: bytes) -> None:
        """Send a packet of sound at once, encoded in ``codec``: 20 ms each, one every 20 ms."""
        try:
            await self._talk.send(audio)
        except HikvisionError as err:
            raise StreamError(str(err)) from err

    async def received(self) -> AsyncGenerator[bytes]:
        """Give what the device hears, encoded in ``codec``, until the talk ends."""
        try:
            async for sound in self._talk.received():
                yield sound
        except HikvisionError as err:
            raise StreamError(str(err)) from err

    async def close(self) -> None:
        """End the talk."""
        await self._talk.close()

    async def __aenter__(self) -> Self:
        """Use it in ``async with``."""
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """End the talk."""
        await self.close()
