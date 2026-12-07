"""What the home page of a door station's web page shows: capacity, network, linked devices."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.services.intercom import DoorStationInfo, Intercom
from aiohikvision.services.intercom.overview import (
    Capacity,
    LinkedDevices,
    Overview,
    parse_fingerprints,
    parse_hik_connect,
    parse_max_events,
    parse_persons,
    parse_wired_network,
)
from aiohikvision.services.system import System
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

EVENTS = "/ISAPI/AccessControl/AcsEventTotalNum"
LINKED = "/ISAPI/System/IOT/channels/status/searchTask"
WORK_STATUS = "/ISAPI/AccessControl/AcsWorkStatus?format=json"
NOT_SUPPORTED = (
    404,
    '{"statusCode": 4, "statusString": "Invalid Operation", "subStatusCode": "notSupport"}',
)


class Station(Intercom):
    """The intercom of a door station on its own link, who it is read here."""

    async def read_info(self) -> DoorStationInfo:
        return await self.read(await System(self.link).identity())


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


def events_total(total: int) -> Callable[[str, str], web.Response]:
    """Answer the access log's total search, as a DS-KD8003 (V3.7.3) does."""

    def answer(method: str, body: str) -> web.Response:
        assert method == "POST"
        assert json.loads(body) == {"AcsEventTotalNumCond": {"major": 0, "minor": 0}}
        return web.json_response({"AcsEventTotalNum": {"totalNum": total}})

    return answer


def linked(counts: dict[tuple[str, str], int]) -> Callable[[str, str], web.Response]:
    """Answer the linked devices' search with a count per unit type and state."""

    def answer(method: str, body: str) -> web.Response:
        assert method == "POST"
        cond = json.loads(body)["SearchTaskCond"]
        total = counts[cond["unitType"], cond["filterType"]]
        return web.json_response(
            {
                "SearchTaskResponse": {
                    "searchID": cond["searchID"],
                    "responseStatusStrg": "OK" if total else "NO MATCH",
                    "numOfMatches": total,
                    "totalMatches": total,
                }
            }
        )

    return answer


async def opened(
    serve: Callable[[FakeIsapiDevice], Awaitable[TestServer]],
    session: aiohttp.ClientSession,
    device: FakeIsapiDevice,
) -> Station:
    server = await serve(device)
    door = Station(IsapiLink(session, Endpoint("127.0.0.1", server.port), device.username, device.password))
    await door.read_info()
    return door


async def test_the_home_page_of_a_door_station(serve, session) -> None:
    # A DS-KD8003 (V3.7.3): 2 of 2000 persons, 2 of 6000 cards, 0 of 1000 fingerprints, 908
    # of 1000 log entries; its wired network up, Hik-Connect off, nothing linked but an
    # indoor station offline
    device = FakeIsapiDevice("door_station")
    device.responders[EVENTS] = events_total(908)
    device.responders[LINKED] = linked(
        {
            ("outdoor", "online"): 0,
            ("outdoor", "offline"): 0,
            ("indoor", "online"): 0,
            ("indoor", "offline"): 1,
        }
    )
    door = await opened(serve, session, device)
    overview = await door.read_overview()
    assert overview == Overview(
        persons=Capacity(2, 2000),
        cards=Capacity(2, 6000),
        fingerprints=Capacity(0, 1000),
        events=Capacity(908, 1000),
        wired_network=True,
        hik_connect=False,
        door_stations=LinkedDevices(0, 0),
        indoor_stations=LinkedDevices(0, 1),
    )
    # What it can hold is read once
    await door.read_overview()
    capabilities = [path for method, path in device.requests if path.endswith("capabilities?format=json")]
    assert capabilities.count("/ISAPI/AccessControl/UserInfo/capabilities?format=json") == 1


async def test_a_door_station_without_a_home_page(serve, session) -> None:
    # A door station that answers none of it: all unsaid
    paths = (
        "/ISAPI/AccessControl/UserInfo/Count?format=json",
        "/ISAPI/AccessControl/UserInfo/capabilities?format=json",
        "/ISAPI/AccessControl/CardInfo/Count?format=json",
        "/ISAPI/AccessControl/CardInfo/capabilities?format=json",
        "/ISAPI/AccessControl/CardReaderCfg/1?format=json",
        "/ISAPI/AccessControl/AcsEventTotalNum/capabilities?format=json",
        WORK_STATUS,
    )
    device = FakeIsapiDevice("door_station", overrides=dict.fromkeys(paths, NOT_SUPPORTED))
    # Its searches, which are posted
    for search in (EVENTS, LINKED):
        device.responders[search] = lambda method, body: web.Response(
            status=NOT_SUPPORTED[0], text=NOT_SUPPORTED[1]
        )
    door = await opened(serve, session, device)
    assert await door.read_overview() == Overview()


async def test_counts_without_their_limits(serve, session) -> None:
    # It counts, but does not say how many it can hold; the search for indoor stations it
    # refuses (400) leaves them unsaid
    limits = (
        "/ISAPI/AccessControl/UserInfo/capabilities?format=json",
        "/ISAPI/AccessControl/CardInfo/capabilities?format=json",
        "/ISAPI/AccessControl/AcsEventTotalNum/capabilities?format=json",
    )
    device = FakeIsapiDevice("door_station", overrides=dict.fromkeys(limits, NOT_SUPPORTED))
    device.responders[EVENTS] = events_total(3)

    def door_stations_only(method: str, body: str) -> web.Response:
        if json.loads(body)["SearchTaskCond"]["unitType"] == "indoor":
            return web.json_response({"statusCode": 6, "subStatusCode": "badParameters"}, status=400)
        return linked({("outdoor", "online"): 1, ("outdoor", "offline"): 0})(method, body)

    device.responders[LINKED] = door_stations_only
    door = await opened(serve, session, device)
    overview = await door.read_overview()
    assert overview.persons == Capacity(2)
    assert overview.events == Capacity(3)
    assert overview.door_stations == LinkedDevices(1, 0)
    assert overview.indoor_stations is None


async def test_a_search_the_door_station_fails(serve, session) -> None:
    # A device error on a search is its own trouble, not a search it lacks
    device = FakeIsapiDevice("door_station")
    device.responders[EVENTS] = lambda method, body: web.Response(status=500, text="busy")
    door = await opened(serve, session, device)
    with pytest.raises(DeviceRejected):
        await door.read_overview()


async def test_a_search_answered_with_no_json(serve, session) -> None:
    device = FakeIsapiDevice("door_station")
    device.responders[EVENTS] = lambda method, body: web.Response(text="<xml/>")
    door = await opened(serve, session, device)
    with pytest.raises(NotIsapi):
        await door.read_overview()


def test_what_the_documents_say() -> None:
    assert parse_persons({"UserInfoCount": {"userNumber": "7"}}) == 7
    assert parse_persons({"UserInfoCount": {"userNumber": True}}) is None
    assert parse_persons({"UserInfoCount": {"userNumber": "many"}}) is None
    assert parse_persons([]) is None
    assert parse_fingerprints({"CardReaderCfg": {"fingerPrintNum": 3}}) == Capacity(3)
    assert parse_fingerprints({"CardReaderCfg": {}}) is None
    assert parse_max_events({"AcsEvent": {"totalNum": 1000}}) is None
    assert parse_max_events({"AcsEvent": {"totalNum": {"@min": 0, "@max": 1000}}}) == 1000
    # The wired network: its interface list when it has one, else its status
    wired = {"netType": 1, "netStatus": "ipConflict"}
    wifi = {"netType": 2, "netStatus": "connect"}
    assert parse_wired_network({"AcsWorkStatus": {"InterfaceStatusList": [wired]}}) is True
    assert (
        parse_wired_network({"AcsWorkStatus": {"InterfaceStatusList": [wifi, "?"], "netStatus": "connect"}})
        is False
    )
    assert parse_wired_network({"AcsWorkStatus": {"netStatus": "disconnect"}}) is False
    assert parse_wired_network({"AcsWorkStatus": {}}) is None
    assert parse_hik_connect({"AcsWorkStatus": {"ezvizStatus": "online"}}) is True
    assert parse_hik_connect({"AcsWorkStatus": {"ezvizStatus": "unregistered"}}) is False
    assert parse_hik_connect({"AcsWorkStatus": {}}) is None
