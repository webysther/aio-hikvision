"""The VoIP line of a door station (``/ISAPI/System/Network/SIP/<line>``) and its P2P mode.

A door station calls over standard SIP through a VoIP line (its web page's **Device Access →
VoIP**; a DS-KD8003, V3.7.3, has two, and the page shows the first): enabled, it registers
with a server (``proxy`` and ``proxyPort``) as a number (``authID``, the page's **Number**: the user
of its SIP address), logs in with a user name (``userName``, **Register User Name**), is shown by a
name (``displayName``), and registers for ``expires`` minutes (15 to 99). The line says whether it
is registered (``registerStatus``). Its password is never read (the device does not give it back),
and a line pointed here keeps it: :mod:`aiohikvision.services.intercom.voip_account` sets a whole
account, password included.

With P2P on (``SIPMgr/SIPP2PParams``, JSON), the door station calls the addresses of a list
instead of registering with a server.

Its button calls its targets by priority (``/ISAPI/VideoIntercom/callPriority``, JSON): those
of the lowest ``priority`` first and, when its ``timeout`` passes unanswered, those of the
next one. A VoIP line behind another target rings only after that one's timeout (60 s by
default), while the visitor waits.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.parsers.ids import seg
from aiohikvision.services.settings.priority import PRIORITY_PATH, ROOT, VOIP
from aiohikvision.services.write import VerifyMismatch, patch_and_verify

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

LINE_PATH = "/ISAPI/System/Network/SIP/{line}"
P2P_PATH = "/ISAPI/System/Network/SIP/SIPMgr/SIPP2PParams"
# The line its web page shows, which calls Home Assistant.
FIRST_LINE = 1
# The number a line without one registers as (the web page's example).
DEFAULT_NUMBER = "100"
P2P_FIELD = "enabled"


@dataclass(frozen=True, slots=True)
class VoipLine:
    """A VoIP line of a door station, as it reads (without its password)."""

    line: int
    """Its number on the door station, from 1 (the line its web page shows)."""
    enabled: bool
    """Whether the line is on."""
    registered: bool
    """Whether it is registered with its server now (``registerStatus``)."""
    server: str
    """The address of the SIP server it registers with (``proxy``); empty when none."""
    port: int | None
    """The port of that server (``proxyPort``); None when the door station does not say."""
    number: str
    """The number it registers as (``authID``, the web page's **Number**); empty when none."""
    user_name: str
    """The user name it logs in with (``userName``, **Register User Name**); empty when none."""
    display_name: str
    """The name it is shown by (``displayName``); empty when none."""
    expires: int | None
    """How long a registration lasts, in minutes (15 to 99); None when the door station does not say."""

    def points_at(self, server: str, port: int) -> bool:
        """Whether the line is on and registers with ``server`` at ``port``."""
        return self.enabled and self.server == server and self.port == port


def _flag(node: XmlNode, path: str) -> bool:
    return (node.text(path) or "").strip().lower() == "true"


def _number(node: XmlNode, path: str) -> int | None:
    text = (node.text(path) or "").strip()
    return int(text) if text.isdigit() else None


def parse_voip_line(document: XmlNode | None, line: int = FIRST_LINE) -> VoipLine | None:
    """Read a VoIP line from its ``SIPServer`` document; None without its ``Standard`` settings."""
    standard = document.first("Standard") if document is not None else None
    if standard is None:
        return None
    return VoipLine(
        line=line,
        enabled=_flag(standard, "enabled"),
        registered=_flag(standard, "registerStatus"),
        server=(standard.text("proxy") or "").strip(),
        port=_number(standard, "proxyPort"),
        number=(standard.text("authID") or "").strip(),
        user_name=(standard.text("userName") or "").strip(),
        display_name=(standard.text("displayName") or "").strip(),
        expires=_number(standard, "expires"),
    )


def line_path(line: int) -> str:
    """Return the path of a line, by its number."""
    return LINE_PATH.format(line=seg(str(line)))


async def read_voip_line(link: IsapiLink, line: int = FIRST_LINE) -> VoipLine | None:
    """Read a VoIP line; None when the door station has no such line (no standard SIP)."""
    return parse_voip_line(await link.read_xml(line_path(line), optional=True), line)


def parse_p2p(document: object) -> bool | None:
    """Whether P2P is on, from the answer of ``SIPP2PParams``; None when it does not say."""
    enabled = document.get(P2P_FIELD) if isinstance(document, dict) else None
    return enabled if isinstance(enabled, bool) else None


async def read_p2p(link: IsapiLink) -> bool | None:
    """Read whether the VoIP lines call by P2P; None when the door station does not say."""
    return parse_p2p(await link.read_json(P2P_PATH, optional=True))


async def set_p2p(link: IsapiLink, *, enabled: bool) -> None:
    """Turn P2P on or off (its lines then register with their server), and read it back."""
    document = await link.read_json(P2P_PATH)
    if not isinstance(document, dict) or P2P_FIELD not in document:
        msg = "the door station does not say whether P2P is on"
        raise Unsupported(msg)
    document[P2P_FIELD] = enabled
    await link.call("PUT", P2P_PATH, body=json.dumps(document), content_type="application/json")
    if await read_p2p(link) is not enabled:
        msg = f"P2P stays {'off' if enabled else 'on'}"
        raise VerifyMismatch(msg, 200, "verify", element=P2P_FIELD)


async def turn_off_p2p(link: IsapiLink) -> None:
    """Turn P2P off, so that the line registers with its server, and read it back."""
    await set_p2p(link, enabled=False)


def _priorities(document: object) -> list[dict[str, object]]:
    """Return the priorities of an answer of ``callPriority``, those that are objects."""
    body = document.get(ROOT) if isinstance(document, dict) else None
    priorities = body.get("Priorities") if isinstance(body, dict) else None
    return [item for item in priorities if isinstance(item, dict)] if isinstance(priorities, list) else []


def _units(priority: dict[str, object]) -> list[object]:
    """Return the unit types a priority calls (``targets.unitType``), maybe none."""
    targets = priority.get("targets")
    units = targets.get("unitType") if isinstance(targets, dict) else None
    return units if isinstance(units, list) else []


def _rank(priority: dict[str, object]) -> int | None:
    """Return the order of a priority (0 rings first); None when it does not say."""
    rank = priority.get("priority")
    return rank if isinstance(rank, int) and not isinstance(rank, bool) else None


def parse_voip_first(document: object) -> bool | None:
    """Whether the VoIP line rings first, with the first targets called.

    None when no priority calls it (or the answer does not say): then it never rings.
    """
    ranked = [(rank, item) for item in _priorities(document) if (rank := _rank(item)) is not None]
    voip = [rank for rank, item in ranked if VOIP in _units(item)]
    if not voip:
        return None
    called = [rank for rank, item in ranked if _units(item)]
    return min(voip) <= min(called)


async def read_voip_first(link: IsapiLink) -> bool | None:
    """Read whether the VoIP line rings first; None when no priority calls it."""
    return parse_voip_first(await link.read_json(PRIORITY_PATH, optional=True))


async def ring_voip_first(link: IsapiLink) -> None:
    """Have the VoIP line ring with the first targets, and read it back.

    It joins the first priority, which keeps its other targets (they ring together), and
    leaves the one it was in. The timeouts stay as they are.
    """
    document = await link.read_json(PRIORITY_PATH)
    ranked = [(rank, item) for item in _priorities(document) if (rank := _rank(item)) is not None]
    if not ranked:
        msg = f"{PRIORITY_PATH} lists no priority"
        raise Unsupported(msg)
    first = min(ranked, key=lambda pair: pair[0])[1]
    for _rank_of, item in ranked:
        units = [unit for unit in _units(item) if unit != VOIP]
        if item is first:
            units.append(VOIP)
        targets = item.get("targets")
        if isinstance(targets, dict):
            targets["unitType"] = units
        else:
            item["targets"] = {"unitType": units}
    await link.call("PUT", PRIORITY_PATH, body=json.dumps(document), content_type="application/json")
    if await read_voip_first(link) is not True:
        msg = "the VoIP line does not ring first"
        raise VerifyMismatch(msg, 200, "verify", element="unitType")


def server_edits(document: RawDocument, server: str, port: int) -> dict[str, str]:
    """Return what turns a line on and has it register with a server.

    A device may name the server twice, as the ``registrar`` it registers with too: both are set.
    """
    edits = {"Standard/enabled": "true", "Standard/proxy": server, "Standard/proxyPort": str(port)}
    registrar = {"Standard/registrar": server, "Standard/registrarPort": str(port)}
    return edits | {element: value for element, value in registrar.items() if document.has(element)}


async def point_voip_line(
    link: IsapiLink,
    server: str,
    port: int,
    *,
    line: int = FIRST_LINE,
    number: str = DEFAULT_NUMBER,
) -> None:
    """Have a VoIP line register with ``server`` at ``port``, and read it back.

    The line is turned on; a line without a number, or without a user name, takes ``number``
    for it. The rest (its name, password and expiry) stays as it is, and so does a number
    already set: the rooms of the door station may call it. P2P is turned off when it is on.
    """
    current = await read_voip_line(link, line)
    if current is None:
        msg = f"the door station has no standard SIP on VoIP line {line}"
        raise Unsupported(msg)
    document = RawDocument((await link.call("GET", line_path(line))).text)
    edits = server_edits(document, server, port)
    if not current.number:
        edits["Standard/authID"] = number
    if not current.user_name:
        edits["Standard/userName"] = number
    await patch_and_verify(link, line_path(line), edits)
    if await read_p2p(link):
        await turn_off_p2p(link)


__all__ = [
    "DEFAULT_NUMBER",
    "FIRST_LINE",
    "VoipLine",
    "line_path",
    "parse_p2p",
    "parse_voip_first",
    "parse_voip_line",
    "point_voip_line",
    "read_p2p",
    "read_voip_first",
    "read_voip_line",
    "ring_voip_first",
    "server_edits",
    "set_p2p",
    "turn_off_p2p",
]
