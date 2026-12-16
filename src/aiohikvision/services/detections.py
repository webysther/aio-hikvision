# Copyright (c) 2026 yannik2480, MIT License
"""The detections of a camera, each switched on or off."""

from __future__ import annotations

import json
import logging
from typing import TYPE_CHECKING

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode, parse
from aiohikvision.models.capabilities import Support
from aiohikvision.models.detections import Analysis, Detection, DetectionExclusion, DetectionState
from aiohikvision.parsers.detections import (
    ANALYSED,
    ANALYSIS_PATH,
    EXCLUSIONS_CAPABILITY,
    EXCLUSIONS_PATH,
    REQUIRED_CAPABILITY,
    exclusion_query,
    parse_analysis,
    parse_exclusions,
    paths,
)
from aiohikvision.services._switch import switch
from aiohikvision.services.write import VerifyMismatch
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.capabilities import Capabilities

_LOGGER = logging.getLogger(__name__)


class DetectionExcluded(HikvisionError):  # noqa: N818  # named for what happened to the switch
    """A detection was not switched on: others that are on keep it from running.

    ``exclusions`` names them, with their channels: switch them off first. Nothing was written.
    """

    translation_key = "detection_excluded"

    def __init__(
        self, detection: Detection, channel: int, exclusions: tuple[DetectionExclusion, ...]
    ) -> None:
        """Name the detection refused and those in its way."""
        names = ", ".join(str(item.detection or item.function) for item in exclusions)
        super().__init__(f"{detection} on channel {channel} cannot run with {names}")
        self.detection = detection
        self.channel = channel
        self.exclusions = exclusions


class Detections:
    """The detections of the channels of a device."""

    def __init__(self, link: IsapiLink, capabilities: Capabilities | None = None) -> None:
        """Talk to the device through its link.

        With the device's ``capabilities``, a detection that needs a capability they lack
        (:data:`~aiohikvision.parsers.detections.REQUIRED_CAPABILITY`) is never asked for;
        without them, every detection is.
        """
        self.link = link
        self.capabilities = capabilities

    async def states(self, channel: int = 1) -> dict[Detection, bool]:
        """Return each detection the channel has, and whether it is on."""
        states = {}
        for detection in Detection:
            found = await self._find(detection, channel)
            if found is not None:
                states[detection] = found[1]
        return states

    async def read(self, detection: Detection, channel: int = 1) -> DetectionState | None:
        """Read whether a detection is enabled and whether its region is configured."""
        if not self._may_have(detection):
            return None
        for path in paths(detection, channel):
            document = await self.link.read_xml(path, optional=True)
            if document is not None and (enabled := document.flag("enabled")) is not None:
                return _interpret(detection, document, enabled=enabled)
        return None

    async def exclusions(self, detection: Detection, channel: int = 1) -> tuple[DetectionExclusion, ...]:
        """Return the detections that are on and keep this one from being switched on.

        Empty when none do, and when the device cannot tell: only a device whose capabilities
        say it answers (:data:`~aiohikvision.parsers.detections.EXCLUSIONS_CAPABILITY`) is
        asked, and only for the detections that may be excluded (motion, line crossing,
        intrusion, scene change).
        """
        query = exclusion_query(detection, channel)
        if query is None or not self._tells_exclusions():
            return ()
        try:
            reply = await self.link.call(
                "POST", EXCLUSIONS_PATH, body=json.dumps(query), content_type="application/json"
            )
            answer = reply.json()
        except (Unsupported, DeviceRejected, ValueError) as err:
            # The check only explains a refusal ahead of it: without it, the write goes on.
            _LOGGER.debug("No answer on what excludes %s on channel %s: %r", detection, channel, err)
            return ()
        return parse_exclusions(answer)

    async def analysis(self, channel: int = 1) -> Analysis | None:
        """Return the kind of analysis a channel runs, and those it can be changed to.

        None for a camera that has no such choice. On one that has, a detection of another kind
        may be missing or refused: this says why. It is only read: change it on the camera's web
        page.
        """
        path = ANALYSIS_PATH.format(channel=channel)
        document = await self.link.read_xml(path, optional=True)
        if document is None:
            return None
        return parse_analysis(document, await self.link.read_xml(f"{path}/capabilities", optional=True))

    async def switch(self, detection: Detection, channel: int = 1, *, on: bool) -> None:
        """Switch a detection of a channel on or off; raises ``Unsupported`` when it has none.

        The error of a detection the channel lacks, or whose switch it refuses, says which kind of
        analysis the camera runs when it runs one at a time (:meth:`analysis`).

        Before switching on one that is off, a device that tells asks which detections are in
        its way (:meth:`exclusions`), and ``DetectionExcluded`` names them instead of writing.
        """
        found = await self._find(detection, channel)
        if found is None:
            msg = f"channel {channel} has no {detection} detection"
            raise Unsupported(msg + await self._analysis_hint(detection, channel))
        if on and not found[1] and (exclusions := await self.exclusions(detection, channel)):
            raise DetectionExcluded(detection, channel, exclusions)
        if detection is Detection.MOTION:
            await _switch_motion(self.link, found[0], on=on)
            return
        try:
            await switch(self.link, found[0], on=on)
        except (Unsupported, DeviceRejected) as err:
            if on and (hint := await self._analysis_hint(detection, channel)):
                err.add_note(f"{detection} was not switched on{hint}")
            raise

    @not_yet("PUT", "/ISAPI/Smart/AudioDetection/channels/<ID>")
    async def switch_sound(self, channel: int = 1, *, on: bool) -> None:
        """Not implemented yet: detect sounds (a loud one, a sudden one, the microphone lost), or stop."""

    async def _analysis_hint(self, detection: Detection, channel: int) -> str:
        """Say which kind of analysis the channel runs, to explain a detection it lacks or refuses.

        Empty for a detection that does not come from the analysis, and for a camera without the choice.
        """
        if detection not in ANALYSED:
            return ""
        try:
            analysis = await self.analysis(channel)
        except HikvisionError:
            return ""  # what is being explained matters more than this
        if analysis is None:
            return ""
        others = ", ".join(kind for kind in analysis.offered if kind != analysis.running)
        instead = f" (it can run {others} instead)" if others else ""
        return f": the camera runs the analysis {analysis.running}{instead}"

    def _may_have(self, detection: Detection) -> bool:
        """Tell whether the device may have a detection: False when its capabilities rule it out."""
        needed = REQUIRED_CAPABILITY.get(detection)
        if needed is None or self.capabilities is None:
            return True
        return self.capabilities.tree.flag(needed) is not Support.ABSENT

    def _tells_exclusions(self) -> bool:
        """Tell whether the device's capabilities say it names the detections that exclude others."""
        return (
            self.capabilities is not None
            and self.capabilities.tree.flag(EXCLUSIONS_CAPABILITY) is Support.PRESENT
        )

    async def _find(self, detection: Detection, channel: int) -> tuple[str, bool] | None:
        """Return where a detection of a channel is, and whether it is on; None when it has none."""
        if not self._may_have(detection):
            return None
        for path in paths(detection, channel):
            document = await self.link.read_xml(path, optional=True)
            if document is not None and (on := document.flag("enabled")) is not None:
                return path, on
        return None


def _has_points(nodes: list[XmlNode]) -> bool:
    """Tell whether these coordinates draw anything.

    A device writes an area nobody drew as zeros, or as a line with both ends in one corner: the
    same point over and over.
    """
    points = [(node.numeric("positionX", 0) or 0, node.numeric("positionY", 0) or 0) for node in nodes]
    return any(x or y for x, y in points) and (len(points) == 1 or len(set(points)) > 1)


def _interpret(detection: Detection, document: XmlNode, *, enabled: bool) -> DetectionState:
    """Read a detection's document: whether it has an area drawn, and the targets it looks for.

    The area is None for a detection whose document does not tell (motion's grid among them).
    """
    if detection is Detection.LINE_CROSSING:
        area = _has_points(list(document.walk("Coordinates")))
    elif detection in (Detection.INTRUSION, Detection.REGION_ENTRANCE, Detection.REGION_EXITING):
        area = _has_points(list(document.walk("RegionCoordinates")))
    elif detection is Detection.MOTION:
        area = None
    else:
        area = None
    targets = document.text("MotionDetectionLayout/targetType") or ""
    return DetectionState(enabled, area, tuple(t.strip() for t in targets.split(",") if t.strip()))


async def draws_polygon(link: IsapiLink, path: str, document: XmlNode) -> bool:
    """Tell whether a motion detection keeps a polygon its grid would erase if written back.

    It does when its document says ``grid`` but holds region coordinates and its capabilities
    offer ``region``: some cameras draw the area as a polygon and report it so.
    """
    if (document.text("regionType") or "").lower() != "grid":
        return False
    if not _has_points(list(document.walk("RegionCoordinates"))):
        return False
    try:
        caps = await link.read_xml(f"{path}/capabilities", optional=True)
    except HikvisionError:
        return False
    node = caps.first("regionType") if caps is not None else None
    return bool(node and "region" in (item.strip().lower() for item in node.attrs.get("opt", "").split(",")))


async def _switch_motion(link: IsapiLink, path: str, *, on: bool) -> None:
    """Switch motion detection on or off and read it back (``VerifyMismatch`` when it did not stick).

    A camera that draws its area as a polygon is written as one (``regionType`` ``region``, the
    grid cleared), so that the switch does not replace the polygon by the grid. ``Unsupported``
    when the document has no ``enabled``.
    """
    raw = RawDocument((await link.call("GET", path)).text)
    if not raw.set("enabled", "true" if on else "false"):
        message = f"{path} has no element enabled"
        raise Unsupported(message)
    if await draws_polygon(link, path, parse(raw.text)):
        raw.set("regionType", "region")
        grid = raw.get("MotionDetectionLayout/layout/gridMap") or ""
        raw.set("MotionDetectionLayout/layout/gridMap", "0" * len(grid))
    await link.write_xml(path, raw.text)
    actual = RawDocument((await link.call("GET", path)).text).get("enabled")
    expected = "true" if on else "false"
    if actual is not None and actual.lower() != expected:
        message = "enabled did not stick"
        raise VerifyMismatch(message, 200, "verify", element="enabled")
