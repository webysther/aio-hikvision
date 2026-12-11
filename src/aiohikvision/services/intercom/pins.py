"""The door passwords of a door station: which are set, and setting or removing the public ones.

Besides each person's own, a door station keeps passwords that open its doors from its
keypad (16 public ones on a DS-KD8003) and a few for other uses (engineering, arming, duress).
It never gives a password back: its status (``/ISAPI/VideoIntercom/PrivilegePasswordStatus``)
says which are set, and for the public ones their name and lock. ``lockIDList`` is written as
a flag per lock (``[1, 0]`` lock 1, ``[0, 1]`` lock 2, as its web page sends it; ``[2]`` is
refused) and read back as the lock's number (``1``, ``2``), measured on a DS-KD8003 (V3.7.3).

A public password is set with ``PUT PrivilegePasswordCfg``, by a number of its own (public1
is 5, public2 6, public3 7, then public4 to public16 are 9 to 21: the table of the door
station's web page, and public2 measured as 6 on a DS-KD8003, V3.7.3). A set one is removed
with ``POST DeletePrivilegePasswordList``, which takes the account's password, as the web
page asks for it; ``PrivilegePasswordCfg`` with an empty password is refused ("The user's
password already exists").
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from collections.abc import Iterable

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

PINS_PATH = "/ISAPI/VideoIntercom/PrivilegePasswordStatus"
CONFIG_PATH = "/ISAPI/VideoIntercom/PrivilegePasswordCfg?format=json"
DELETE_PATH = "/ISAPI/VideoIntercom/DeletePrivilegePasswordList?format=json"
# The status names each password by an element ``<name>Configured``.
_CONFIGURED: Final = "Configured"

PUBLIC_TYPES: Final[dict[str, int]] = {
    "public1": 5,
    "public2": 6,
    "public3": 7,
    **{f"public{number}": number + 5 for number in range(4, 17)},
}
"""The number ``PrivilegePasswordCfg`` takes for each public password (8 is none of them), as
the door station's web page lists them."""
MIN_CODE_LENGTH: Final = 4
"""The fewest digits of a door password (``newPassword`` ``@min`` of a DS-KD8003)."""
MAX_CODE_LENGTH: Final = 6
"""The most digits of a door password (``newPassword`` ``@max`` of a DS-KD8003)."""
MAX_ALIAS_LENGTH: Final = 64
"""The longest name of a door password (``passwordAlias`` ``@max`` of a DS-KD8003)."""
LOCKS: Final = 2
"""The locks a public password chooses from (``lockIDList`` ``@min`` 1, ``@max`` 2 on a
DS-KD8003): one flag each."""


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
    """The numbers of the locks it opens (``lockIDList``, read back as ``1`` or ``2``), empty
    when the door station does not say. A DS-KD8003 (V3.7.3) lists lock 1 for a public password
    not set."""


def _lock_ids(node: XmlNode) -> tuple[int, ...]:
    """Return the lock numbers of a ``lockIDList`` (``2``, ``1,2`` or child elements); 0 is none."""
    values = [child.value or "" for child in node.children()] or [node.value or ""]
    parts = [part.strip() for value in values for part in value.split(",")]
    return tuple(int(part) for part in parts if part.isdigit() and int(part) > 0)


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


def _public_type(name: str) -> int:
    """Return the number of a public password; ValueError for any other name."""
    number = PUBLIC_TYPES.get(name)
    if number is None:
        msg = f"only the public door passwords are written (public1 to public16), not {name!r}"
        raise ValueError(msg)
    return number


async def _status_of(link: IsapiLink, name: str) -> DoorPassword | None:
    """Read the status of one door password; None when the door station does not list it."""
    return next((password for password in await read_door_passwords(link) if password.name == name), None)


async def set_door_password(link: IsapiLink, name: str, code: str, *, lock: int = 1, alias: str = "") -> None:
    """Set a public door password that is not set, and read it back (a write).

    ``ValueError`` before anything is sent for a name other than ``public1`` to ``public16``, a
    code that is not 4 to 6 digits, a lock other than 1 or 2, a name for it longer than 64, or a password
    already set (remove it first: changing one wants its old code). ``VerifyMismatch`` when the
    door station does not keep it. The code is never logged nor put in an error.
    """
    number = _public_type(name)
    if not (code.isdigit() and MIN_CODE_LENGTH <= len(code) <= MAX_CODE_LENGTH):
        msg = f"a door password is {MIN_CODE_LENGTH} to {MAX_CODE_LENGTH} digits"
        raise ValueError(msg)
    if not 1 <= lock <= LOCKS:
        msg = f"a door password opens lock 1 to {LOCKS}"
        raise ValueError(msg)
    if len(alias) > MAX_ALIAS_LENGTH:
        msg = f"a door password's name has at most {MAX_ALIAS_LENGTH} characters"
        raise ValueError(msg)
    current = await _status_of(link, name)
    if current is not None and current.configured:
        msg = f"{name} is set: remove it first"
        raise ValueError(msg)
    document = {
        "PrivilegePasswordCfg": {
            "passwordType": number,
            "newPassword": code,
            "lockIDList": [int(each == lock) for each in range(1, LOCKS + 1)],
            "passwordAlias": alias,
        }
    }
    await link.call("PUT", CONFIG_PATH, body=json.dumps(document), content_type="application/json")
    kept = await _status_of(link, name)
    if kept is None or not kept.configured:
        msg = f"{name} did not stick"
        raise VerifyMismatch(msg, 200, "verify", element="configured")
    if kept.alias != (alias or None):
        msg = f"the name of {name} did not stick"
        raise VerifyMismatch(msg, 200, "verify", element="passwordAlias")
    if kept.lock_ids != (lock,):
        msg = f"the lock of {name} did not stick"
        raise VerifyMismatch(msg, 200, "verify", element="lockIDList")


async def remove_door_passwords(link: IsapiLink, names: Iterable[str]) -> None:
    """Remove public door passwords, and check they are no longer set (a write).

    The door station asks for the password of the account the link signs in with, as its web
    page does. ``ValueError`` before anything is sent for a name other than ``public1`` to
    ``public16``, or none; ``VerifyMismatch`` when one is still set.
    """
    wanted = list(dict.fromkeys(names))
    numbers = [_public_type(name) for name in wanted]
    if not numbers:
        msg = "name a door password to remove"
        raise ValueError(msg)
    _, password = link.credentials
    document = {"passwordTypeList": numbers, "password": password}
    await link.call("POST", DELETE_PATH, body=json.dumps(document), content_type="application/json")
    still = {p.name for p in await read_door_passwords(link) if p.configured} & set(wanted)
    if still:
        msg = f"still set: {', '.join(sorted(still))}"
        raise VerifyMismatch(msg, 200, "verify", element="configured")
