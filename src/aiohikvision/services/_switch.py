"""Switch a document's ``enabled`` on or off, leaving the rest as the device wrote it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.parsers.system import switched
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink


async def switch(
    link: IsapiLink, path: str, *, on: bool, element: str | None = None, number: int | None = None
) -> None:
    """Read a document, set its ``enabled`` (that of ``element`` ``number``), write it back, check.

    A device can answer 200 and keep the old value: read back, a document that switching
    would still change did not take the write, and raises ``VerifyMismatch``. Nothing is
    written to a document without that ``enabled``: ``Unsupported``.
    """
    text = await link.read_text(path) or ""
    if switched(text, on=True, element=element, number=number) == switched(
        text, on=False, element=element, number=number
    ):
        where = path if element is None else f"{element} {number} of {path}"
        msg = f"{where} has no element enabled"
        raise Unsupported(msg)
    await link.write_xml(path, switched(text, on=on, element=element, number=number))
    back = await link.read_text(path) or ""
    # Case does not count: a device may read "True" back for "true"
    if switched(back, on=on, element=element, number=number).lower() != back.lower():
        msg = f"{path} kept its old enabled"
        raise VerifyMismatch(msg, 200, element="enabled")
