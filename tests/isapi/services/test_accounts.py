"""The accounts of a device, who is logged in and what it locks out. The answers are made up."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.models.accounts import Account, AccountLevel, Login, LoginLock
from aiohikvision.parsers.accounts import parse_locked_addresses, parse_login_lock
from aiohikvision.services.accounts import Accounts
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

USERS = """<UserList version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<User><id>1</id><enabled>true</enabled><userName>admin</userName><password>never-read</password>
<userLevel>Administrator</userLevel></User>
<User><id>2</id><enabled>false</enabled><userName>REDACTED</userName><userLevel>Viewer</userLevel></User>
<User><id>3</id><userName>guest</userName></User>
<User><id>4</id><userName>robot</userName><userLevel>Installer</userLevel></User>
<User><id>5</id></User><User><userName>no id</userName></User>
</UserList>"""
ONLINE = """<OnlineUserList>
<OnlineUser><id>1</id><name>admin</name><type>admin</type><loginTime>2026-01-01T12:00:00+01:00</loginTime>
<clientAddress><ipAddress>192.0.2.20</ipAddress></clientAddress></OnlineUser>
<OnlineUser><id>2</id><name>guest</name><loginTime>2026-01-01T12:00:00</loginTime>
<clientAddress><ipv6Address>2001:db8::2</ipv6Address></clientAddress></OnlineUser>
<OnlineUser><id>3</id></OnlineUser></OnlineUserList>"""


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def accounts_of(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> Accounts:
    server = await serve(fake)
    return Accounts(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


async def test_the_accounts_and_who_is_logged_in(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents["/ISAPI/Security/users"] = USERS
    fake.documents["/ISAPI/Security/onlineUser"] = ONLINE
    accounts = await accounts_of(serve, session, fake)
    found = await accounts.all()
    assert found == (
        Account(1, "admin", AccountLevel.ADMINISTRATOR),
        Account(2, "REDACTED", AccountLevel.VIEWER, enabled=False),
        Account(3, "guest"),
        Account(4, "robot", AccountLevel.OTHER),
    )
    assert "never-read" not in repr(found)
    assert await accounts.logged_in() == (
        Login("admin", AccountLevel.ADMINISTRATOR, datetime(2026, 1, 1, 11, tzinfo=UTC), "192.0.2.20"),
        Login("guest", address="2001:db8::2"),
    )


async def test_the_addresses_locked_out(serve, session) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents["/ISAPI/System/userLock/lockedUsers?format=json"] = json.dumps(
        {
            "List": [
                {"IPAddress": {"ipVersion": "v4", "ipAddress": "192.0.2.66"}},
                {"IPAddress": {"ipVersion": "v6", "ipAddress": "2001:db8::66"}},
                {"IPAddress": {"ipVersion": "v4"}},
                {"IPAddress": "192.0.2.67"},
                "not an entry",
            ]
        }
    )
    fake.documents["/ISAPI/System/userLock/config?format=json"] = json.dumps(
        {"LockCfg": {"maxTryTimes": "5", "lockedTime": 1800}}
    )
    accounts = await accounts_of(serve, session, fake)
    assert await accounts.locked_addresses() == ("192.0.2.66", "2001:db8::66")
    assert await accounts.login_lock() == LoginLock(5, 1800)


async def test_a_device_that_says_nothing(serve, session) -> None:
    accounts = await accounts_of(serve, session, FakeIsapiDevice("nvr"))
    assert await accounts.all() == ()
    assert await accounts.logged_in() == ()
    assert await accounts.locked_addresses() == ()
    assert await accounts.login_lock() is None
    assert parse_locked_addresses({"List": None}) == ()
    assert parse_login_lock({"LockCfg": {}}) == LoginLock()
    assert parse_login_lock({"LockCfg": []}) is None
