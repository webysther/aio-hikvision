"""The events a device notifies, from ``/ISAPI/Event/triggers`` or ``/ISAPI/Event/triggersCap``."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.models.events import EventSource, Trigger
from aiohikvision.parsers.vocabulary import Kind, canonical

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.isapi.wire.xmlview import XmlNode

EVENT_TRIGGERS: Final = "/ISAPI/Event/triggers"
TRIGGERS_CAP: Final = "/ISAPI/Event/triggersCap"
LEGACY_TRIGGERS: Final = "/Event/triggers"
"""The list of triggers as cameras served it before ISAPI, its triggers numbered by their place: some
that fail on :data:`EVENT_TRIGGERS` still answer it (pyHik #62: a DS-2CD2386G2-I and a DS-2CV2046G0-IDW
of 2020, whose ``/ISAPI/Event/triggers`` answered HTTP 500)."""

CHANNEL_ELEMENTS: Final = (
    "dynVideoInputChannelID",
    "videoInputChannelID",
    "dynInputIOPortID",
    "inputIOPortID",
)
"""Where a trigger names its channel, the dynamic id first: a recorder numbers its streams by it."""

SCENE_CHANGE_CAPABILITY: Final = "SmartCap/isSupportSceneChangeDetection"
"""The flag of the device's capabilities that says it detects a scene change: many that do leave
its trigger out of the list, and serve it alone."""

CHANNEL_TRIGGERS: Final = {
    Kind.MOTION: ("VMD", "vmd"),
    Kind.TAMPER: ("tamper", "tamperdetection"),
    Kind.VIDEO_LOSS: ("videoloss", "videoloss"),
    Kind.SCENE_CHANGE: ("scenechangedetection", "scenechangedetection"),
    Kind.INTRUSION: ("fielddetection", "fielddetection"),
    Kind.LINE_CROSSING: ("linedetection", "linedetection"),
    Kind.REGION_ENTRANCE: ("regionEntrance", "regionentrance"),
    Kind.REGION_EXITING: ("regionExiting", "regionexiting"),
    Kind.FACE: ("facedetection", "facedetection"),
    Kind.THERMOMETRY: ("thermometry", "thermometry"),
}
"""The events of a video channel: what its trigger's id starts with (``VMD-2``), and its type."""


CAP_SUFFIX: Final = "TriggerCap"
"""``triggersCap`` lists one ``<type>TriggerCap`` element per event the device can notify."""

CAP_TYPES: Final = {
    "motiondetection": "vmd",
    "illacces": "illaccess",
    "linedetect": "linedetection",
    "fileddetect": "fielddetection",
}
"""Capabilities named unlike the events they stand for (the first two as pyHik 0.5.0 found on cameras)."""


def parse_triggers(document: XmlNode | None, *, numbered: bool = False) -> tuple[Trigger, ...]:
    """Return the triggers of an ``EventTriggerList``, in its order.

    ``numbered``: their ids are their places in the list, as Hikvision's CGI numbers them
    (``4``), and say nothing of the channel.
    """
    if document is None:
        return ()
    return tuple(
        trigger
        for node in document.walk("EventTrigger")
        if (trigger := parse_trigger(node, numbered=numbered)) is not None
    )


def parse_trigger(node: XmlNode | None, *, numbered: bool = False) -> Trigger | None:
    """Return an ``EventTrigger``; None without one, or when it names no event.

    ``numbered`` as in :func:`parse_triggers`.
    """
    event = "" if node is None else (node.text("eventType") or "").lower()
    if node is None or not event:
        return None
    methods = frozenset(method.value.lower() for method in node.walk("notificationMethod") if method.value)
    return Trigger(EventSource(event, _channel(node, numbered=numbered)), methods)


def _channel(node: XmlNode, *, numbered: bool) -> int:
    """Return the channel a trigger names, in the first of ``CHANNEL_ELEMENTS`` it has.

    Without any, the number its id ends with (``VMD-2``): some firmwares write it only there,
    unless the triggers are only ``numbered``; else 1.
    """
    named = next((number for element in CHANNEL_ELEMENTS if (number := node.numeric(element))), None)
    if named is not None:
        return named
    if numbered:
        return 1
    _, _, suffix = (node.text("id") or "").rpartition("-")
    return (int(suffix) if suffix.isdecimal() else 0) or 1


def trigger_path(kind: Kind, channel: int) -> str:
    """Return where the trigger of an event of ``CHANNEL_TRIGGERS`` is, alone."""
    return f"{EVENT_TRIGGERS}/{CHANNEL_TRIGGERS[kind][0]}-{channel}"


def unlisted_events(
    triggers: tuple[Trigger, ...], advertised: dict[int, tuple[str, ...]], channels: Iterable[int]
) -> tuple[tuple[Kind, int], ...]:
    """Return the events the channels advertise whose triggers the list leaves out."""
    listed = {(canonical(trigger.source.type), trigger.source.channel) for trigger in triggers}
    wanted = (
        (kind, channel)
        for channel in channels
        for kind in map(canonical, advertised.get(channel, ()))
        if kind in CHANNEL_TRIGGERS
    )
    return tuple(dict.fromkeys(event for event in wanted if event not in listed))


def parse_triggers_cap(document: XmlNode | None) -> tuple[EventSource, ...]:
    """Return the events of a ``triggersCap`` document, once each, on channel 1.

    It says what the device can notify, not on which channel: the devices that need it are
    cameras of one channel.
    """
    if document is None:
        return ()
    types = (
        child.name.removesuffix(CAP_SUFFIX).lower()
        for child in document.children()
        if child.name.endswith(CAP_SUFFIX)
    )
    return tuple(dict.fromkeys(EventSource(CAP_TYPES.get(name, name)) for name in types))


def parse_channel_capabilities(document: XmlNode | None) -> dict[int, tuple[str, ...]]:
    """Return event names each channel advertises in its event channel capabilities."""
    if document is None:
        return {}
    return {
        channel: tuple(node.options("eventType"))
        for node in document.all("ChannelEventCap")
        if (channel := node.numeric("channelID"))
    }
