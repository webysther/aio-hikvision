"""The accounts of a device, who is logged in, and what it locks out. Reads only.

Nothing here reads a password, nor writes an account: the library never changes who may log in.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.parsers.accounts import (
    ACCOUNTS,
    LOCKED_ADDRESSES,
    LOGIN_LOCK,
    LOGINS,
    parse_accounts,
    parse_locked_addresses,
    parse_login_lock,
    parse_logins,
)

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.accounts import Account, Login, LoginLock


class Accounts:
    """Who may log in to a device, who is, and which addresses it locked out.

    A device may show it to administrators only: to another account, as on a device without it,
    the answers are empty.
    """

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def all(self) -> tuple[Account, ...]:
        """Return the accounts: their names and what they may do."""
        return parse_accounts(await self.link.read_xml(ACCOUNTS, optional=True))

    async def logged_in(self) -> tuple[Login, ...]:
        """Return who is logged in now, since when and from where."""
        return parse_logins(await self.link.read_xml(LOGINS, optional=True))

    async def locked_addresses(self) -> tuple[str, ...]:
        """Return the IP addresses locked out after too many failed logins.

        A device locks the address that fails, not the account.
        """
        return parse_locked_addresses(await self.link.read_json(LOCKED_ADDRESSES, optional=True))

    async def login_lock(self) -> LoginLock | None:
        """Return how many failed logins lock an address, and for how long; None when not said."""
        return parse_login_lock(await self.link.read_json(LOGIN_LOCK, optional=True))
