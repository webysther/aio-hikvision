"""The accounts of a device, who is logged in, and the addresses it locked out."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.models.accounts import Account, AccountLevel, Login, LoginLock
from aiohikvision.parsers.system import instant

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.xmlview import XmlNode

ACCOUNTS: Final = "/ISAPI/Security/users"
LOGINS: Final = "/ISAPI/Security/onlineUser"
LOGIN_LOCK: Final = "/ISAPI/System/userLock/config?format=json"
LOCKED_ADDRESSES: Final = "/ISAPI/System/userLock/lockedUsers?format=json"

_LEVELS: Final = {
    # Accounts say Administrator, logins admin
    "administrator": AccountLevel.ADMINISTRATOR,
    "admin": AccountLevel.ADMINISTRATOR,
    "operator": AccountLevel.OPERATOR,
    "viewer": AccountLevel.VIEWER,
}


def parse_accounts(document: XmlNode | None) -> tuple[Account, ...]:
    """Return the accounts of a ``UserList``: nothing else it holds of them is read."""
    if document is None:
        return ()
    return tuple(
        Account(number, name, _level(node.text("userLevel")), node.flag("enabled") is not False)
        for node in document.all("User")
        if (number := node.numeric("id")) and (name := node.text("userName"))
    )


def parse_logins(document: XmlNode | None) -> tuple[Login, ...]:
    """Return who is logged in, from an ``OnlineUserList``."""
    if document is None:
        return ()
    return tuple(
        Login(
            name,
            _level(node.text("type")),
            instant(node.text("loginTime")),
            node.text("clientAddress/ipAddress") or node.text("clientAddress/ipv6Address"),
        )
        for node in document.all("OnlineUser")
        if (name := node.text("name"))
    )


def parse_login_lock(document: object) -> LoginLock | None:
    """Return when an address is locked out, from a ``LockCfg``; None without one."""
    lock = document.get("LockCfg") if isinstance(document, dict) else None
    if not isinstance(lock, dict):
        return None
    return LoginLock(_count(lock.get("maxTryTimes")), _count(lock.get("lockedTime")))


def parse_locked_addresses(document: object) -> tuple[str, ...]:
    """Return the addresses of a ``List`` of ``IPAddress``."""
    listed = document.get("List") if isinstance(document, dict) else None
    entries = [item.get("IPAddress") for item in listed or () if isinstance(item, dict)]
    found = [entry.get("ipAddress") for entry in entries if isinstance(entry, dict)]
    return tuple(address for address in found if isinstance(address, str) and address)


def _level(written: str | None) -> AccountLevel | None:
    """Return what an account may do; None when the device does not say."""
    return _LEVELS.get(written.lower(), AccountLevel.OTHER) if written else None


def _count(value: object) -> int | None:
    """Return a number the device wrote as a number or as text; None for anything else."""
    text = str(value)
    return int(text) if text.isdecimal() else None
