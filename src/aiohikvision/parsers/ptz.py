"""PTZ as ISAPI writes it: positions, patrols, auxiliaries, and the documents that move a channel.

Angles and zoom travel as whole tenths (``azimuth`` 1805 is 180.5 degrees). A document that
moves something refuses a value out of its range (``ValueError``) before it leaves.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.xmlview import escape
from aiohikvision.models.ptz import (
    Auxiliary,
    AuxiliaryKind,
    Patrol,
    PatrolState,
    PatrolStop,
    PtzFeatures,
    PtzPosition,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

PTZ_PROXY: Final = "/ISAPI/ContentMgmt/PTZCtrlProxy/channels/{channel}"
"""The PTZ of a camera a recorder relays."""
LENS: Final = "/ISAPI/System/Video/inputs/channels/{channel}/{part}"
"""The focus and the iris of a channel: they are of its video input, not of its PTZ."""
LENS_PROXY: Final = "/ISAPI/ContentMgmt/InputProxy/channels/{channel}/video/{part}"
"""The same of a camera a recorder relays."""
POSITION_3D_OTHER: Final = "/ISAPI/PTZCtrl/Channels/{channel}/position3D"
"""Another spelling of the path of the 3D positioning, the only one with a capital C."""
AUTO_TRACKING: Final = "MoveAutoTracking"
"""The member that holds whether a channel follows what moves."""

TENTHS: Final = 10
"""How many units of an angle or a zoom make a whole one."""
PAN: Final = (0, 360)
TILT: Final = (-90, 270)
ZOOM: Final = (0, 100)
SPEED: Final = (-100, 100)
"""A speed, in percent of the fastest; its sign is the direction."""
AUTO_PAN: Final = (0, 100)
"""The speed of an auto pan, which has no direction; 0 stops it."""
SCREEN: Final = (0, 255)
"""A coordinate of the 3D positioning, whatever the size of the picture."""


def parse_features(document: XmlNode | None) -> PtzFeatures | None:
    """Return what the capabilities of a PTZ channel show (``PTZChanelCap``, ``PTZChannelCap``)."""
    if document is None:
        return None

    def has(*elements: str) -> bool:
        return any(document.first(element) is not None for element in elements)

    return PtzFeatures(
        controllable=document.flag("enabled"),
        absolute=has("AbsolutePanTiltPositionSpace", "AbsoluteZoomPositionSpace"),
        momentary=has("MomentaryPanTiltSpace", "MomentaryZoomSpace"),
        position_3d=document.flag("isSupportPosition3D") is True,
        tells_position=document.flag("isSupportPTZCtrlStatus"),
        lockable=has("lockTime", "ManualPTZLockCap"),
        auto_tracking=has(AUTO_TRACKING),
        max_presets=document.numeric("maxPresetNum"),
        max_patrols=document.numeric("maxPatrolNum"),
        preset_name_length=document.numeric("PresetNameCap/maxPresetNameLen"),
    )


def parse_position(document: XmlNode | None) -> PtzPosition | None:
    """Return where a channel looks (``PTZStatus``); None when the document does not tell."""
    if document is None:
        return None
    position = PtzPosition(
        pan=_whole(document.numeric("AbsoluteHigh/azimuth")),
        tilt=_whole(document.numeric("AbsoluteHigh/elevation")),
        zoom=_whole(document.numeric("AbsoluteHigh/absoluteZoom")),
    )
    return None if position == PtzPosition() else position


def parse_patrols(document: XmlNode | None) -> tuple[Patrol, ...]:
    """Return the patrols of a ``PTZPatrolList``; one without a number cannot be told to start."""
    if document is None:
        return ()
    return tuple(
        Patrol(
            number,
            node.text("patrolName"),
            enabled=node.flag("enabled") is not False,
            stops=tuple(
                PatrolStop(preset, stop.numeric("seqSpeed"), _milliseconds(stop.numeric("delay")))
                for stop in node.all("PatrolSequenceList/PatrolSequence")
                # A slot nobody filled names preset 0
                if (preset := stop.numeric("presetID"))
            ),
        )
        for node in document.all("PTZPatrol")
        if (number := node.numeric("id"))
    )


def parse_patrol_state(document: XmlNode | None) -> PatrolState | None:
    """Return what a patrol does (``PTZPatrolStatus``); None without a document."""
    if document is None:
        return None
    written = (document.text("patrolStatus") or document.text("PTZPatrolStatus/patrolStatus") or "").lower()
    return PatrolState(written) if written in set(PatrolState) else PatrolState.OTHER


def parse_auxiliaries(document: XmlNode | None) -> tuple[Auxiliary, ...]:
    """Return the auxiliaries of a ``PTZAuxList`` that have an id."""
    if document is None:
        return ()
    return tuple(
        Auxiliary(auxiliary_id, _auxiliary_kind(node.text("type")), node.flag("status"))
        for node in document.all("PTZAux")
        if (auxiliary_id := node.text("id"))
    )


def parse_lock_time(document: XmlNode | None) -> int | None:
    """Return the seconds a channel stays locked (``LockPTZ``); 0 when it is not."""
    return None if document is None else document.numeric("lockTime")


def parse_auto_tracking(document: object) -> bool | None:
    """Return whether a channel follows what moves (``MoveAutoTracking``); None when it does not say."""
    body = document.get(AUTO_TRACKING) if isinstance(document, dict) else None
    enabled = body.get("enabled") if isinstance(body, dict) else None
    return None if enabled is None else str(enabled).strip().lower() in {"true", "1"}


def relayed_move_document(pan: int, tilt: int, zoom: int) -> str:
    """Return a move for a recorder to relay, every axis at 0 to stop.

    A recorder is told a zoom alone, without the pan and the tilt, and takes no zoom of 0
    beside them.
    """
    turning = pan or tilt
    axes: dict[str, int] = {}
    if turning or not zoom:
        axes |= {"pan": pan, "tilt": tilt}
    if zoom or not turning:
        axes["zoom"] = zoom
    return f"<PTZData>{_elements(axes)}</PTZData>"


def momentary_document(seconds: float, pan: int, tilt: int, zoom: int) -> str:
    """Return a move the device ends by itself after ``seconds``."""
    speeds = {"pan": pan, "tilt": tilt, "zoom": zoom}
    for axis, speed in speeds.items():
        _check(axis, speed, SPEED)
    milliseconds = round(seconds * 1000)
    if milliseconds <= 0:
        msg = f"a move lasts a millisecond or more, not {seconds} seconds"
        raise ValueError(msg)
    duration = _elements({"duration": milliseconds})
    return f"<PTZData>{_elements(speeds)}<Momentary>{duration}</Momentary></PTZData>"


def absolute_document(position: PtzPosition) -> str:
    """Return the move to a position; an axis it does not tell is left out."""
    axes = (
        ("elevation", "tilt", position.tilt, TILT),
        ("azimuth", "pan", position.pan, PAN),
        ("absoluteZoom", "zoom", position.zoom, ZOOM),
    )
    tenths = {
        element: round(_check(axis, value, limits) * TENTHS)
        for element, axis, value, limits in axes
        if value is not None
    }
    return f"<PTZData><AbsoluteHigh>{_elements(tenths)}</AbsoluteHigh></PTZData>"


def position_3d_document(start: tuple[int, int], end: tuple[int, int]) -> str:
    """Return the rectangle of the picture to look at, from one corner to the opposite one."""
    return (
        f"<Position3D><StartPoint>{_corner(*start)}</StartPoint>"
        f"<EndPoint>{_corner(*end)}</EndPoint></Position3D>"
    )


def lens_document(part: str, speed: int) -> str:
    """Return the move of the ``focus`` or the ``iris`` at a speed; 0 stops it."""
    root = f"{part.capitalize()}Data"
    return f"<{root}>{_elements({part: _check(part, speed, SPEED)})}</{root}>"


def auto_pan_document(speed: int) -> str:
    """Return the turning round and round at a speed; 0 stops it."""
    return f"<autoPanData>{_elements({'autoPan': _check('auto pan', speed, AUTO_PAN)})}</autoPanData>"


def preset_document(preset: int, name: str) -> str:
    """Return a preset to store, under its number and name."""
    return (
        f"<PTZPreset><enabled>true</enabled><id>{preset}</id>"
        f"<presetName>{escape(name)}</presetName></PTZPreset>"
    )


def lock_document(seconds: int) -> str:
    """Return the lock of a channel for some seconds; 0 unlocks it."""
    if seconds < 0:
        msg = f"a lock lasts 0 seconds or more, not {seconds}"
        raise ValueError(msg)
    return f"<LockPTZ><lockTime>{seconds}</lockTime></LockPTZ>"


def _corner(x: int, y: int) -> str:
    """Return a corner of the 3D positioning."""
    return _elements({"positionX": _check("x", x, SCREEN), "positionY": _check("y", y, SCREEN)})


def _elements(values: dict[str, int]) -> str:
    """Return one element per value, in their order."""
    return "".join(f"<{name}>{value}</{name}>" for name, value in values.items())


def _check[N: (int, float)](what: str, value: N, limits: tuple[int, int]) -> N:
    """Return a value within its limits; raise ``ValueError`` for one outside."""
    low, high = limits
    if not low <= value <= high:
        msg = f"{what} goes from {low} to {high}, not {value}"
        raise ValueError(msg)
    return value


def _whole(tenths: int | None) -> float | None:
    """Return a value written in tenths."""
    return None if tenths is None else tenths / TENTHS


def _milliseconds(value: int | None) -> timedelta | None:
    """Return a time written in milliseconds."""
    return None if value is None else timedelta(milliseconds=value)


def _auxiliary_kind(written: str | None) -> AuxiliaryKind:
    """Return the kind of an auxiliary (``WIPER``), whatever its case."""
    kind = (written or "").lower()
    return AuxiliaryKind(kind) if kind in set(AuxiliaryKind) else AuxiliaryKind.OTHER
