"""What a camera recorded, how its picture is set, what it writes over it, and its PTZ."""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections import deque
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.behaviours import SearchClock
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.models.media import PTZ_DIRECTIONS, PtzCapability, Recording
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import (
    DAYS,
    DOWNLOAD,
    IMAGE,
    PRIVACY_MASK,
    PTZ,
    RELAYED_IMAGE,
    SEARCH,
    TEXT_OVERLAYS,
    TIME,
    days_document,
    download_document,
    isapi_time,
    move_document,
    parse_days,
    parse_image,
    parse_presets,
    parse_search,
    parse_text_overlays,
    search_document,
    wall_offset,
)
from aiohikvision.services._switch import switch
from aiohikvision.services.settings.image import change
from aiohikvision.services.write import patch_and_verify

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable, Iterable

    from aiohikvision.behaviours import Behaviours
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.media import ImageSetting, Preset, TextOverlay

    Searcher = Callable[[str, datetime, datetime], Awaitable[tuple[Recording, ...]]]

OFFSET_TTL: Final = 3600
"""Seconds before the device clock is read again, to account for daylight saving changes."""
NOW_TOLERANCE: Final = timedelta(minutes=5)
"""How near the present a recording's end counts as now; a wall offset within twice this is
too small to tell the recording clock by."""
EVENT_TOLERANCE: Final = timedelta(minutes=1)
"""How far outside a recording an event time may fall and still count as recorded."""
EVENT_SPACING: Final = timedelta(minutes=1)
"""The least time between two event times remembered: a burst of events counts once."""
EVENTS_SPAN: Final = timedelta(hours=6)
"""How old a remembered event time may be and still help tell the recording clock."""
EVENTS_KEPT: Final = 20
"""How many event times are remembered."""
PAST_SEARCH_SECONDS: Final = 600
"""Seconds a search is kept, and shared when it covers only the past."""
RECENT_SEARCH_SECONDS: Final = 90
"""Seconds a search that reached the present is shared: newer recordings may have come since."""
FULL_SEARCH_SECONDS: Final = 600
"""Seconds before refreshing the full span instead of only its newest minutes."""
SEARCHES_KEPT: Final = 8
"""How many searches are kept to be shared."""
STEP_SPEED: Final = 50
"""The speed of a step of ``Ptz.step``, of -100 to 100: half, as the 0.1 buttons moved."""
STEP_SECONDS: Final = 0.5
"""How long a step of ``Ptz.step`` moves, as the 0.1 buttons did: a nudge, not a turn."""


def basis_of(newest_end: datetime | None, now: datetime, wall: timedelta) -> bool | None:
    """Tell real UTC from wall time when a recording end is near either present."""
    if newest_end is None or abs(wall) <= 2 * NOW_TOLERANCE:
        return None
    wall_is_later = wall > timedelta(0)
    earlier = now if wall_is_later else now + wall
    if newest_end > earlier + NOW_TOLERANCE:
        return not wall_is_later
    if newest_end >= earlier - NOW_TOLERANCE:
        return wall_is_later
    return None


def basis_from_events(found: Iterable[Recording], events: Iterable[datetime], wall: timedelta) -> bool | None:
    """Tell the recording clock from which side of its wall offset holds more event times."""
    if abs(wall) <= 2 * NOW_TOLERANCE:
        return None
    clips = tuple(found)

    def held(moment: datetime) -> bool:
        """Tell whether a moment falls in one of the recordings found, give or take ``EVENT_TOLERANCE``."""
        return any(item.start - EVENT_TOLERANCE <= moment <= item.end + EVENT_TOLERANCE for item in clips)

    utc_count = wall_count = 0
    for moment in events:
        utc, shifted = held(moment), held(moment + wall)
        utc_count += utc and not shifted
        wall_count += shifted and not utc
    if utc_count > 2 * wall_count:
        return True
    if wall_count > 2 * utc_count:
        return False
    return None


@dataclass(slots=True)
class _Searched:
    """A search :meth:`Recordings.recent_search` ran or runs, kept to be shared."""

    track: str
    """The track searched (``101``)."""
    start: datetime
    """The start of the span searched, in UTC."""
    end: datetime
    """The end of the span searched, in UTC."""
    wall: timedelta
    """The wall offset of the device the search's times were written with."""
    at: datetime
    """When the search began, in UTC: what was recorded later it cannot hold."""
    began: float
    """When the search began, in seconds of the monotonic clock (its age)."""
    full: float
    """When the span was last searched in full, in seconds of the monotonic clock: a search
    that only added the newest minutes keeps the one it was built on."""
    task: asyncio.Task[tuple[Recording, ...]]
    """The search, running or done."""

    def covers(self, track: str, start: datetime, end: datetime, wall: timedelta) -> bool:
        """Tell whether this search answers a span of a track searched with the same wall offset.

        A search that reached the time it ran covers any later end: what was recorded since is
        told by its age, not by its span.
        """
        until = self.end if self.end < self.at else datetime.max.replace(tzinfo=UTC)
        return self.track == track and self.wall == wall and self.start <= start and end <= until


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
        self._offset_at = 0.0
        self._utc_basis: bool | None = None
        self._fixed_basis: bool | None = None
        self._basis_tried: datetime | None = None
        self._basis_task: asyncio.Task[None] | None = None
        self._events: deque[datetime] = deque(maxlen=EVENTS_KEPT)
        self._planning = asyncio.Lock()
        self._searched: list[_Searched] = []

    async def days(self, track: str, year: int, month: int) -> tuple[int, ...] | None:
        """Return the recorded days, or ``None`` when the device cannot provide a calendar."""
        path = DAYS.format(track=track)
        if path in self.link.unsupported:
            return None
        try:
            reply = await self.link.call("POST", path, body=days_document(year, month))
        except Unsupported:
            self.link.unsupported.add(path)
            return None
        except DeviceRejected as err:
            if err.status in CLIENT_ERRORS:
                self.link.unsupported.add(path)
                return None
            raise
        return parse_days(reply.xml())

    async def search(self, track: str, start: datetime, end: datetime) -> tuple[Recording, ...]:
        """Return the recordings of a track that overlap a period, oldest first."""
        await self.learn_basis(track)
        return await self._search(track, start, end, await self.wall_offset())

    def note_event(self, received: datetime) -> None:
        """Remember an event time to help identify the device's recording clock."""
        if not self._events or received - self._events[-1] >= EVENT_SPACING:
            self._events.append(received)

    def fix_basis(self, *, utc: bool | None) -> None:
        """Set the recording clock explicitly, or resume learning when ``None``."""
        self._fixed_basis = utc

    async def wall_offset(self) -> timedelta:
        """Return the offset used by search and playback times."""
        if self.behaviours.search_clock is SearchClock.UTC or self._fixed_basis is True:
            return timedelta(0)
        if self._fixed_basis is False:
            return await self._clock()
        return timedelta(0) if self._utc_basis else await self._clock()

    async def learn_basis(self, track: str) -> None:
        """Infer whether search timestamps are UTC or the device's wall clock."""
        if self.behaviours.search_clock is SearchClock.UTC or self._fixed_basis is not None:
            return
        if self._basis_task is not None and not self._basis_task.done():
            await asyncio.shield(self._basis_task)
            return
        now = datetime.now(UTC)
        events = [moment for moment in self._events if now - moment <= EVENTS_SPAN]
        if (
            self._basis_tried is not None
            and now - self._basis_tried < timedelta(seconds=OFFSET_TTL)
            and not any(moment > self._basis_tried for moment in events)
        ):
            return
        self._basis_tried = now
        self._basis_task = asyncio.create_task(self._look_for_basis(track, now, events))
        await asyncio.shield(self._basis_task)

    async def _look_for_basis(self, track: str, now: datetime, events: list[datetime]) -> None:
        """Search around now in UTC and judge whether the device's recording clock is UTC.

        The newest recording's end decides first (:func:`basis_of`), then the event times
        (:func:`basis_from_events`); when neither does, or the wall offset is too small to tell, or
        the search fails, the clock stays unknown.
        """
        wall = await self._clock()
        if abs(wall) <= 2 * NOW_TOLERANCE:
            return
        start = min([now, *events]) + min(wall, timedelta(0)) - NOW_TOLERANCE
        end = now + max(wall, timedelta(0)) + NOW_TOLERANCE
        try:
            found = await self._search(track, start, end, timedelta(0))
        except HikvisionError:
            return
        utc = basis_of(max((item.end for item in found), default=None), now, wall)
        if utc is None:
            utc = basis_from_events(found, events, wall)
        if utc is not None:
            self._utc_basis = utc

    async def _search(
        self, track: str, start: datetime, end: datetime, offset: timedelta
    ) -> tuple[Recording, ...]:
        """Return the recordings of a track that overlap a span, oldest first, page after page.

        The times are written shifted by ``offset``. The pages end when the device says there is no
        more, or sends a page with nothing new (some devices repeat the last one).
        """
        found: dict[str, Recording] = {}
        seen: set[str] = set()
        position = 0
        while True:
            question = search_document(track, isapi_time(start, offset), isapi_time(end, offset), position)
            page, more = parse_search((await self.link.call("POST", SEARCH, body=question)).xml(), offset)
            position += len(page)
            fresh = [recording for recording in page if recording.uri not in seen]
            seen.update(recording.uri for recording in fresh)
            found.update(
                (recording.uri, recording)
                for recording in fresh
                if recording.end > start and recording.start < end
            )
            if not more or not page or not fresh:
                return tuple(sorted(found.values(), key=lambda recording: recording.start))

    async def recent_search(
        self,
        track: str,
        start: datetime,
        end: datetime,
        *,
        fresh: bool = False,
        full_search_seconds: float = FULL_SEARCH_SECONDS,
        searcher: Searcher | None = None,
    ) -> tuple[Recording, ...]:
        """Share a recent or running search that covers this span.

        A search is shared while it runs, or for ``RECENT_SEARCH_SECONDS`` once done when it
        reached the present (``PAST_SEARCH_SECONDS`` when it did not). With ``fresh`` only a
        running one is shared; otherwise a done search of the same span that reached the
        present is refreshed with what was recorded since it ran, as long as the span was
        searched in full less than ``full_search_seconds`` ago, and searched in full again
        after. ``searcher`` replaces :meth:`search` (called with the track, start and end),
        for a caller that searches its own way.
        """
        async with self._planning:
            await self.learn_basis(track)
            wall = await self.wall_offset()
            now = time.monotonic()
            kept = [
                item
                for item in self._searched
                if not (item.task.done() and (item.task.cancelled() or item.task.exception()))
                and now - item.began < PAST_SEARCH_SECONDS
            ]
            for item in reversed(kept):
                age = RECENT_SEARCH_SECONDS if item.end >= item.at - NOW_TOLERANCE else PAST_SEARCH_SECONDS
                if (
                    (fresh and not item.task.done()) or (not fresh and now - item.began < age)
                ) and item.covers(track, start, end, wall):
                    task = item.task
                    break
            else:
                at = datetime.now(UTC)
                base = next(
                    (
                        item
                        for item in reversed(kept)
                        if item.task.done()
                        and item.end >= item.at - NOW_TOLERANCE
                        and (item.track, item.start, item.end, item.wall) == (track, start, end, wall)
                        and now - item.full < full_search_seconds
                    ),
                    None,
                )
                if fresh and base is not None and end >= at - NOW_TOLERANCE:
                    since = max(start, base.at - NOW_TOLERANCE)
                    task = asyncio.create_task(
                        self._added(track, start, end, base.task.result(), since, wall, searcher)
                    )
                    full = base.full
                elif searcher is not None:

                    async def run_searcher() -> tuple[Recording, ...]:
                        """Await the caller's searcher in a coroutine, which ``create_task`` needs."""
                        return await searcher(track, start, end)

                    task = asyncio.create_task(run_searcher())
                    full = now
                else:
                    task = asyncio.create_task(self.search(track, start, end))
                    full = now
                kept.append(_Searched(track, start, end, wall, at, now, full, task))
                self._searched = kept[-SEARCHES_KEPT:]
        found = await asyncio.shield(task)
        return tuple(item for item in found if item.end > start and item.start < end)

    async def _added(
        self,
        track: str,
        start: datetime,
        end: datetime,
        known: tuple[Recording, ...],
        since: datetime,
        wall: timedelta,
        searcher: Searcher | None,
    ) -> tuple[Recording, ...]:
        """Refresh a done search with what was recorded since ``since``, oldest first.

        The new recordings replace the known ones of the same track, start and name, and only those
        that overlap the span are kept.
        """

        def key(item: Recording) -> tuple[str, datetime, str]:
            """Return the identity of a recording across two searches: its track, start and name."""
            return item.track, item.start, item.name or item.uri

        merged = {key(item): item for item in known}
        added = (
            await searcher(track, since, end)
            if searcher is not None
            else await self._search(track, since, end, wall)
        )
        merged.update((key(item), item) for item in added)
        return tuple(
            sorted(
                (item for item in merged.values() if item.end > start and item.start < end),
                key=lambda item: item.start,
            )
        )

    async def download(self, recording: Recording) -> AsyncIterator[bytes]:
        """Yield a recorded file, a piece at a time, as the device sends it."""
        async with self.link.open_stream(DOWNLOAD, body=download_document(recording.uri)) as response:
            async for chunk in response.content.iter_chunked(CHUNK):
                yield chunk

    async def _clock(self) -> timedelta:
        """Return how far the device's clock of searches is ahead of UTC, read once."""
        if self.behaviours.search_clock is SearchClock.UTC:
            return timedelta(0)
        if self._offset is None or time.monotonic() - self._offset_at >= OFFSET_TTL:
            document = await self.link.read_xml(TIME, optional=True)
            local = document.text("localTime") if document is not None else None
            self._offset = wall_offset(local, datetime.now(UTC))
            self._offset_at = time.monotonic()
        return self._offset


class Image:
    """The picture of a camera: its settings, its privacy mask, and the texts written over it."""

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

    async def set(self, setting: ImageSetting, value: str | int, channel: int = 1) -> dict[str, str]:
        """Change one setting, making room for it; return the other settings it changed.

        The rest of its section is written back as the device has it: to the section's own
        resource, else in the whole image document. A feature in the way (WDR, HLC, BLC, defog)
        is switched off first, and a choice that is one control with its section's switch is
        written with it (``services.settings.image.change``). The others come back as
        ``Section/element`` -> value as written (``{"HLC/enabled": "false"}``). Raises
        ``Unsupported`` when the channel has no such setting, ``ImageConflict`` when switching
        off did not make room.
        """
        roots = (IMAGE.format(channel=channel), RELAYED_IMAGE.format(channel=channel))
        return await change(self.link, roots, str(setting), str(value))

    async def privacy_mask(self, channel: int = 1) -> bool | None:
        """Return whether the privacy mask hides parts of the picture; None without one."""
        document = await self.link.read_xml(PRIVACY_MASK.format(channel=channel), optional=True)
        return None if document is None else document.flag("enabled")

    async def set_privacy_mask(self, channel: int = 1, *, on: bool) -> None:
        """Turn the privacy mask on or off; its regions stay as they are."""
        await switch(self.link, PRIVACY_MASK.format(channel=channel), on=on)

    async def text_overlays(self, channel: int = 1) -> tuple[TextOverlay, ...]:
        """Return the texts a channel can write over its picture; none when it has no such list."""
        return parse_text_overlays(
            await self.link.read_xml(TEXT_OVERLAYS.format(channel=channel), optional=True)
        )

    async def set_text_overlay(
        self,
        overlay_id: str,
        channel: int = 1,
        *,
        text: str | None = None,
        enabled: bool | None = None,
    ) -> None:
        """Change what a text overlay writes, or whether it shows, and read it back.

        Only what is given and differs from the device's is written: the rest of the overlay
        (its id, its position) is sent back as the device has it, and nothing is written when
        nothing changes, so that a text refreshed on a timer does not rewrite the device's
        settings each time. Raises the device's fault when the channel has no such overlay,
        ``Unsupported`` when its document has no element to change, and ``VerifyMismatch``
        when the device kept its old value.
        """
        if text is None and enabled is None:
            return
        path = f"{TEXT_OVERLAYS.format(channel=channel)}/{seg(overlay_id)}"
        current = parse_text_overlays(await self.link.read_xml(path))
        edits: dict[str, str] = {}
        if text is not None and (not current or current[0].text != text):
            edits["displayText"] = text
        if enabled is not None and (not current or current[0].enabled is not enabled):
            edits["enabled"] = "true" if enabled else "false"
        if edits:
            await patch_and_verify(self.link, path, edits)


def parse_ptz_capabilities(
    caps: XmlNode | None,
    presets: XmlNode | None,
    settings: XmlNode | None = None,
) -> PtzCapability | None:
    """Parse continuous movement and presets, excluding disabled or fixed-lens serial PTZ."""
    if caps is None or caps.flag("enabled") is False:
        return None
    if settings is not None and settings.flag("enabled") is False:
        return None
    can_pan = settings.flag("panSupport") if settings is not None else None
    can_tilt = settings.flag("tiltSupport") if settings is not None else None
    can_zoom = settings.flag("zoomSupport") if settings is not None else None
    protocol = (settings.text("controlProtocol") or "") if settings is not None else ""
    pan_tilt = caps.first("ContinuousPanTiltSpace") is not None
    zoom = caps.first("ContinuousZoomSpace") is not None
    if can_pan is False and can_tilt is False:
        pan_tilt = False
        if protocol.upper() not in ("", "HIKVISION"):
            zoom = False
    if can_zoom is False:
        zoom = False
    found = PtzCapability(pan_tilt, zoom, parse_presets(presets))
    return found if found.pan_tilt or found.zoom or found.presets else None


class Ptz:
    """Pan, tilt, zoom and presets of the channels of a device."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def capabilities(self, channel: int = 1) -> PtzCapability | None:
        """Return continuous movement and the presets a channel offers, if it is PTZ."""
        base = f"/ISAPI/PTZCtrl/channels/{channel}"
        caps = await self.link.read_xml(f"{base}/capabilities", optional=True)
        settings = await self.link.read_xml(base, optional=True)
        presets = await self.link.read_xml(f"{base}/presets", optional=True)
        return parse_ptz_capabilities(caps, presets, settings)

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

    async def move_for(
        self, seconds: float, channel: int = 1, *, pan: int = 0, tilt: int = 0, zoom: int = 0
    ) -> None:
        """Move a channel for ``seconds``, then stop it: also when the move fails or is cancelled.

        A failing stop is not raised: it would hide why the move ended, and a camera told to
        move again stops on the next stop.
        """
        try:
            await self.move(channel, pan=pan, tilt=tilt, zoom=zoom)
            await asyncio.sleep(seconds)
        finally:
            with contextlib.suppress(HikvisionError):
                await self.stop(channel)

    async def step(self, direction: str, channel: int = 1) -> None:
        """Nudge a channel one step in a direction of ``PtzCapability.directions``.

        It moves at ``STEP_SPEED`` for ``STEP_SECONDS``, then stops: one press of a button.
        """
        pan, tilt, zoom = PTZ_DIRECTIONS[direction]
        await self.move_for(
            STEP_SECONDS, channel, pan=pan * STEP_SPEED, tilt=tilt * STEP_SPEED, zoom=zoom * STEP_SPEED
        )
