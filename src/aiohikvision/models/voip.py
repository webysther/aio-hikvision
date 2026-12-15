"""The account a door station registers with a SIP server, and the numbers it calls by P2P.

A door station speaks plain SIP: it registers over UDP, with a server given by its address and
port, and answers the server's digest challenge. It has no setting for TCP or TLS, for a SIP
domain (realm) that differs from the address of the server, nor for an outbound proxy: a server
that requires one of them cannot be used without a PBX in between.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from aiohikvision.errors import HikvisionError
from aiohikvision.models.intercom import FieldLimits

if TYPE_CHECKING:
    from collections.abc import Mapping

SIP_PORT: Final = 5060
"""The port SIP servers listen on unless told otherwise (RFC 3261)."""
HIGHEST_PORT: Final = 65535
ALWAYS: Final = {
    "server": FieldLimits(1),
    "port": FieldLimits(1, HIGHEST_PORT),
    "number": FieldLimits(1),
    "user_name": FieldLimits(1),
    "password": FieldLimits(1),
}
"""What no door station takes otherwise, for one that does not say what it takes."""
# The address of a server alone: no "sip:", path, user or port ("host:5060"; an IPv6 address has
# more than one colon)
_ADDRESS: Final = re.compile(r"[^\s/@:]+|[0-9A-Fa-f:.]*:[0-9A-Fa-f:.]*:[0-9A-Fa-f:.]*")


class AccountRefused(HikvisionError, ValueError):  # noqa: N818  # named for what happened
    """The door station does not take a value of an account: nothing was sent.

    The message names the field and what it takes, never the value.
    """

    translation_key = "account_refused"

    def __init__(self, field_name: str, limits: FieldLimits, reason: str) -> None:
        """Say which field of :class:`VoipAccount` was refused, and what it takes."""
        super().__init__(f"{field_name}: {reason}")
        self.field = field_name
        """The field of :class:`VoipAccount`: ``password``."""
        self.limits = limits
        """What it takes: the shortest and longest text, the lowest and highest number."""


@dataclass(frozen=True, slots=True, kw_only=True)
class VoipAccount:
    """The account of a SIP server a door station registers with."""

    server: str
    """The address of the server: an IP address, or a host name the door station can resolve."""
    number: str
    """The number (extension) it registers as: the user of its SIP address. It may have letters."""
    port: int = SIP_PORT
    """The UDP port of the server."""
    user_name: str | None = None
    """The user name it logs in with, where the server tells it from the number (3CX's
    *Authentication ID*); None for the number."""
    password: str | None = field(default=None, repr=False)
    """The password it logs in with; None keeps the one it has."""
    display_name: str | None = None
    """The name those it calls see; None keeps the one it has."""
    expires: int | None = None
    """How long a registration lasts, in minutes; None keeps what it has."""

    @property
    def login(self) -> str:
        """The user name it logs in with: the number, when it has none of its own."""
        return self.number if self.user_name is None else self.user_name

    def check(self, limits: Mapping[str, FieldLimits]) -> None:
        """Raise :class:`AccountRefused` for the first value out of ``limits`` (``Voip.limits``)."""
        values: dict[str, str | int | None] = {
            "server": self.server,
            "port": self.port,
            "number": self.number,
            "user_name": self.login,
            "password": self.password,
            "display_name": self.display_name,
            "expires": self.expires,
        }
        for name, value in values.items():
            taken = limits.get(name) or ALWAYS.get(name)
            if value is not None and taken is not None:
                _check(name, value, taken)
        if not _ADDRESS.fullmatch(self.server):
            name, reason = "server", "an address alone, without its port nor sip:"
            raise AccountRefused(name, limits.get(name) or ALWAYS[name], reason)


def _check(name: str, value: str | int, limits: FieldLimits) -> None:
    """Raise ``AccountRefused`` for a number, or the length of a text, out of its limits."""
    size, unit = (value, "") if isinstance(value, int) else (len(value), " characters")
    if limits.minimum is not None and size < limits.minimum:
        raise AccountRefused(name, limits, f"at least {limits.minimum}{unit}")
    if limits.maximum is not None and size > limits.maximum:
        raise AccountRefused(name, limits, f"at most {limits.maximum}{unit}")


@dataclass(frozen=True, slots=True)
class P2pNumber:
    """A number a door station calls by P2P: straight to an address, without a SIP server."""

    id: int
    """Its id on the device, which ``Voip.change_p2p_number`` and ``remove_p2p_numbers`` take."""
    number: int
    """The number, as its rooms and buttons call it."""
    address: str = field(repr=False)
    """The address it calls."""
    port: int = SIP_PORT
    """The UDP port it calls."""
    period: int | None = None
    """The phase of the community; None when the device does not say."""
    building: int | None = None
    """The building; None when the device does not say."""
    unit: int | None = None
    """The unit; None when the device does not say."""


__all__ = ["SIP_PORT", "AccountRefused", "P2pNumber", "VoipAccount"]
