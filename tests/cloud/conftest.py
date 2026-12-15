"""The clouds, and accounts of them that do not wait for their turn."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import CloudAccount, HikConnectApp, HikConnectTeams
from aiohikvision.cloud._requests import Pace
from tests.fakes import FakeAppCloud, FakeCloud, FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Callable


@pytest.fixture
async def cloud() -> AsyncIterator[FakeCloud]:
    """Yield the cloud, a door station behind it."""
    async with FakeCloud(FakeIsapiDevice("door_station")) as fake:
        yield fake


@pytest.fixture
async def make_account(cloud: FakeCloud) -> AsyncIterator[Callable[..., CloudAccount]]:
    """Yield what makes an account of the cloud, with its keys unless given others."""
    async with aiohttp.ClientSession() as session:

        def make(app_key: str = cloud.app_key, secret_key: str = cloud.secret_key) -> CloudAccount:
            account = CloudAccount(app_key, secret_key, HikConnectTeams(cloud.address), session=session)
            account.route.pace = Pace(1000, 1.0)
            return account

        yield make


@pytest.fixture
async def app_cloud() -> AsyncIterator[FakeAppCloud]:
    """Yield the cloud of the app, a door station behind it."""
    async with FakeAppCloud(FakeIsapiDevice("door_station")) as fake:
        yield fake


@pytest.fixture
async def account(app_cloud: FakeAppCloud) -> AsyncIterator[CloudAccount]:
    """Yield an account of the app."""
    route = HikConnectApp(address=app_cloud.address)
    route.pace = Pace(1000, 1.0)
    async with CloudAccount(app_cloud.username, app_cloud.password, route) as made:
        yield made
