"""Device-side event triggers and the "notify surveillance center" linkage."""

from __future__ import annotations

import re
from dataclasses import dataclass

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import XmlNode, parse
from aiohikvision.parsers.ids import seg, token_id
from aiohikvision.parsers.vocabulary import Kind, canonical
from aiohikvision.services.write import VerifyMismatch

LIST_PATH = "/ISAPI/Event/triggers"
# The notification list as a firmware may write it: with a namespace prefix (``hik:``), in any
# case, its closing tag or an empty element (``<EventTriggerNotificationList />``, attributes too)
_PREFIX = r"(?P<prefix>[^\s<>/:]+:)?"
_LIST_CLOSE = re.compile(rf"</{_PREFIX}EventTriggerNotificationList\s*>", re.IGNORECASE)
_LIST_EMPTY = re.compile(
    rf"<{_PREFIX}(?P<name>EventTriggerNotificationList)(?P<attrs>\s+[^\s/>][^>]*?)?\s*/>", re.IGNORECASE
)


def _center_entry(prefix: str) -> str:
    """The center notification, its elements in the list's namespace prefix (none: ``""``)."""
    return (
        f"<{prefix}EventTriggerNotification><{prefix}id>center</{prefix}id>"
        f"<{prefix}notificationMethod>center</{prefix}notificationMethod>"
        f"<{prefix}notificationRecurrence>beginning</{prefix}notificationRecurrence>"
        f"</{prefix}EventTriggerNotification>"
    )


@dataclass(slots=True)
class TriggerLink:
    """Which notification methods a device-side trigger uses."""

    trigger_id: str
    """The trigger's id, as its path takes it (``VMD-1``…)."""
    kind: Kind
    """The event, in the library's vocabulary."""
    raw_type: str
    """The event type as the device writes it (``VMD``, ``fielddetection``…)."""
    channel_id: str | None
    """The video channel or input port the trigger watches; None when it names neither."""
    methods: set[str]
    """How the device notifies the event, in lower case (``center``, ``email``, ``ftp``, ``record``…)."""

    @property
    def notifies_center(self) -> bool:
        """Whether the device posts the event to its alert stream (the center)."""
        return "center" in self.methods


def parse_triggers(document: XmlNode | None) -> list[TriggerLink]:
    """Return the triggers of ``/ISAPI/Event/triggers`` and how each notifies its event.

    A trigger without an event type, or with an id unsafe in a path, is left out.
    """
    if document is None:
        return []
    links: list[TriggerLink] = []
    for node in document.walk("EventTrigger"):
        raw_type = node.text("eventType")
        trigger_id = token_id(node.text("id"))
        if not raw_type or not trigger_id:
            continue
        channel = (
            node.text("videoInputChannelID")
            or node.text("dynVideoInputChannelID")
            or node.text("inputIOPortID")
            or node.text("dynInputIOPortID")
        )
        methods = {(m.value or "").lower() for m in node.walk("notificationMethod") if m.value}
        links.append(TriggerLink(trigger_id, canonical(raw_type), raw_type, channel, methods))
    return links


def add_center(document_text: str) -> str | None:
    """Return the trigger document with a center notification added, or None if present.

    None too when the trigger has no notification list to add it to. The document is edited as
    text, so the rest of it reaches the device as it came.
    """
    if any((m.value or "").lower() == "center" for m in parse(document_text).walk("notificationMethod")):
        return None
    closes = list(_LIST_CLOSE.finditer(document_text))
    if closes:
        close = closes[-1]
        entry = _center_entry(close["prefix"] or "")
        return document_text[: close.start()] + entry + document_text[close.start() :]
    empties = list(_LIST_EMPTY.finditer(document_text))
    if not empties:
        return None
    empty = empties[-1]
    prefix = empty["prefix"] or ""
    name = prefix + empty["name"]
    return (
        document_text[: empty.start()]
        + f"<{name}{empty['attrs'] or ''}>"
        + _center_entry(prefix)
        + f"</{name}>"
        + document_text[empty.end() :]
    )


async def ensure_center(link: IsapiLink, trigger_id: str, *, dry_run: bool) -> bool:
    """Add the center linkage to one trigger. Returns True when a change is (or would be) made."""
    path = f"{LIST_PATH}/{seg(trigger_id)}"
    current = (await link.call("GET", path)).text
    updated = add_center(current)
    if updated is None:
        return False
    if dry_run:
        return True
    await link.write_xml(path, updated)
    check = await link.read_xml(path)
    if check is None or not any(
        (m.value or "").lower() == "center" for m in check.walk("notificationMethod")
    ):
        raise VerifyMismatch(f"trigger {trigger_id} still lacks the center linkage", 200)
    return True
