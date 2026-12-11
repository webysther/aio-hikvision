"""The door passwords of a door station: which are set.

Besides each person's own, a door station keeps passwords that open its doors from its
keypad (16 public ones on a DS-KD8003) and a few for other uses (engineering, arming, duress).
It never gives a password back: its status (``/ISAPI/VideoIntercom/PrivilegePasswordStatus``)
says which are set, and for the public ones their name and locks. Writing them
(``PrivilegePasswordCfg``) is not offered: the numbers it takes for each password (its
capabilities list 5, 6, 7 and 9 to 21 on a DS-KD8003, V3.7.3) are not measured against the
names the status uses.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

PINS_PATH = "/ISAPI/VideoIntercom/PrivilegePasswordStatus"
# The status names each password by an element ``<name>Configured``.
_CONFIGURED: Final = "Configured"


@dataclass(frozen=True, slots=True)
class DoorPassword:
    """A door password of a door station: whether it is set, never what it is."""

    name: str
    """Its name as the door station writes it: ``public1`` to ``public16``, ``engineering``,
    ``setupAlarm``, ``householderUnlock``, ``antiHijacking`` (duress), ``sendCard``."""
    configured: bool
    """Whether it is set."""
    alias: str | None = None
    """The name a person gave it on the door station (``passwordAlias``); None without one."""
    lock_ids: tuple[int, ...] = ()
    """Its ``lockIDList`` as the door station writes it, empty when it does not say. On a
    DS-KD8003 (V3.7.3) every public password reads ``1``, set or not; whether these are lock
    numbers or a flag per lock is not measured."""


def _lock_ids(node: XmlNode) -> tuple[int, ...]:
    """Return the numbers of a ``lockIDList``, written as ``1,0`` or as child elements."""
    values = [child.value or "" for child in node.children()] or [node.value or ""]
    return tuple(int(part) for value in values for part in value.split(",") if part.strip().isdigit())


def parse_door_passwords(document: XmlNode | None) -> tuple[DoorPassword, ...]:
    """Return each door password of the status, in its order; empty without a status."""
    if document is None:
        return ()
    details = {
        name: info
        for info in document.walk("passwordInfo")
        if (name := info.text("passwordType")) is not None
    }
    passwords = []
    for node in document.children():
        if not node.name.endswith(_CONFIGURED) or node.name == _CONFIGURED:
            continue
        name = node.name.removesuffix(_CONFIGURED)
        info = details.get(name)
        locks = info.first("lockIDList") if info is not None else None
        passwords.append(
            DoorPassword(
                name=name,
                configured=(node.value or "").lower() == "true",
                alias=info.text("passwordAlias") if info is not None else None,
                lock_ids=_lock_ids(locks) if locks is not None else (),
            )
        )
    return tuple(passwords)


async def read_door_passwords(link: IsapiLink) -> tuple[DoorPassword, ...]:
    """Read which door passwords are set; empty when the door station does not say."""
    return parse_door_passwords(await link.read_xml(PINS_PATH, optional=True))
