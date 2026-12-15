"""The accounts of a device, who is logged in, and the addresses it locked out: never a password."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime  # the dataclasses read their annotations

from aiohikvision.models._coded import CodedEnum, coded


@coded(ADMINISTRATOR=1, OPERATOR=2, VIEWER=3, OTHER=4)
class AccountLevel(CodedEnum):
    """What an account may do, from most to least."""

    ADMINISTRATOR = "administrator"
    """Everything, other accounts included."""
    OPERATOR = "operator"
    """The settings its permissions give it."""
    VIEWER = "viewer"
    """Mostly to look."""
    OTHER = "other"
    """A level this library does not know."""


@dataclass(frozen=True, slots=True)
class Account:
    """An account of a device (``/ISAPI/Security/users``)."""

    id: int
    """Its number on the device: the administrator the device came with is 1."""
    name: str
    """The name it logs in with."""
    level: AccountLevel | None = None
    """What it may do; None when the device does not say."""
    enabled: bool = True
    """Whether it can log in; True when the device does not say."""


@dataclass(frozen=True, slots=True)
class Login:
    """Someone logged in to a device now (``/ISAPI/Security/onlineUser``)."""

    name: str
    """The account's name."""
    level: AccountLevel | None = None
    """What the account may do; None when the device does not say."""
    since: datetime | None = None
    """When it logged in; None when the device gives no time, or one without its offset from UTC."""
    address: str | None = None
    """The IP address it came from; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class LoginLock:
    """When a device locks out an address that fails to log in (``/ISAPI/System/userLock/config``)."""

    attempts: int | None = None
    """How many failed logins lock an address; None when the device does not say."""
    seconds: int | None = None
    """How long it stays locked, in seconds; None when the device does not say."""
