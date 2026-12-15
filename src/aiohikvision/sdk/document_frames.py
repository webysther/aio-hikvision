"""An ISAPI event sent on the alarm channel of port 8000: the document of the alert stream, and its pictures.

The alarm is a header that names a boundary, then the parts it cuts, as the alert stream has them over HTTP.
Measured on loopback: Hikvision's SDK (6.1) took the document and the pictures of one built so.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from aiohikvision.isapi.wire.feed import FeedFrame, MultipartSplitter, boundary_of, frame_from_part

_HEAD_END: Final = b"\r\n\r\n"


@dataclass(frozen=True, slots=True)
class DocumentAlarm:
    """An event the device describes as ISAPI does, with the pictures of it."""

    event: FeedFrame = field(repr=False)
    """The event, as ``hik.events`` has it over HTTP: its ``document`` may name people and plates."""

    @property
    def type(self) -> str:
        """Its type as the device names it (``AccessControllerEvent``)."""
        return self.event.raw_type


def read_document(body: bytes) -> DocumentAlarm | None:
    """Read an ISAPI event; None for what is none."""
    head, _, parts = body.partition(_HEAD_END)
    named = (boundary_of(line) for line in head.decode(errors="replace").splitlines())
    boundary = next((name for name in named if name), None)
    if boundary is None:
        return None
    event: FeedFrame | None = None
    for part in MultipartSplitter(boundary).push(parts):
        item = frame_from_part(part)
        if isinstance(item, FeedFrame):
            event = event or item
        elif item is not None and event is not None:
            event.add_picture(item, part.name)
    return None if event is None else DocumentAlarm(event)


__all__ = ["DocumentAlarm", "read_document"]
