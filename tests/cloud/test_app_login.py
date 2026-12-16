"""The login of the Hik-Connect app, its session and its requests, on a double of its cloud."""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING

import pytest
from yarl import URL

from aiohikvision import (
    BadCredentials,
    CaptchaNeeded,
    CloudAccount,
    CloudDevice,
    CloudRegion,
    CloudRoute,
    HikConnectApp,
    HikConnectTeams,
    NotIsapi,
    Unreachable,
    Unsupported,
)
from aiohikvision.cloud.app import login
from aiohikvision.cloud.app import route as route_module
from aiohikvision.cloud.app.login import lifetime_of, seal_password
from aiohikvision.cloud.statuses import RelayRefused
from aiohikvision.isapi.wire.faults import AuthHiccup
from tests.fakes.app_cloud import CAPTCHA, SERIAL, device_entry, md5, token

if TYPE_CHECKING:
    import aiohttp

    from tests.fakes import FakeAppCloud

LOGIN = "/v3/users/login/v6"
OLDER_LOGIN = "/v3/users/login/v2"
RENEWAL = "/v3/apigateway/login"
LIST = "/v3/userdevices/v1/devices/pagelist"


# ------------------------------------------------------------------ strategy


def test_the_app_is_the_way_by_default() -> None:
    """A user and a password are enough; another way is given."""
    account = CloudAccount("person@example.com", "password-of-the-tests")
    assert isinstance(account.route, HikConnectApp)
    assert account.address == URL("https://api.hik-connect.com")
    assert "person@example.com" not in repr(account)
    assert "Hik-Connect for Teams" in repr(
        CloudAccount("key-of-the-tests", "secret-of-the-tests", HikConnectTeams(CloudRegion.EUROPE))
    )


def test_a_route_serves_one_account() -> None:
    """It holds what it learnt of its account."""
    route = HikConnectApp()
    with pytest.raises(RuntimeError, match="no account yet"):
        _ = route.account
    CloudAccount("first-person", "first-password", route)
    with pytest.raises(ValueError, match="another account"):
        CloudAccount("second-person", "second-password", route)


@pytest.mark.parametrize("address", ["http://cloud.example", "cloud.example", ""])
def test_an_address_the_password_would_be_readable_on_is_refused(address: str) -> None:
    """Plain HTTP is for this machine only."""
    with pytest.raises(ValueError, match="https://"):
        HikConnectApp(address=address)


class OwnRoute(CloudRoute):
    """Another way to a device, with the five methods it has to have."""

    title = "Own"
    address = URL("https://own.example")

    def forget(self) -> None:
        """Forget nothing."""

    async def log_in(self) -> None:
        """Be in already."""

    async def devices(self) -> tuple[CloudDevice, ...]:
        """Return one device."""
        return (CloudDevice("1", SERIAL),)

    async def relay(
        self,
        device: CloudDevice,
        method: str,
        path: str,
        *,
        content_type: str,
        body: str = "",
        limits: aiohttp.ClientTimeout | None = None,
        channel: int = 1,
    ) -> str:
        """Answer with what was asked."""
        assert (content_type, body, limits, channel) == ("application/xml", "", None, 1)
        return f"<X>{device.id} {method} {path}</X>"


async def test_a_route_of_ones_own() -> None:
    """It does what it has, and says what it does not."""
    account = CloudAccount("own-person", "own-password", OwnRoute())
    await account.log_in()
    device = await account.find(SERIAL)
    answer = await account.route.relay(device, "GET", "/x", content_type="application/xml")
    assert answer == "<X>1 GET /x</X>"
    account.replace_credentials("own-person", "another-password")
    with pytest.raises(Unsupported, match="Own has no functions of its own"):
        account.at(device)
    with pytest.raises(Unsupported, match="Own has no messages"):
        account.messages()
    for asked in (account.captcha(), account.answer_captcha("x"), account.route.picture(device, 1)):
        with pytest.raises(Unsupported, match="Own has no"):
            await asked


# --------------------------------------------------------------------- login


async def test_the_login_of_the_app(
    app_cloud: FakeAppCloud, account: CloudAccount, caplog: pytest.LogCaptureFixture
) -> None:
    """The password goes encrypted, one session does for requests at once, and nothing of it is logged."""
    caplog.set_level(logging.DEBUG)
    await asyncio.gather(account.log_in(), account.devices())
    (asked,) = app_cloud.asked(LOGIN)
    assert asked["account"] == app_cloud.username
    assert asked["pushRegisterJson"] == '[{"channel":99}]'
    assert asked["featureCode"] == md5(f"aiohikvision {app_cloud.username}")
    assert app_cloud.password not in str(app_cloud.requests)
    assert md5(app_cloud.password) not in str(app_cloud.requests)
    headers = app_cloud.headers[-1]
    assert (headers["sessionId"], headers["userId"]) == (token(1), "user-1")
    assert headers["clientType"] == "55"
    logging.getLogger("aiohikvision.cloud.account").warning("%s renewal-1 %s", token(1), app_cloud.username)
    for secret in (app_cloud.username, app_cloud.password, token(1), "renewal-1"):
        assert secret not in caplog.text


async def test_the_name_of_the_terminal(app_cloud: FakeAppCloud) -> None:
    """An application names itself, and may be told apart by a code of its own."""
    route = HikConnectApp(address=app_cloud.address, terminal_name="Home", terminal="f" * 32)
    async with CloudAccount(app_cloud.username, app_cloud.password, route) as account:
        await account.log_in()
    (asked,) = app_cloud.asked(LOGIN)
    assert (asked["cuName"], asked["featureCode"]) == ("SG9tZQ==", "f" * 32)


async def test_the_older_login(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """A server without the new login is asked as before."""
    app_cloud.has_new_login = False
    await account.log_in()
    assert app_cloud.asked(OLDER_LOGIN) == [
        {"account": app_cloud.username, "password": md5(app_cloud.password)}
    ]


async def test_a_new_login_refused_for_no_known_reason(
    app_cloud: FakeAppCloud, account: CloudAccount
) -> None:
    """The older one is tried then; what it says is raised."""
    app_cloud.login_codes = [500]
    await account.log_in()
    account.replace_credentials(*account.secrets)
    app_cloud.login_codes = [500, 501]
    with pytest.raises(RelayRefused, match="501 refused 501"):
        await account.log_in()


async def test_wrong_credentials_stop_the_account(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """They are tried once, and never on the older login; right ones start it again."""
    account.replace_credentials(app_cloud.username, "not-the-right-password")
    for _ in range(3):
        with pytest.raises(BadCredentials, match="1014"):
            await account.devices()
    assert len(app_cloud.asked(LOGIN)) == 1
    assert not app_cloud.asked(OLDER_LOGIN)
    account.replace_credentials(app_cloud.username, app_cloud.password)
    assert len(await account.devices()) == 1


async def test_terminal_binding(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The person is told what to turn off."""
    app_cloud.login_codes = [6002]
    with pytest.raises(BadCredentials, match="terminal binding"):
        await account.log_in()


async def test_a_captcha(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The login waits for a person, who reads the code of a picture."""
    app_cloud.wants_captcha = True
    with pytest.raises(CaptchaNeeded):
        await account.log_in()
    assert isinstance(account.refused, CaptchaNeeded)
    assert (await account.captcha()).startswith(b"GIF")
    assert app_cloud.asked("/v3/captcha")[0]["account"] == app_cloud.username
    with pytest.raises(CaptchaNeeded, match="not the code"):
        await account.answer_captcha("abcd")
    with pytest.raises(CaptchaNeeded):
        await account.devices()
    await account.answer_captcha(CAPTCHA)
    assert account.refused is None
    assert len(await account.devices()) == 1
    app_cloud.login_codes = [1015]
    with pytest.raises(BadCredentials) as caught:
        await account.answer_captcha(CAPTCHA)
    assert not isinstance(caught.value, CaptchaNeeded)  # with a code given, the password is wrong


@pytest.mark.parametrize("answer", [(500, ""), (200, '{"meta": {"code": 500}}'), (200, "")])
async def test_no_captcha(app_cloud: FakeAppCloud, account: CloudAccount, answer: tuple[int, str]) -> None:
    """What is no picture is not handed to a person."""
    app_cloud.raw["/v3/captcha"] = answer
    with pytest.raises(NotIsapi):
        await account.captcha()


async def test_too_many_logins(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The cloud is left alone for a while."""
    app_cloud.raw[LOGIN] = (429, "")
    with pytest.raises(Unreachable, match="429"):
        await account.log_in()
    asked = len(app_cloud.requests)
    with pytest.raises(Unreachable, match="too many logins"):
        await account.log_in()
    assert len(app_cloud.requests) == asked
    assert account.refused is None


async def test_a_key_that_is_none(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The older login does without it."""
    app_cloud.raw["/v3/users/publickey"] = (200, {"publicKey": "bm90aGluZw=="})
    await account.log_in()
    assert app_cloud.asked(OLDER_LOGIN)
    with pytest.raises(NotIsapi):
        seal_password(None, "password-of-the-tests")


# -------------------------------------------------------------------- region


async def test_the_region_of_the_account(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The cloud names the server of the account, asked from then on."""
    there = app_cloud.address.replace("127.0.0.1", "localhost")
    app_cloud.region = there.removeprefix("http://")
    app_cloud.login_codes = [1100]
    await account.log_in()
    assert [asked["redirect"] for asked in app_cloud.asked(LOGIN)] == ["", "1"]
    assert str(account.address) == there
    account.replace_credentials(*account.secrets)
    assert str(account.address) == app_cloud.address


async def test_a_region_that_sends_on_for_ever(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """It is followed once."""
    app_cloud.login_codes = [1100, 1100]
    with pytest.raises(RelayRefused, match="1100"):
        await account.log_in()


@pytest.mark.parametrize("region", ["evil.example/path", "user@evil.example", "a b"])
async def test_a_region_that_is_no_host(app_cloud: FakeAppCloud, account: CloudAccount, region: str) -> None:
    """Nothing is sent there."""
    app_cloud.region = region
    with pytest.raises(NotIsapi, match="no host"):
        await account.log_in()


# ------------------------------------------------------------------- session


async def test_a_session_is_renewed_before_it_ends(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """Without another login."""
    app_cloud.lasts = 10
    await account.log_in()
    app_cloud.lasts = 86400
    await account.devices()
    await account.devices()
    assert len(app_cloud.asked(LOGIN)) == 1
    (renewed,) = app_cloud.asked(RENEWAL)
    assert renewed["refreshSessionId"] == "renewal-1"


async def test_an_expired_session_is_renewed_at_once(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """The request the cloud did nothing with is sent again; two at once renew it once."""
    await account.log_in()
    app_cloud.expire()
    await asyncio.gather(account.devices(), account.devices())
    assert len(app_cloud.asked(RENEWAL)) == 1


@pytest.mark.parametrize("raw", [None, (200, "no document"), (404, "")])
async def test_a_session_that_is_not_renewed(
    app_cloud: FakeAppCloud, account: CloudAccount, raw: tuple[int, str] | None
) -> None:
    """The account logs in again."""
    await account.log_in()
    app_cloud.expire()
    app_cloud.renews = False
    if raw is not None:
        app_cloud.raw[RENEWAL] = raw
    assert len(await account.devices()) == 1
    assert len(app_cloud.asked(LOGIN)) == 2


async def test_a_cloud_that_refuses_its_own_sessions(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """It is tried twice, never for ever."""
    app_cloud.raw[LIST] = (401, "")
    with pytest.raises(AuthHiccup):
        await account.devices()
    assert len(app_cloud.asked(LIST)) == 2


async def test_the_session_is_registered_for_messages(app_cloud: FakeAppCloud, account: CloudAccount) -> None:
    """A renewal does it, and so does the first login."""
    assert isinstance(account.route, HikConnectApp)
    assert (await account.route.renew_session()).gets_messages
    assert len(app_cloud.asked(LOGIN)) == 1
    assert (await account.route.renew_session()).gets_messages
    assert len(app_cloud.asked(RENEWAL)) == 1


def test_how_long_a_session_lasts() -> None:
    """By the difference of the times in it; one without them is kept for a while."""
    assert lifetime_of(token(1, lasts=86400)) == 86400 - login.RENEW_BEFORE
    assert lifetime_of(token(1, lasts=10)) == 0
    for other in ("", "a.b", "a.e30.c", "no token"):
        assert lifetime_of(other) == login.UNKNOWN_LASTS


# ------------------------------------------------------------------ requests


async def test_the_pages_of_the_list(
    app_cloud: FakeAppCloud, account: CloudAccount, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Every page is read; what is no device is left out."""
    monkeypatch.setattr(route_module, "DEVICES_A_PAGE", 2)
    app_cloud.devices = [*(device_entry(f"K0000000{number}") for number in range(1, 4)), {"name": "none"}]
    assert [device.serial for device in await account.devices()] == ["K00000001", "K00000002", "K00000003"]
    assert [asked["offset"] for asked in app_cloud.asked(LIST)] == ["0", "2"]


@pytest.mark.parametrize(
    ("answer", "fault"),
    [
        ((503, ""), Unreachable),
        ((404, "nothing here"), NotIsapi),
        ((200, "[]"), NotIsapi),
        ((200, {"meta": {"code": 2003}}), Unreachable),
        ((200, {"meta": {"code": 500, "message": "broken"}}), RelayRefused),
        ((200, {"meta": {"code": 501}}), RelayRefused),
    ],
)
async def test_what_a_refusal_means(
    app_cloud: FakeAppCloud, account: CloudAccount, answer: tuple[int, object], fault: type[Exception]
) -> None:
    """A device out of reach, a server that fails and one that is another thing are told apart."""
    app_cloud.raw[LIST] = answer
    with pytest.raises(fault):
        await account.devices()
