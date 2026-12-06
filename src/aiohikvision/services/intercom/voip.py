"""The VoIP line of a door station (``/ISAPI/System/Network/SIP/<line>``) and its P2P mode.

A door station calls over standard SIP through a VoIP line (its web page's **Device Access →
VoIP**; a DS-KD8003, V3.7.3, has two, and the page shows the first): enabled, it registers
with a server (``proxy`` and ``proxyPort``) as a number (``userName``, the page's **Number**)
under a user name (``authID``, **Register User Name**), shown by a name (``displayName``), for
``expires`` minutes (15 to 99). The line says whether it is registered (``registerStatus``).
Its password is neither read (the device never gives it back) nor written: a line written
here keeps it.

With P2P on (``SIPMgr/SIPP2PParams``, JSON), the door station calls the addresses of a list
instead of registering with a server.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import VerifyMismatch, patch_and_verify

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

LINE_PATH = "/ISAPI/System/Network/SIP/{line}"
P2P_PATH = "/ISAPI/System/Network/SIP/SIPMgr/SIPP2PParams"
# The line its web page shows, which calls Home Assistant.
FIRST_LINE = 1
# The number a line without one registers as (the web page's example in the guides).
DEFAULT_NUMBER = "100"
P2P_FIELD = "enabled"


@dataclass(frozen=True, slots=True)
class VoipLine:
    """A VoIP line of a door station, as it reads (without its password)."""

    line: int
    enabled: bool
    registered: bool
    # The address of the SIP server it registers with ("" when none).
    server: str
    port: int | None
    # The number it registers as, and the user name it registers under.
    number: str
    user_name: str
    display_name: str
    # How long a registration lasts, in minutes.
    expires: int | None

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
        number=(standard.text("userName") or "").strip(),
        user_name=(standard.text("authID") or "").strip(),
        display_name=(standard.text("displayName") or "").strip(),
        expires=_number(standard, "expires"),
    )


def _line_path(line: int) -> str:
    return LINE_PATH.format(line=seg(str(line)))


async def read_voip_line(link: IsapiLink, line: int = FIRST_LINE) -> VoipLine | None:
    """Read a VoIP line; None when the door station has no such line (no standard SIP)."""
    return parse_voip_line(await link.read_xml(_line_path(line), optional=True), line)


def parse_p2p(document: object) -> bool | None:
    """Whether P2P is on, from the answer of ``SIPP2PParams``; None when it does not say."""
    enabled = document.get(P2P_FIELD) if isinstance(document, dict) else None
    return enabled if isinstance(enabled, bool) else None


async def read_p2p(link: IsapiLink) -> bool | None:
    """Read whether the VoIP lines call by P2P; None when the door station does not say."""
    return parse_p2p(await link.read_json(P2P_PATH, optional=True))


async def turn_off_p2p(link: IsapiLink) -> None:
    """Turn P2P off, so that the line registers with its server, and read it back."""
    document = await link.read_json(P2P_PATH)
    if not isinstance(document, dict) or P2P_FIELD not in document:
        msg = "the door station does not say whether P2P is on"
        raise Unsupported(msg)
    document[P2P_FIELD] = False
    await link.call("PUT", P2P_PATH, body=json.dumps(document), content_type="application/json")
    if await read_p2p(link) is not False:
        msg = "P2P stays on"
        raise VerifyMismatch(msg, 200, "verify", element=P2P_FIELD)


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
    edits = {
        "Standard/enabled": "true",
        "Standard/proxy": server,
        "Standard/proxyPort": str(port),
    }
    if not current.number:
        edits["Standard/userName"] = number
    if not current.user_name:
        edits["Standard/authID"] = number
    await patch_and_verify(link, _line_path(line), edits)
    if await read_p2p(link):
        await turn_off_p2p(link)


__all__ = [
    "DEFAULT_NUMBER",
    "FIRST_LINE",
    "VoipLine",
    "parse_p2p",
    "parse_voip_line",
    "point_voip_line",
    "read_p2p",
    "read_voip_line",
    "turn_off_p2p",
]
