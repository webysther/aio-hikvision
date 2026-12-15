"""The cloud, and an account of it that does not wait for its turn."""

from __future__ import annotations

from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import CloudAccount
from aiohikvision.cloud.account import Pace
from tests.fakes import FakeCloud, FakeIsapiDevice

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
            account = CloudAccount(app_key, secret_key, cloud.address, session=session)
            account._pace = Pace(1000, 1.0)
            return account

        yield make
