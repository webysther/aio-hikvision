"""An account of Hik-Connect for Teams, on a double of it: keys, token, pace and devices."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

import aiohttp
import pytest

from aiohikvision import (
    BadCredentials,
    CloudAccount,
    CloudDevice,
    CloudRegion,
    DeviceRejected,
    Forbidden,
    HikConnectTeams,
    NotIsapi,
    Unreachable,
)
from aiohikvision.cloud import teams
from aiohikvision.cloud._requests import Pace
from aiohikvision.cloud.statuses import RelayRefused
from aiohikvision.cloud.teams import ADDRESSES, DEVICES_PATH, TOKEN_PATH, address_of
from aiohikvision.isapi.wire.faults import AuthHiccup, NameNotResolved, TlsUntrusted
from tests.fakes.cloud import DEVICE_ID, SERIAL, entry

if TYPE_CHECKING:
    from collections.abc import Callable

    from tests.fakes import FakeCloud

type MakeAccount = Callable[..., CloudAccount]


def token_requests(cloud: FakeCloud) -> int:
    """Count the tokens asked for."""
    return sum(path == TOKEN_PATH for path, _ in cloud.requests)


# ------------------------------------------------------------------- regions


def test_every_region_has_an_address_of_the_cloud() -> None:
    """A region, or its name, is a server; each has its own."""
    assert {address_of(region) for region in CloudRegion} == set(ADDRESSES.values())
    assert len(ADDRESSES) == len(set(ADDRESSES.values())) == len(CloudRegion)
    assert address_of("europe") == ADDRESSES[CloudRegion.EUROPE]
    assert address_of("https://cloud.example/somewhere") == "https://cloud.example"
    assert address_of("http://127.0.0.1:8080") == "http://127.0.0.1:8080"


@pytest.mark.parametrize(
    "region", ["", "mars", "http://cloud.example", "http://192.0.2.1", "ftp://x", "https://["]
)
def test_an_address_the_keys_would_be_readable_on_is_refused(region: str) -> None:
    """Plain HTTP is for this machine only."""
    with pytest.raises(ValueError, match="https://"):
        address_of(region)


# --------------------------------------------------------------------- token


async def test_a_token_is_kept_and_renewed(
    cloud: FakeCloud, make_account: MakeAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    """One token does for many requests, asked at once too; an old one is replaced before it expires."""
    account = make_account()
    await asyncio.gather(account.devices(), account.devices())
    assert token_requests(cloud) == 1
    monkeypatch.setattr(teams, "RENEW_TOKEN_AFTER", 0.0)
    account.replace_credentials(*account.secrets)
    await account.log_in()
    await account.log_in()
    assert token_requests(cloud) == 3


async def test_an_expired_token_is_replaced_at_once(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """The request the cloud did nothing with is sent again, with a new token."""
    account = make_account()
    await account.log_in()
    cloud.tokens.clear()
    assert len(await account.devices()) == 1
    assert cloud.tokens_given == 2


async def test_a_token_replaced_meanwhile_is_not_asked_for_twice(
    cloud: FakeCloud, make_account: MakeAccount
) -> None:
    """Two requests refused for the same token get one new one."""
    account = make_account()
    await account.log_in()
    cloud.tokens.clear()
    await asyncio.gather(account.devices(), account.devices())
    assert cloud.tokens_given == 2


async def test_a_cloud_that_refuses_its_own_tokens(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """It is tried twice, never forever, and the keys stay good."""
    cloud.gives_dead_tokens = True
    account = make_account()
    with pytest.raises(AuthHiccup):
        await account.devices()
    assert cloud.tokens_given == 2
    assert account.refused is None


async def test_another_refusal_of_the_second_try(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """After a new token, what the cloud says of the request itself is raised."""
    account = make_account()
    await account.log_in()
    cloud.tokens.clear()
    given = cloud._give_token

    def refuse_next(keys: dict[str, str]) -> object:
        cloud.refusals[DEVICES_PATH] = "OPEN000025"
        return given(keys)

    cloud._give_token = refuse_next  # type: ignore[assignment,method-assign]  # a step of the double
    with pytest.raises(RelayRefused, match="OPEN000025"):
        await account.devices()


# ---------------------------------------------------------------------- keys


@pytest.mark.parametrize("wrong", [{"app_key": "not-the-right-one"}, {"secret_key": "not-the-right-one"}])
async def test_refused_keys_stop_the_account(
    cloud: FakeCloud, make_account: MakeAccount, caplog: pytest.LogCaptureFixture, wrong: dict[str, str]
) -> None:
    """They are tried once; right ones start it again."""
    account = make_account(**wrong)
    for _ in range(3):
        with pytest.raises(BadCredentials):
            await account.devices()
    assert len(cloud.requests) == 1
    assert caplog.text.count("refused the credentials") == 1
    account.replace_credentials(cloud.app_key, cloud.secret_key)
    assert len(await account.devices()) == 1


async def test_keys_refused_later_stop_it_too(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """Keys taken back while the token holds."""
    account = make_account()
    cloud.refusals[DEVICES_PATH] = "OPEN000001"
    with pytest.raises(BadCredentials):
        await account.devices()
    assert isinstance(account.refused, BadCredentials)


async def test_keys_replaced_meanwhile_are_not_stopped(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """The refusal of the old keys says nothing of the new ones."""
    account = make_account(secret_key="the-old-secret")  # noqa: S106
    asking = asyncio.create_task(account.log_in())
    await asyncio.sleep(0)
    account.replace_credentials(cloud.app_key, cloud.secret_key)
    with pytest.raises(BadCredentials):
        await asking
    assert account.refused is None
    await account.log_in()


async def test_the_keys_are_never_shown(
    cloud: FakeCloud, make_account: MakeAccount, caplog: pytest.LogCaptureFixture
) -> None:
    """Neither the log, an error nor the account itself has a key or a token."""
    caplog.set_level(logging.DEBUG)
    account = make_account()
    await account.devices()
    logging.getLogger("aiohikvision.cloud.teams").warning(
        "%s %s hcc.token-1", cloud.app_key, cloud.secret_key
    )
    shown = caplog.text + repr(account)
    for secret in (cloud.app_key, cloud.secret_key, "hcc.token-1"):
        assert secret not in shown


# -------------------------------------------------------------------- server


@pytest.mark.parametrize(
    "server",
    [
        "https://isgp-team.hikcentralconnect.com",
        "https://hikcentralconnectru.com",
        "https://IEU.hikcentralconnect.com/x",
    ],
)
def test_the_servers_of_the_cloud_are_trusted(server: str) -> None:
    """The account may live on another server of the cloud."""
    route = HikConnectTeams(CloudRegion.EUROPE)
    assert route._server(server).startswith("https://")
    assert route._server(None) == ADDRESSES[CloudRegion.EUROPE]


@pytest.mark.parametrize(
    "server",
    [
        "https://evil.example",
        "https://hikcentralconnect.com.evil.example",
        "https://evilhikcentralconnect.com",
        "http://isgp-team.hikcentralconnect.com",
        "not an address",
        "https://[",
    ],
)
async def test_a_server_of_somebody_else_is_not(
    cloud: FakeCloud, make_account: MakeAccount, server: str
) -> None:
    """The token never goes there."""
    cloud.area_domain = server
    with pytest.raises(NotIsapi, match="not its own"):
        await make_account().devices()
    assert len(cloud.requests) == 1


# ------------------------------------------------------------------- devices


async def test_the_devices_of_the_account(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """Each is read as the cloud lists it; its serial number and name are not shown."""
    (device,) = await make_account().devices()
    assert device == CloudDevice(
        id=DEVICE_ID,
        serial=SERIAL,
        name="Entrance",
        category="videoIntercomDevice",
        model="DS-KD8003-IME1(B)",
        version="V3.7.3 build 260915",
        online=True,
    )
    assert SERIAL not in repr(device)
    assert "Entrance" not in repr(device)
    assert cloud.requests[-1][1] == {"pageIndex": 1, "pageSize": 500}


async def test_the_pages_of_the_list(
    cloud: FakeCloud, make_account: MakeAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every page is read; what is no device is left out."""
    monkeypatch.setattr(teams, "DEVICES_A_PAGE", 2)
    cloud.devices = [entry(str(number), f"K0000000{number}", online=0) for number in range(1, 5)]
    cloud.devices += [{"name": "no id"}]
    devices = await make_account().devices()
    assert [device.id for device in devices] == ["1", "2", "3", "4"]
    assert not any(device.online for device in devices)


@pytest.mark.parametrize(
    "data", ["null", "[]", '{"device": null}', '{"device": ["x", {}], "totalCount": 9}', '{"totalCount": 5}']
)
async def test_a_list_of_another_shape(cloud: FakeCloud, make_account: MakeAccount, data: str) -> None:
    """It has no devices, and the reading ends."""
    cloud.raw[DEVICES_PATH] = (200, f'{{"errorCode": "0", "data": {data}}}')
    assert await make_account().devices() == ()


async def test_a_device_by_its_serial_number_or_id(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """The short serial number, the one ISAPI gives and the id name the same device."""
    cloud.devices.insert(0, entry("other", "K00000002"))
    account = make_account()
    for wanted in (SERIAL, SERIAL.lower(), f"DS-KD8003-IME1(B)0120260101WR{SERIAL}", DEVICE_ID):
        assert (await account.find(wanted)).id == DEVICE_ID
    with pytest.raises(DeviceRejected, match="none of the 2 devices"):
        await account.find("K00000003")
    assert not CloudDevice("1").is_called("2")


# ------------------------------------------------------------------ refusals


@pytest.mark.parametrize(
    ("code", "fault"),
    [
        ("OPEN000022", Forbidden),
        ("OPEN000554", Unreachable),
        ("LAP000004", Unreachable),
        ("OPEN000501", RelayRefused),
        ("SOMETHING_NEW", RelayRefused),
    ],
)
async def test_what_a_refusal_means(
    cloud: FakeCloud, make_account: MakeAccount, code: str, fault: type[Exception]
) -> None:
    """Each kind of refusal is a fault of its own; one nobody knows names its code."""
    cloud.refusals[DEVICES_PATH] = code
    with pytest.raises(fault, match=code):
        await make_account().devices()


@pytest.mark.parametrize(
    ("status", "body", "fault"),
    [
        (502, "<html>Bad gateway</html>", Unreachable),
        (429, "", Unreachable),
        (404, "nothing here", NotIsapi),
        (302, "", NotIsapi),
        (200, "[]", NotIsapi),
        (200, "{}", NotIsapi),
        (200, '{"errorCode": "0", "data": {}}', NotIsapi),
    ],
)
async def test_something_else_answers(
    cloud: FakeCloud, make_account: MakeAccount, status: int, body: str, fault: type[Exception]
) -> None:
    """A failure of the server may pass; an answer that is not the cloud's will not."""
    cloud.raw[TOKEN_PATH] = (status, body)
    with pytest.raises(fault):
        await make_account().log_in()


async def test_a_refusal_without_a_message(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """The code alone is said."""
    cloud.raw[TOKEN_PATH] = (200, '{"errorCode": "OPEN000029"}')
    with pytest.raises(RelayRefused) as caught:
        await make_account().log_in()
    assert str(caught.value) == "the cloud answered OPEN000029"


async def test_the_cloud_cannot_be_reached(monkeypatch: pytest.MonkeyPatch) -> None:
    """No answer, no name and an untrusted certificate are told apart."""
    key = aiohttp.client_reqrep.ConnectionKey("cloud.example", 443, True, True, None, None, None)  # noqa: FBT003
    failures: list[tuple[Exception, type[Exception]]] = [
        (aiohttp.ClientConnectorDNSError(key, OSError("no such name")), NameNotResolved),
        (aiohttp.ClientConnectorCertificateError(key, ValueError("self-signed")), TlsUntrusted),
        (TimeoutError(), Unreachable),
    ]
    route = HikConnectTeams("https://cloud.example")
    async with CloudAccount("test-app-key", "test-secret-key", route) as account:
        for failure, fault in failures:

            def fail(*_args: object, _failure: Exception = failure, **_options: object) -> None:
                raise _failure

            monkeypatch.setattr(account.session, "request", fail)
            with pytest.raises(fault):
                await account.log_in()


# ---------------------------------------------------------------------- pace


async def test_the_requests_of_an_account_are_paced(cloud: FakeCloud, make_account: MakeAccount) -> None:
    """Never more than the cloud allows in a time, whoever asks, the token included."""
    account = make_account()
    account.route.pace = Pace(3, 0.3)
    await asyncio.gather(*(account.devices() for _ in range(6)))
    assert len(cloud.times) == 7
    assert all(later - sooner > 0.25 for sooner, later in zip(cloud.times, cloud.times[3:], strict=False))


# ------------------------------------------------------------------- session


async def test_the_session_it_opens_is_its_own(cloud: FakeCloud) -> None:
    """One it opened is closed with it, and one it was given is not."""
    async with CloudAccount(cloud.app_key, cloud.secret_key, HikConnectTeams(cloud.address)) as account:
        await account.log_in()
        session = account.session
    assert session.closed
    async with CloudAccount(cloud.app_key, cloud.secret_key, HikConnectTeams(cloud.address)):
        pass  # nothing asked: none was opened
    async with aiohttp.ClientSession() as given:
        async with CloudAccount(
            cloud.app_key, cloud.secret_key, HikConnectTeams(cloud.address), session=given
        ) as account:
            await account.log_in()
        assert not given.closed
