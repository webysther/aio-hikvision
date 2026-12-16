"""The events of a device: where each one comes from, and how it stands."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime  # the dataclasses read their annotations


@dataclass(frozen=True, slots=True, order=True)
class EventSource:
    """An event a device notifies, on one channel: ``vmd`` on channel 2, ``io`` on input 1."""

    type: str
    """The type, as ISAPI names it, in lower case: ``vmd``, ``linedetection``, ``io``…"""
    channel: int = 1
    """The video channel, or the alarm input of an ``io`` event; 1 when the device names none."""

    def __str__(self) -> str:
        """Show the type and the channel: "vmd 2"."""
        return f"{self.type} {self.channel}"

    @property
    def kind(self) -> str:
        """What it is, whatever the device calls it: ``motion`` for ``vmd``, ``other`` when unknown.

        One of the values of ``aiohikvision.parsers.vocabulary.Kind`` (``motion``, ``tamper``,
        ``intrusion``, ``line_crossing``, ``io``…).
        """
        from aiohikvision.parsers.vocabulary import canonical  # noqa: PLC0415  # models import no parser

        return str(canonical(self.type))


@dataclass(frozen=True, slots=True)
class EventState:
    """How an event stands: on while the device reports it."""

    active: bool = False
    """Whether the device reports it now."""
    changed: datetime | None = None
    """When it last turned on or off; None while it never did."""
    count: int = 0
    """How many times the device posted it, as it counts (``activePostCount``)."""
    target: str | None = None
    """What the last detection saw, in lower case (``human``, ``vehicle``), when it said."""


@dataclass(frozen=True, slots=True)
class Trigger:
    """An event the device is set to notify, and how (``/ISAPI/Event/triggers``)."""

    source: EventSource
    """The event and its channel."""
    methods: frozenset[str]
    """How it notifies, in lower case: ``center`` (the alert stream), ``http``, ``record``…"""


@dataclass(frozen=True, slots=True)
class SubscribedEvent:
    """A type of event of a subscription, and of an access controller event its codes."""

    type: str
    """The type, as the device writes it: ``AccessControllerEvent``, ``VMD``…"""
    alarms: tuple[int, ...] = ()
    """The minor codes of its alarms (major 1), for an ``AccessControllerEvent``."""
    exceptions: tuple[int, ...] = ()
    """The minor codes of its exceptions (major 2)."""
    operations: tuple[int, ...] = ()
    """The minor codes of its operations (major 3)."""
    events: tuple[int, ...] = ()
    """The minor codes of its events (major 5): who was let through, the doors."""


@dataclass(frozen=True, slots=True)
class SubscriptionLimits:
    """What a device lets one subscribe to (``/ISAPI/Event/notification/subscribeEventCap``)."""

    heartbeat_min: int | None
    """The shortest time between heartbeats it takes, in seconds; None when it does not say."""
    heartbeat_max: int | None
    """The longest one."""
    by_type: bool
    """Whether it takes a list of events, instead of all of them."""
    events: tuple[SubscribedEvent, ...]
    """The events it lists, each with the codes it has. One it leaves out may come all the same when
    all are asked for: the door contacts of a DS-KV6124 (V3.9.0) do."""

    def event(self, kind: str) -> SubscribedEvent | None:
        """Return an event it lists, by its type in any case; None when it does not list it."""
        return next((event for event in self.events if event.type.lower() == kind.lower()), None)


@dataclass(frozen=True, slots=True)
class Subscription:
    """What to ask a device for, to have its events as they happen (``subscribeEvent``)."""

    heartbeat: int = 5
    """Every how many seconds the device says it is there. It holds a subscription cut without a word
    for three of them, refusing another meanwhile: a short one comes back sooner."""
    events: tuple[SubscribedEvent, ...] = ()
    """The events wanted, each from :class:`SubscriptionLimits`; every event when empty."""
