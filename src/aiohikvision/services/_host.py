"""Point a document of a device at another server, leaving the rest as the device wrote it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.parsers.hosts import FORMAT, PORT, host_elements
from aiohikvision.services.write import read_back

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aiohikvision.isapi.wire.link import IsapiLink


async def point_at(
    link: IsapiLink,
    path: str,
    host: str | None,
    port: int | None,
    others: Mapping[str, str] | None = None,
) -> None:
    """Write a server's address and port, and ``others``, into the document at ``path``; check them.

    What is None stays as it is. A document holds only the element of the address it uses: the
    one of a host name is added beside an IP address, and the other way round. Anything else it
    lacks is ``Unsupported``, before anything is written.
    """
    raw = RawDocument(await link.read_text(path) or "")
    address = host_elements(host) if host is not None else {}
    edits = {**address, **({PORT: str(port)} if port is not None else {}), **(others or {})}
    for element, value in edits.items():
        added = element in address and raw.has(FORMAT)
        if not raw.set(element, value) and not (added and raw.insert_after(FORMAT, element, value)):
            msg = f"{path} has no element {element}"
            raise Unsupported(msg)
    await link.write_xml(path, raw.text)
    await read_back(link, path, edits)
