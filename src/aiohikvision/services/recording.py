"""What a device records: its tracks and their weekly schedule, recording by hand, and locks.

Searching and downloading what it recorded is :class:`~aiohikvision.services.media.Recordings`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.cgi import resources as before_isapi
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.recording import (
    AUDIO,
    CHANNEL_STATUS,
    LOCK,
    MANUAL,
    POST_RECORD,
    PRE_RECORD,
    SCHEDULE_SWITCH,
    TRACK_SWITCH,
    TRACKS,
    lock_document,
    parse_channel_recordings,
    parse_modes,
    parse_tracks,
    with_schedule,
)
from aiohikvision.services._untried import untried
from aiohikvision.services.health import WORKING_PATH
from aiohikvision.services.write import VerifyMismatch, patch_and_verify

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.media import Recording
    from aiohikvision.models.recording import (
        ChannelRecording,
        RecordingMode,
        RecordingPeriod,
        RecordingTrack,
    )

FOR_GOOD: Final = 0
"""The duration of a lock that does not end."""


def _path(track: str) -> str:
    return f"{TRACKS}/{seg(track)}"


def _name(recording: Recording) -> str:
    """Return the file name of a recording, which locks go by."""
    if not recording.name:
        msg = "the device gave the recording no name"
        raise Unsupported(msg)
    return recording.name


class Recorder:
    """What a device records and when, and the recordings it keeps from being overwritten.

    A track is named by its id: the channel and its stream, as ISAPI numbers it (``"101"``),
    the same :class:`~aiohikvision.services.media.Recordings` takes. A camera of before ISAPI
    has one schedule, read as that of the track ``"101"``.
    """

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    # ------------------------------------------------------------ schedule

    async def tracks(self) -> tuple[RecordingTrack, ...]:
        """Return each track with its schedule; none for a device that does not record by one."""
        if self.link.cgi:
            only = await self.track(before_isapi.RECORD_TRACK)
            return (only,) if only is not None else ()
        return parse_tracks(await self.link.read_xml(TRACKS, optional=True))

    async def track(self, track: str) -> RecordingTrack | None:
        """Return one track with its schedule; None when the device has no such track."""
        if self.link.cgi:
            if track != before_isapi.RECORD_TRACK:
                return None
            document = await self.link.read_xml(before_isapi.RECORD_SCHEDULE, optional=True)
            return before_isapi.parse_record_schedule(document)
        return next(iter(parse_tracks(await self.link.read_xml(_path(track), optional=True))), None)

    async def modes(self, track: str) -> tuple[RecordingMode, ...]:
        """Return the modes a period of a track can have; none when the device does not say."""
        if self.link.cgi:
            return before_isapi.RECORD_MODES if await self.track(track) is not None else ()
        return parse_modes(await self.link.read_xml(f"{_path(track)}/capabilities", optional=True))

    @untried
    async def set_schedule(self, track: str, periods: Iterable[RecordingPeriod]) -> None:
        """Replace the weekly schedule of a track, and read it back.

        ``periods`` is the whole week: what it leaves out is no longer recorded, and none at all
        empties the schedule (:meth:`change` switches it off and keeps it).
        :meth:`RecordingPeriod.daily` makes the same period for every day. The switches of the
        track, and what the device wrote in the periods kept, stay as they are.
        """
        wanted = tuple(periods)
        path = self._where(track)
        rewritten = before_isapi.with_record_periods if self.link.cgi else with_schedule
        document = rewritten(await self.link.read_text(path) or "", wanted)
        if document is None:
            msg = f"{path} has no schedule to change"
            raise Unsupported(msg)
        await self.link.write_xml(path, document)
        kept = await self.track(track)
        same = kept is not None and (
            before_isapi.record_blocks(kept.periods) == before_isapi.record_blocks(wanted)
            if self.link.cgi  # it keeps what goes past midnight as a block a day
            else set(kept.periods) == set(wanted)
        )
        if not same:
            msg = f"{path} kept another schedule"
            raise VerifyMismatch(msg, 200, "verify", element="TrackSchedule")

    @untried
    async def change(
        self,
        track: str,
        *,
        scheduled: bool | None = None,
        audio: bool | None = None,
        pre_record_seconds: int | None = None,
        post_record_seconds: int | None = None,
    ) -> None:
        """Change how a track records, and read it back; what is not given stays as it is.

        ``scheduled`` follows the schedule or ignores it, keeping it; ``audio`` records the sound
        too; the seconds are those kept from before an event and recorded after it. On a device
        without a switch for the schedule, ``scheduled`` switches the track itself. A camera of
        before ISAPI has no switch for the sound of its recordings (``Unsupported``).
        """
        before, after = (
            (before_isapi.PRE_RECORD, before_isapi.POST_RECORD)
            if self.link.cgi
            else (PRE_RECORD, POST_RECORD)
        )
        edits: dict[str, str] = {}
        if scheduled is not None:
            edits[await self._schedule_switch(track)] = _flag(on=scheduled)
        if audio is not None:
            edits[AUDIO] = _flag(on=audio)
        for path, seconds in ((before, pre_record_seconds), (after, post_record_seconds)):
            if seconds is not None:
                edits[path] = str(seconds)
        if edits:
            await patch_and_verify(self.link, self._where(track), edits)

    def _where(self, track: str) -> str:
        """Return the document of a track; ``Unsupported`` for one a camera of before ISAPI lacks."""
        if not self.link.cgi:
            return _path(track)
        if track != before_isapi.RECORD_TRACK:
            msg = f"a camera of before ISAPI records the track {before_isapi.RECORD_TRACK} only"
            raise Unsupported(msg)
        return before_isapi.RECORD_SCHEDULE

    async def _schedule_switch(self, track: str) -> str:
        """Return the element that switches the schedule of a track."""
        if self.link.cgi:
            document = await self.link.read_xml(self._where(track))
            held = [name for name in before_isapi.RECORD_SWITCHES if document and document.first(name)]
            return next(iter(held), before_isapi.RECORD_SWITCHES[0])
        current = await self.track(track)
        return TRACK_SWITCH if current is not None and current.scheduled is None else SCHEDULE_SWITCH

    # ----------------------------------------------------------------- now

    async def states(self) -> tuple[ChannelRecording, ...]:
        """Return whether each channel is recorded now, and what prevents it.

        None at all for a device without a working status: recorders have one, cameras seldom do.
        """
        document = await self.link.read_json(WORKING_PATH, optional=True)
        if document is None:
            document = await self.link.read_json(CHANNEL_STATUS, optional=True)
        return parse_channel_recordings(document)

    @untried
    async def start(self, track: str) -> None:
        """Start recording a track by hand, whatever its schedule, until :meth:`stop`."""
        await self._manual("start", track)

    @untried
    async def stop(self, track: str) -> None:
        """Stop the recording :meth:`start` began; the schedule goes on."""
        await self._manual("stop", track)

    async def _manual(self, command: str, track: str) -> None:
        await self.link.call("POST", MANUAL.format(command=command, track=seg(track)))

    # ---------------------------------------------------------- recordings

    @untried
    async def lock(self, recording: Recording, *, seconds: int = FOR_GOOD) -> None:
        """Keep a recording from being overwritten, for a time or, by default, until unlocked.

        A new search says whether it is locked (``Recording.locked``). A recording the search
        gave no name cannot be locked: ``Unsupported``.
        """
        document = lock_document(recording.track, _name(recording), lock=True, seconds=seconds)
        await self.link.write_xml(LOCK, document)

    @untried
    async def unlock(self, recording: Recording) -> None:
        """Let the device overwrite a recording again, as any other, once its disk is full."""
        await self.link.write_xml(LOCK, lock_document(recording.track, _name(recording), lock=False))


def _flag(*, on: bool) -> str:
    return "true" if on else "false"
