"""Switch a document's ``enabled`` on or off, leaving the rest as the device wrote it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.parsers.system import switched

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink


async def switch(
    link: IsapiLink, path: str, *, on: bool, element: str | None = None, number: int | None = None
) -> None:
    """Read a document, set its ``enabled`` (that of ``element`` ``number``), and write it back."""
    text = await link.read_text(path) or ""
    await link.write_xml(path, switched(text, on=on, element=element, number=number))
