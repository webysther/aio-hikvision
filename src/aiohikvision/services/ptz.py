# Copyright (c) 2026 yannik2480, MIT License
"""The whole PTZ of a channel: patrols, positions, focus, iris, wiper and light, presets written.

:class:`Ptz` is for the channels of the device itself or, with ``proxy=True``, for the cameras a
recorder relays.

What keeps moving until told otherwise has its stop beside it:

====================  =====================
``move``              ``stop``
``auto_pan``          ``stop_auto_pan``
``focus``             ``stop_focus``
``iris``              ``stop_iris``
``start_patrol``      ``stop_patrol``
====================  =====================

``move_for``, ``focus_for`` and ``iris_for`` stop by themselves, also when they are cancelled;
``momentary`` is ended by the device, even if the connection is lost meanwhile.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import TYPE_CHECKING, Final

from aiohikvision.cgi.resources import (
    AUXILIARY,
    AUXILIARY_IDS,
    auxiliary_document,
    parse_auxiliary,
)
from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.models.media import PTZ_DIRECTIONS, PtzCapability
from aiohikvision.models.ptz import PtzPosition
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.media import IMAGE, PTZ, move_document, parse_presets
from aiohikvision.parsers.ptz import (
    AUTO_TRACKING,
    LENS,
    LENS_PROXY,
    POSITION_3D_OTHER,
    PTZ_PROXY,
    absolute_document,
    auto_pan_document,
    lens_document,
    lock_document,
    momentary_document,
    parse_auto_tracking,
    parse_auxiliaries,
    parse_features,
    parse_lock_time,
    parse_patrol_state,
    parse_patrols,
    parse_position,
    position_3d_document,
    preset_document,
    relayed_move_document,
)
from aiohikvision.services._untried import untried
from aiohikvision.services.write import patch_and_verify, patch_json_and_verify, read_back
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.media import Preset
    from aiohikvision.models.ptz import Auxiliary, Patrol, PatrolState, PtzFeatures


STEP_SPEED: Final = 50
"""The speed of a step of ``Ptz.step``, of -100 to 100: half, as the 0.1 buttons moved."""
STEP_SECONDS: Final = 0.5
"""How long a step of ``Ptz.step`` moves, as the 0.1 buttons did: a nudge, not a turn."""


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
    """Everything a PTZ channel does: of the device, or of a camera its recorder relays."""

    def __init__(self, link: IsapiLink, *, proxy: bool = False) -> None:
        """Talk to the device through its link.

        With ``proxy`` the channels are the cameras a recorder relays, by their number on it.
        A recorder relays less than a camera does: what it does not know raises ``Unsupported``.
        """
        self.link = link
        self.proxy = proxy

    def _path(self, channel: int, *parts: str | int) -> str:
        """Return a path of a channel: ``presets``, ``3``, ``goto``."""
        root = (PTZ_PROXY if self.proxy else PTZ).format(channel=channel)
        return "/".join((root, *(seg(str(part)) for part in parts)))

    async def capabilities(self, channel: int = 1) -> PtzCapability | None:
        """Return continuous movement and the presets a channel offers, if it says so.

        A recorder may say only that the control of a camera is on, not what moves: None then,
        with ``controllable`` in :meth:`features`. A camera of before ISAPI says only whether it
        moves, not how: it then pans, tilts and zooms.
        """
        if self.link.cgi:
            moves = await self.link.read_xml(f"{IMAGE.format(channel=channel)}/PTZ", optional=True)
            can = moves is not None and moves.flag("enabled") is True
            found = PtzCapability(can, can, await self.presets(channel))
            return found if can or found.presets else None
        return parse_ptz_capabilities(
            await self.link.read_xml(self._path(channel, "capabilities"), optional=True),
            await self.link.read_xml(self._path(channel, "presets"), optional=True),
            await self.link.read_xml(self._path(channel), optional=True),
        )

    async def presets(self, channel: int = 1) -> tuple[Preset, ...]:
        """Return the presets set on a channel."""
        return parse_presets(await self.link.read_xml(self._path(channel, "presets"), optional=True))

    async def goto(self, preset: int, channel: int = 1) -> None:
        """Turn a channel to a preset."""
        await self.link.write_xml(self._path(channel, "presets", preset, "goto"), "")

    async def move(self, channel: int = 1, *, pan: int = 0, tilt: int = 0, zoom: int = 0) -> None:
        """Move a channel on until :meth:`stop`: each speed from -100 to 100.

        A recorder is told only what moves, so stop a camera it relays before moving it another way.
        """
        written = relayed_move_document if self.proxy else move_document
        document = written(pan, tilt, zoom)
        await self.link.write_xml(self._path(channel, "continuous"), document)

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

    # What it can do, and where it looks

    async def features(self, channel: int = 1) -> PtzFeatures | None:
        """Return what a channel says it can do besides moving; None when it does not say."""
        return parse_features(await self.link.read_xml(self._path(channel, "capabilities"), optional=True))

    async def position(self, channel: int = 1) -> PtzPosition | None:
        """Return where a channel looks now; None for one that does not tell."""
        return parse_position(await self.link.read_xml(self._path(channel, "status"), optional=True))

    @untried
    async def move_to(
        self,
        channel: int = 1,
        *,
        pan: float | None = None,
        tilt: float | None = None,
        zoom: float | None = None,
    ) -> None:
        """Turn a channel to an absolute position (:class:`PtzPosition`), where it stops.

        An axis left out stays where it is: the position now is read first, and sent back for
        it. Nothing is sent when no axis is given. Not tried on a device yet: compare with
        :meth:`position` before relying on it.
        """
        asked = PtzPosition(pan, tilt, zoom)
        if asked == PtzPosition():
            return
        absolute_document(asked)  # a value out of range is refused before the device is asked anything
        if None in (pan, tilt, zoom) and (now := await self.position(channel)) is not None:
            asked = PtzPosition(
                now.pan if pan is None else pan,
                now.tilt if tilt is None else tilt,
                now.zoom if zoom is None else zoom,
            )
        await self.link.write_xml(self._path(channel, "absolute"), absolute_document(asked))

    @untried
    async def position_3d(self, start: tuple[int, int], end: tuple[int, int], channel: int = 1) -> None:
        """Centre and zoom a channel on a rectangle of its picture, from a corner to the opposite one.

        Each corner is x and y from 0 to 255 whatever the size of the picture, from its lower
        left corner.
        """
        document = position_3d_document(start, end)
        path = self._path(channel, "position3D")
        if self.proxy:
            await self.link.write_xml(path, document)
        else:
            await self._write_either(path, POSITION_3D_OTHER.format(channel=channel), document)

    # Moves

    @untried
    async def momentary(
        self, seconds: float, channel: int = 1, *, pan: int = 0, tilt: int = 0, zoom: int = 0
    ) -> None:
        """Move a channel for ``seconds``, counted by the device: returns at once, needs no stop."""
        document = momentary_document(seconds, pan, tilt, zoom)
        await self.link.write_xml(self._path(channel, "momentary"), document)

    @untried
    async def auto_pan(self, speed: int, channel: int = 1) -> None:
        """Turn a channel round and round until :meth:`stop_auto_pan`, at a speed from 0 to 100."""
        await self.link.write_xml(self._path(channel, "autoPan"), auto_pan_document(speed))

    async def stop_auto_pan(self, channel: int = 1) -> None:
        """Stop turning a channel round."""
        await self.auto_pan(0, channel)

    async def focus(self, speed: int, channel: int = 1) -> None:
        """Move the focus until :meth:`stop_focus`: nearer below 0 (to -100), farther above (to 100)."""
        await self._lens("focus", speed, channel)

    async def stop_focus(self, channel: int = 1) -> None:
        """Stop the focus where it is."""
        await self.focus(0, channel)

    async def focus_for(self, seconds: float, speed: int, channel: int = 1) -> None:
        """Move the focus for ``seconds``, then stop it: also when the move fails or is cancelled."""
        await self._lens_for("focus", seconds, speed, channel)

    @untried
    async def iris(self, speed: int, channel: int = 1) -> None:
        """Move the iris until :meth:`stop_iris`: closing below 0 (to -100), opening above (to 100)."""
        await self._lens("iris", speed, channel)

    async def stop_iris(self, channel: int = 1) -> None:
        """Stop the iris where it is."""
        await self.iris(0, channel)

    @untried
    async def iris_for(self, seconds: float, speed: int, channel: int = 1) -> None:
        """Move the iris for ``seconds``, then stop it: also when the move fails or is cancelled."""
        await self._lens_for("iris", seconds, speed, channel)

    async def focus_once(self, channel: int = 1) -> None:
        """Let a channel focus by itself once.

        A recorder that does not relay it takes it at the path of its own channels: its web
        interface asks it there.
        """
        path = self._path(channel, "onepushfoucs", "start")  # the misspelling is the devices'
        if self.proxy:
            await self._write_either(path, f"{PTZ.format(channel=channel)}/onepushfoucs/start", "")
        else:
            await self.link.write_xml(path, "")

    @untried
    async def reset_lens(self, channel: int = 1) -> None:
        """Initialize the lens of a channel, for a zoom or a focus that lost its place."""
        await self.link.write_xml(self._path(channel, "onepushfoucs", "reset"), "")

    # Presets and patrols

    @untried
    async def set_preset(self, preset: int, name: str, channel: int = 1) -> None:
        """Store where a channel looks now as a preset, under a name.

        A preset that has this number already is replaced. ``VerifyMismatch`` when the device
        did not keep the name.
        """
        path = self._path(channel, "presets", preset)
        await self.link.write_xml(path, preset_document(preset, name))
        await read_back(self.link, path, {"presetName": name})

    @untried
    async def remove_preset(self, preset: int, channel: int = 1) -> None:
        """Remove one preset of a channel."""
        await self.link.call("DELETE", self._path(channel, "presets", preset))

    async def patrols(self, channel: int = 1) -> tuple[Patrol, ...]:
        """Return the patrols of a channel, those nobody filled too (without stops)."""
        return parse_patrols(await self.link.read_xml(self._path(channel, "patrols"), optional=True))

    async def patrol_state(self, patrol: int, channel: int = 1) -> PatrolState | None:
        """Return whether a patrol runs, is paused or stopped; None for a channel that does not say."""
        path = self._path(channel, "patrols", patrol, "status")
        return parse_patrol_state(await self.link.read_xml(path, optional=True))

    @untried
    async def start_patrol(self, patrol: int, channel: int = 1) -> None:
        """Send a channel round a patrol until :meth:`stop_patrol`.

        Also how a paused one goes on: there is no command to resume.
        """
        await self._patrol(patrol, "start", channel)

    @untried
    async def pause_patrol(self, patrol: int, channel: int = 1) -> None:
        """Hold a patrol where it is."""
        await self._patrol(patrol, "pause", channel)

    @untried
    async def stop_patrol(self, patrol: int, channel: int = 1) -> None:
        """End a patrol."""
        await self._patrol(patrol, "stop", channel)

    # Auxiliaries, the lock, the tracking

    async def auxiliaries(self, channel: int = 1) -> tuple[Auxiliary, ...]:
        """Return the wipers, lights, fans and heaters of a channel."""
        if self.link.cgi:
            each = await asyncio.gather(*(self._read_auxiliary(channel, kind) for kind in AUXILIARY_IDS))
            return tuple(auxiliary for auxiliary in each if auxiliary is not None)
        return parse_auxiliaries(await self.link.read_xml(self._path(channel, "auxcontrols"), optional=True))

    @untried
    async def switch_auxiliary(self, auxiliary_id: str, channel: int = 1, *, on: bool) -> None:
        """Switch an auxiliary on or off, by its ``id``."""
        if self.link.cgi:
            path = self._auxiliary(channel, auxiliary_id)
            await self.link.write_xml(path, auxiliary_document(on=on))
            await read_back(self.link, path, {"enabled": "true" if on else "false"})
            return
        path = self._path(channel, "auxcontrols", auxiliary_id)
        await patch_and_verify(self.link, path, {"status": "on" if on else "off"})

    async def locked_for(self, channel: int = 1) -> int | None:
        """Return the seconds a channel stays locked, 0 when it is not; None for one without a lock."""
        return parse_lock_time(await self.link.read_xml(self._path(channel, "lockPTZ"), optional=True))

    @untried
    async def lock(self, seconds: int, channel: int = 1) -> None:
        """Keep a channel from being moved for some seconds; it unlocks by itself after.

        Not checked by reading it back: the seconds left run down at once (:meth:`locked_for`).
        """
        await self.link.write_xml(self._path(channel, "lockPTZ"), lock_document(seconds))

    async def unlock(self, channel: int = 1) -> None:
        """Let a channel be moved again."""
        await self.lock(0, channel)

    async def auto_tracking(self, channel: int = 1) -> bool | None:
        """Return whether a channel follows what moves; None for one that cannot."""
        return parse_auto_tracking(await self.link.read_json(self._tracking_path(channel), optional=True))

    @untried
    async def set_auto_tracking(self, channel: int = 1, *, on: bool) -> None:
        """Have a channel follow what moves, or not."""
        await patch_json_and_verify(self.link, self._tracking_path(channel), AUTO_TRACKING, {"enabled": on})

    @not_yet("PUT", "/ISAPI/PTZCtrl/channels/<ID>/saveptzpoweroff")
    async def return_after_power_cut(self, channel: int = 1, *, on: bool) -> None:
        """Not implemented yet: have a channel go back where it looked after a power cut."""

    async def _read_auxiliary(self, channel: int, auxiliary_id: str) -> Auxiliary | None:
        """Return an auxiliary of a camera of before ISAPI; None when the channel does not have it.

        They share a path and differ in its query, so one missing says nothing of the others: each
        is asked for without what the link remembers of the path.
        """
        try:
            reply = await self.link.call("GET", self._auxiliary(channel, auxiliary_id))
        except Unsupported:
            return None
        return parse_auxiliary(auxiliary_id, reply.xml())

    def _auxiliary(self, channel: int, auxiliary_id: str) -> str:
        """Return the switch of an auxiliary of a camera of before ISAPI."""
        return f"{self._path(channel)}/{AUXILIARY.format(auxiliary=seg(auxiliary_id))}"

    def _tracking_path(self, channel: int) -> str:
        """Return where the tracking of a channel is, which is JSON."""
        return f"{self._path(channel, 'moveAutoTracking')}?format=json"

    async def _patrol(self, patrol: int, command: str, channel: int) -> None:
        """Tell a patrol to ``start``, ``pause`` or ``stop``."""
        await self.link.write_xml(self._path(channel, "patrols", patrol, command), "")

    async def _lens(self, part: str, speed: int, channel: int) -> None:
        """Move the ``focus`` or the ``iris``; 0 stops it."""
        path = (LENS_PROXY if self.proxy else LENS).format(channel=channel, part=part)
        await self.link.write_xml(path, lens_document(part, speed))

    async def _lens_for(self, part: str, seconds: float, speed: int, channel: int) -> None:
        """Move a part of the lens for a time, then stop it, as ``move_for``.

        A failing stop is not raised: it would hide why the move ended.
        """
        lens_document(part, speed)  # a speed out of range moves nothing: there is nothing to stop
        try:
            await self._lens(part, speed, channel)
            await asyncio.sleep(seconds)
        finally:
            with contextlib.suppress(HikvisionError):
                await self._lens(part, 0, channel)

    async def _write_either(self, path: str, other: str, document: str) -> None:
        """Write to a path or, for a device that does not know it, to the other one."""
        try:
            await self.link.write_xml(path, document)
        except Unsupported:
            await self.link.write_xml(other, document)
