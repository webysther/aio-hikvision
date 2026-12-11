"""What the home page of a door station's web page shows: its capacity, network and linked devices.

A DS-KD8003 (V3.7.3) shows, on the home page of its web page:

- **Device Capacity**: how many persons, cards, fingerprints and access log entries it holds,
  and how many it can hold. Persons from ``/ISAPI/AccessControl/UserInfo/Count`` (``userNumber``)
  out of ``maxRecordNum`` of its capabilities; cards likewise from ``CardInfo``; fingerprints
  from the card reader (``CardReaderCfg/1``: ``fingerPrintNum`` out of ``fingerPrintCapacity``);
  the access log's entries from a search, ``POST /ISAPI/AccessControl/AcsEventTotalNum`` with
  every major and minor type (``totalNum``), out of the ``@max`` of ``totalNum`` in its
  capabilities (1000: the log then overwrites its oldest).
- **Network Status**: the wired network and Hik-Connect, from the access control's working
  status (``/ISAPI/AccessControl/AcsWorkStatus``: ``netStatus``, ``ezvizStatus``).
- **Link Device**: the door stations (``outdoor``) and indoor stations (``indoor``) linked to it,
  online and offline, each count a search, ``POST /ISAPI/System/IOT/channels/status/searchTask``
  (``totalMatches``).

None of these reads is written into its access log. What it does not answer is None.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, NotIsapi, Unsupported

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

PERSONS_PATH = "/ISAPI/AccessControl/UserInfo/Count?format=json"
PERSONS_CAPABILITIES_PATH = "/ISAPI/AccessControl/UserInfo/capabilities?format=json"
CARDS_PATH = "/ISAPI/AccessControl/CardInfo/Count?format=json"
CARDS_CAPABILITIES_PATH = "/ISAPI/AccessControl/CardInfo/capabilities?format=json"
# The card reader holds the fingerprints, and how many it can hold
CARD_READER_PATH = "/ISAPI/AccessControl/CardReaderCfg/1?format=json"
EVENTS_PATH = "/ISAPI/AccessControl/AcsEventTotalNum?format=json"
EVENTS_CAPABILITIES_PATH = "/ISAPI/AccessControl/AcsEventTotalNum/capabilities?format=json"
WORK_STATUS_PATH = "/ISAPI/AccessControl/AcsWorkStatus?format=json"
LINKED_PATH = "/ISAPI/System/IOT/channels/status/searchTask?format=json"

# Every entry of the access log: major and minor type 0, as its web page asks.
_EVENTS_QUERY: Final = {"AcsEventTotalNumCond": {"major": 0, "minor": 0}}
# How its web page says the wired network is up (an address conflict still connects).
_CONNECTED: Final = frozenset({"connect", "ipConflict"})
# How its web page says Hik-Connect is not online: off, or not registered.
_HIK_CONNECT_OFF: Final = frozenset({"notEnabled", "unregistered"})
# The unit types of its linked devices, as its web page searches them.
DOOR_STATIONS: Final = "outdoor"
INDOOR_STATIONS: Final = "indoor"
# A search returns its total whatever the page; the web page asks for 20.
_SEARCH_PAGE: Final = 20


@dataclass(frozen=True, slots=True)
class Capacity:
    """How many of something a door station holds, and how many it can hold (None: unsaid)."""

    used: int
    """How many it holds now."""
    total: int | None = None
    """How many it can hold; None when it does not say."""


@dataclass(frozen=True, slots=True)
class Limits:
    """How many persons, cards and access log entries a door station can hold.

    Fixed by its model and firmware: read once.
    """

    persons: int | None = None
    """How many persons (users) it can hold; None when its capabilities do not say."""
    cards: int | None = None
    """How many cards it can hold; None when its capabilities do not say."""
    events: int | None = None
    """How many entries its access log holds before it overwrites the oldest; None when its
    capabilities do not say."""


@dataclass(frozen=True, slots=True)
class LinkedDevices:
    """The devices of a kind linked to a door station, online and offline."""

    online: int
    """How many of them the door station reaches now."""
    offline: int
    """How many of them it does not reach."""


@dataclass(frozen=True, slots=True)
class Overview:
    """What the home page of a door station's web page shows; None where it does not say."""

    persons: Capacity | None = None
    """The persons (users) it holds, out of how many it can hold."""
    cards: Capacity | None = None
    """The cards it holds, out of how many it can hold."""
    fingerprints: Capacity | None = None
    """The fingerprints its card reader holds, out of how many it can hold."""
    events: Capacity | None = None
    """The entries of its access log, out of how many it holds before overwriting the oldest."""
    wired_network: bool | None = None
    """Whether its wired network is connected (an address conflict still counts as connected)."""
    hik_connect: bool | None = None
    """Whether it is online on Hik-Connect; False when Hik-Connect is not enabled or not registered."""
    door_stations: LinkedDevices | None = None
    """The door stations linked to it (``outdoor`` units)."""
    indoor_stations: LinkedDevices | None = None
    """The indoor stations linked to it (``indoor`` units)."""


def _int(value: object) -> int | None:
    """Return a count the device wrote as a number or digits; None otherwise."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value)
    return None


def _block(document: object, name: str) -> dict[str, Any]:
    """Return the object a JSON document holds under ``name``; empty when it holds none."""
    block = document.get(name) if isinstance(document, dict) else None
    return block if isinstance(block, dict) else {}


def parse_persons(document: object) -> int | None:
    """Return how many persons (users) a door station holds."""
    return _int(_block(document, "UserInfoCount").get("userNumber"))


def parse_cards(document: object) -> int | None:
    """Return how many cards a door station holds."""
    return _int(_block(document, "CardInfoCount").get("cardNumber"))


def parse_max_records(document: object, name: str) -> int | None:
    """Return the ``maxRecordNum`` of a capabilities document (``UserInfo``, ``CardInfo``)."""
    return _int(_block(document, name).get("maxRecordNum"))


def parse_fingerprints(document: object) -> Capacity | None:
    """Return the fingerprints the card reader holds, out of how many it can hold."""
    reader = _block(document, "CardReaderCfg")
    used = _int(reader.get("fingerPrintNum"))
    if used is None:
        return None
    return Capacity(used, _int(reader.get("fingerPrintCapacity")))


def parse_events(document: object) -> int | None:
    """Return how many entries the access log holds, from its total search."""
    return _int(_block(document, "AcsEventTotalNum").get("totalNum"))


def parse_max_events(document: object) -> int | None:
    """Return how many entries the access log can hold (the ``@max`` of ``totalNum``)."""
    total = _block(document, "AcsEvent").get("totalNum")
    return _int(total.get("@max")) if isinstance(total, dict) else None


def parse_wired_network(document: object) -> bool | None:
    """Return whether the wired network is connected, as the web page reads the working status."""
    status = _block(document, "AcsWorkStatus")
    interfaces = status.get("InterfaceStatusList")
    if isinstance(interfaces, list) and interfaces:
        # netType 1 is the wired interface
        return any(
            isinstance(item, dict) and item.get("netType") == 1 and item.get("netStatus") in _CONNECTED
            for item in interfaces
        )
    net = status.get("netStatus")
    return net in _CONNECTED if isinstance(net, str) else None


def parse_hik_connect(document: object) -> bool | None:
    """Return whether the door station is online on Hik-Connect (EZVIZ), from the working status."""
    status = _block(document, "AcsWorkStatus").get("ezvizStatus")
    return status not in _HIK_CONNECT_OFF if isinstance(status, str) else None


def parse_matches(document: object) -> int | None:
    """Return the total a search found (``totalMatches``)."""
    return _int(_block(document, "SearchTaskResponse").get("totalMatches"))


def _capacity(used: int | None, total: int | None) -> Capacity | None:
    return None if used is None else Capacity(used, total)


async def _search(link: IsapiLink, path: str, query: dict[str, Any]) -> object:
    """POST a search and return its JSON answer; None when the device does not take it."""
    try:
        reply = await link.call("POST", path, body=json.dumps(query), content_type="application/json")
    except (Unsupported, Forbidden):
        return None
    except DeviceRejected as err:
        # A search it does not know is refused; one it fails on is its own trouble
        if err.status in (400, 404, 501):
            return None
        raise
    try:
        return json.JSONDecoder().raw_decode(reply.text.lstrip())[0]
    except ValueError as err:
        message = f"{path}: invalid JSON"
        raise NotIsapi(message) from err


async def read_limits(link: IsapiLink) -> Limits:
    """Read how many persons, cards and access log entries the door station can hold."""
    return Limits(
        persons=parse_max_records(await link.read_json(PERSONS_CAPABILITIES_PATH, optional=True), "UserInfo"),
        cards=parse_max_records(await link.read_json(CARDS_CAPABILITIES_PATH, optional=True), "CardInfo"),
        events=parse_max_events(await link.read_json(EVENTS_CAPABILITIES_PATH, optional=True)),
    )


async def _linked(link: IsapiLink, unit: str) -> LinkedDevices | None:
    """Count the linked devices of a unit type, online and offline; None when the search is not taken."""
    counts = []
    for state in ("online", "offline"):
        query = {
            "SearchTaskCond": {
                "searchID": str(uuid.uuid4()),
                "maxResults": _SEARCH_PAGE,
                "searchResultPosition": 0,
                "unitType": unit,
                "filterType": state,
            }
        }
        count = parse_matches(await _search(link, LINKED_PATH, query))
        if count is None:
            return None
        counts.append(count)
    return LinkedDevices(*counts)


async def read_overview(link: IsapiLink, limits: Limits) -> Overview:
    """Read what the home page of the door station's web page shows, its limits given."""
    work_status = await link.read_json(WORK_STATUS_PATH, optional=True)
    return Overview(
        persons=_capacity(parse_persons(await link.read_json(PERSONS_PATH, optional=True)), limits.persons),
        cards=_capacity(parse_cards(await link.read_json(CARDS_PATH, optional=True)), limits.cards),
        fingerprints=parse_fingerprints(await link.read_json(CARD_READER_PATH, optional=True)),
        events=_capacity(parse_events(await _search(link, EVENTS_PATH, _EVENTS_QUERY)), limits.events),
        wired_network=parse_wired_network(work_status),
        hik_connect=parse_hik_connect(work_status),
        door_stations=await _linked(link, DOOR_STATIONS),
        indoor_stations=await _linked(link, INDOOR_STATIONS),
    )


__all__ = [
    "Capacity",
    "Limits",
    "LinkedDevices",
    "Overview",
    "parse_cards",
    "parse_events",
    "parse_fingerprints",
    "parse_hik_connect",
    "parse_matches",
    "parse_max_events",
    "parse_max_records",
    "parse_persons",
    "parse_wired_network",
    "read_limits",
    "read_overview",
]
