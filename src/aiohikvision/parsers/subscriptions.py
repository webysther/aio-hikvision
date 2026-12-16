"""A subscription to the events of a device: ``/ISAPI/Event/notification/subscribeEvent``.

The device answers the request with the events themselves, one part each, for as long as the
connection lasts; :func:`subscription_document` is what is asked, :func:`parse_subscription_limits`
what may be asked, :func:`parse_refused_events` what the device says it will not send.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from xml.sax.saxutils import escape

from aiohikvision.models.events import SubscribedEvent, Subscription, SubscriptionLimits

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

SUBSCRIBE: Final = "/ISAPI/Event/notification/subscribeEvent"
SUBSCRIBE_CAP: Final = "/ISAPI/Event/notification/subscribeEventCap"

_CODES: Final = (
    ("minorAlarm", "alarms"),
    ("minorException", "exceptions"),
    ("minorOperation", "operations"),
    ("minorEvent", "events"),
)
"""Where a document lists the minor codes of each major one, and the field that keeps them."""


def _codes(node: XmlNode, element: str) -> tuple[int, ...]:
    """Return the codes of a list, which the device writes in hexadecimal (``0x15,0x16``)."""
    codes = []
    for written in node.options(element) or (node.text(element) or "").split(","):
        try:
            codes.append(int(written.strip(), 0))
        except ValueError:
            continue
    return tuple(codes)


def _listed(node: XmlNode) -> tuple[SubscribedEvent, ...]:
    """Return the events a document lists (``Event``, at any depth)."""
    return tuple(
        SubscribedEvent(kind, **{field: _codes(event, element) for element, field in _CODES})
        for event in node.walk("Event")
        if (kind := event.text("type"))
    )


def _number(written: str | None) -> int | None:
    """Return an attribute as a number; None when it is missing or no number."""
    return int(written) if written is not None and written.isdigit() else None


def parse_subscription_limits(document: XmlNode | None) -> SubscriptionLimits | None:
    """Return what a device lets one subscribe to; None for a device without subscriptions."""
    if document is None:
        return None
    heartbeat = document.first("heartbeat")
    ends = heartbeat.attrs if heartbeat is not None else {}
    return SubscriptionLimits(
        heartbeat_min=_number(ends.get("min")),
        heartbeat_max=_number(ends.get("max")),
        by_type="list" in document.options("eventMode"),
        events=_listed(document),
    )


def parse_refused_events(document: XmlNode) -> tuple[str, ...]:
    """Return the types a ``SubscribeEventResponse`` says the device will not send."""
    refused = document.first("FailedEventList")
    return tuple(event.type for event in _listed(refused)) if refused is not None else ()


def subscription_document(subscription: Subscription) -> str:
    """Return what to send to subscribe."""
    return (
        '<SubscribeEvent version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<heartbeat>{subscription.heartbeat}</heartbeat>"
        f"<eventMode>{'list' if subscription.events else 'all'}</eventMode>"
        f"{_event_list(subscription.events)}"
        "</SubscribeEvent>"
    )


def _event_list(events: tuple[SubscribedEvent, ...]) -> str:
    """Return the list of the events wanted; nothing when all are."""
    if not events:
        return ""
    written = "".join(
        f"<Event><type>{escape(event.type)}</type>"
        + "".join(
            f"<{element}>{','.join(hex(code) for code in codes)}</{element}>"
            for element, field in _CODES
            if (codes := getattr(event, field))
        )
        + "</Event>"
        for event in events
    )
    return f"<EventList>{written}</EventList>"
