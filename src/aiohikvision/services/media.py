"""What a camera recorded, how its picture is set, and its PTZ."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.behaviours import SearchClock
from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.parsers.media import (
    DAYS,
    DOWNLOAD,
    IMAGE,
    PRIVACY_MASK,
    PTZ,
    RELAYED_IMAGE,
    SEARCH,
    TIME,
    days_document,
    download_document,
    image_resource,
    isapi_time,
    move_document,
    parse_days,
    parse_image,
    parse_presets,
    parse_search,
    search_document,
    wall_offset,
)
from aiohikvision.services._switch import switch

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    from aiohikvision.behaviours import Behaviours
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.media import ImageSetting, Preset, Recording

CHUNK: Final = 64 * 1024
"""Bytes of a download handed on at a time."""
CLIENT_ERRORS: Final = frozenset({400, 404, 501})
"""What a device without a calendar of recordings answers; a 500 is a busy one, raised."""


class Recordings:
    """The recordings of a device: which days have some, a search, a download."""

    def __init__(self, link: IsapiLink, behaviours: Behaviours) -> None:
        """Talk to the device through its link, the way its behaviours say."""
        self.link = link
        self.behaviours = behaviours
        self._offset: timedelta | None = None

    async def days(self, track: str, year: int, month: int) -> tuple[int, ...]:
        """Return the days of a month with recordings of a track; none when the device cannot say."""
        try:
            reply = await self.link.call("POST", DAYS.format(track=track), body=days_document(year, month))
        except Unsupported:
            return ()
        except DeviceRejected as err:
            if err.status in CLIENT_ERRORS:
                return ()
            raise
        return parse_days(reply.xml())

    async def search(self, track: str, start: datetime, end: datetime) -> tuple[Recording, ...]:
        """Return the recordings of a track that overlap a period, oldest first."""
        offset = await self._clock()
        found: dict[str, Recording] = {}
        while True:
            question = search_document(track, isapi_time(start, offset), isapi_time(end, offset), len(found))
            page, more = parse_search((await self.link.call("POST", SEARCH, body=question)).xml(), offset)
            fresh = {recording.uri: recording for recording in page if recording.uri not in found}
            found.update(fresh)
            if not more or not fresh:  # a device that pages without end stops here
                return tuple(sorted(found.values(), key=lambda recording: recording.start))

    async def download(self, recording: Recording) -> AsyncIterator[bytes]:
        """Yield a recorded file, a piece at a time, as the device sends it."""
        async with self.link.open_stream(DOWNLOAD, body=download_document(recording.uri)) as response:
            async for chunk in response.content.iter_chunked(CHUNK):
                yield chunk

    async def _clock(self) -> timedelta:
        """Return how far the device's clock of searches is ahead of UTC, read once."""
        if self.behaviours.search_clock is SearchClock.UTC:
            return timedelta(0)
        if self._offset is None:
            document = await self.link.read_xml(TIME, optional=True)
            local = document.text("localTime") if document is not None else None
            self._offset = wall_offset(local, datetime.now(UTC))
        return self._offset


class Image:
    """The picture of a camera: its settings, and its privacy mask."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def settings(self, channel: int = 1) -> tuple[ImageSetting, ...]:
        """Return each setting of a channel's picture, with its range or choices and its value."""
        for root in (IMAGE, RELAYED_IMAGE):
            path = root.format(channel=channel)
            capabilities = await self.link.read_xml(f"{path}/capabilities", optional=True)
            if capabilities is not None:
                return parse_image(capabilities, await self.link.read_xml(path, optional=True))
        return ()

    async def set(self, setting: ImageSetting, value: str | int, channel: int = 1) -> None:
        """Change one setting; the rest of its section is written back as the device has it."""
        for root in (IMAGE, RELAYED_IMAGE):
            path = f"{root.format(channel=channel)}/{image_resource(setting.section)}"
            text = await self.link.read_text(path, optional=True)
            if text is not None:
                document = RawDocument(text)
                document.set(setting.name, str(value))
                await self.link.write_xml(path, document.text)
                return
        msg = f"channel {channel} has no {setting.section} to set"
        raise Unsupported(msg)

    async def privacy_mask(self, channel: int = 1) -> bool | None:
        """Return whether the privacy mask hides parts of the picture; None without one."""
        document = await self.link.read_xml(PRIVACY_MASK.format(channel=channel), optional=True)
        return None if document is None else document.flag("enabled")

    async def set_privacy_mask(self, channel: int = 1, *, on: bool) -> None:
        """Turn the privacy mask on or off; its regions stay as they are."""
        await switch(self.link, PRIVACY_MASK.format(channel=channel), on=on)


class Ptz:
    """Pan, tilt, zoom and presets of the channels of a device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def presets(self, channel: int = 1) -> tuple[Preset, ...]:
        """Return the presets set on a channel."""
        return parse_presets(
            await self.link.read_xml(f"{PTZ.format(channel=channel)}/presets", optional=True)
        )

    async def goto(self, preset: int, channel: int = 1) -> None:
        """Turn a channel to a preset."""
        await self.link.write_xml(f"{PTZ.format(channel=channel)}/presets/{preset}/goto", "")

    async def move(self, channel: int = 1, *, pan: int = 0, tilt: int = 0, zoom: int = 0) -> None:
        """Move a channel on until told to stop: each speed from -100 to 100."""
        await self.link.write_xml(f"{PTZ.format(channel=channel)}/continuous", move_document(pan, tilt, zoom))

    async def stop(self, channel: int = 1) -> None:
        """Stop a channel's move."""
        await self.move(channel)
