"""Whom a door station calls over standard SIP, and how: ``Intercom.voip``.

A door station calls in one of two ways (:meth:`Voip.set_p2p` chooses):

- one of its lines registers with a SIP server, as a phone does: yours (``aiohikvision.sip``), a
  PBX (Asterisk, FreePBX, 3CX, Yeastar, a FRITZ!Box) or a provider. :meth:`Voip.register` sets its
  account, and :meth:`Voip.wait_registered` says whether the server took it;
- by P2P, it calls the address of a number straight, without a server (:meth:`Voip.p2p_numbers`).

Which number a room or a button calls is elsewhere (``Intercom.phone_book``, ``Intercom.buttons``),
and so is when the line rings (``Intercom.ring_voip_first``).

A write changes only what it is asked to and reads it back: ``Unsupported`` on a device without it,
``VerifyMismatch`` when the device does not keep it, ``AccountRefused`` or another ``ValueError``
before anything is sent for what it does not take. A password is sent as it is, never read back
(the device does not give it) and never logged: prefer HTTPS.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.models.voip import SIP_PORT, P2pNumber
from aiohikvision.parsers import voip as parse
from aiohikvision.parsers._json import integer
from aiohikvision.parsers.intercom import parse_limits
from aiohikvision.parsers.network import parse_sip_lines
from aiohikvision.services._untried import untried
from aiohikvision.services.intercom.voip import (
    FIRST_LINE,
    VoipLine,
    line_path,
    parse_voip_line,
    read_p2p,
    read_voip_line,
    server_edits,
    set_p2p,
)
from aiohikvision.services.write import VerifyMismatch, patch_and_verify, read_back

if TYPE_CHECKING:
    from collections.abc import Sequence

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.intercom import FieldLimits
    from aiohikvision.models.voip import VoipAccount

LINES: Final = "/ISAPI/System/Network/SIP"
P2P_COMMAND: Final = "/ISAPI/System/Network/SIP/SIPMgr/{command}SIPP2PCallInfo?format=json"
P2P_LIMITS: Final = "/ISAPI/System/Network/SIP/SIPMgr/SIPP2PCallInfo/capabilities?format=json"
CODECS: Final = "/ISAPI/System/Audio/AudioCodingPriorityParams?format=json"
CODEC_LIMITS: Final = "/ISAPI/System/Audio/AudioCodingPriorityParams/capabilities?format=json"
PASSWORD: Final = "Standard/password"  # noqa: S105  # an element
EXPIRES: Final = "Standard/expires"
G711: Final = ("G.711ulaw", "G.711alaw")
"""The codecs every SIP server and phone speaks, for :meth:`Voip.set_codecs`."""
REGISTRATION_TIMEOUT: Final = 60.0
"""How long :meth:`Voip.wait_registered` waits, in seconds: a SIP client gives a request up after 32 s
without an answer (RFC 3261, timer F), and this leaves room for a second one."""
REGISTRATION_INTERVAL: Final = 2.0
"""How often it asks, in seconds."""
PAGE: Final = 30
"""The P2P numbers asked for at once: the most a DS-KD8003 returns."""
MAX_PAGES: Final = 100
"""Where a search stops, on a device that never says it is over: more than the 64 numbers of a
DS-KD8003."""


class Voip:
    """The standard SIP of a door station: its lines, their accounts, P2P and the codecs."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and change it through the link of the door station."""
        self.link = link

    # ------------------------------------------------------------ lines

    async def lines(self) -> tuple[VoipLine, ...]:
        """Read every line, on or off (a DS-KD8003 has two); empty without standard SIP."""
        lines = parse_sip_lines(await self.link.read_xml(LINES, optional=True))
        return tuple(line for number, node in lines if (line := parse_voip_line(node, number)) is not None)

    async def limits(self, line: int = FIRST_LINE) -> dict[str, FieldLimits]:
        """Read what a line takes in each field of a :class:`VoipAccount`, by its name.

        A DS-KD8003 takes a password of 16 characters at most, shorter than those many servers
        make up: show it to whoever types the account. Empty when the device does not say.
        """
        return parse.parse_line_limits(
            await self.link.read_text(f"{line_path(line)}/capabilities", optional=True)
        )

    @untried
    async def register(self, account: VoipAccount, line: int = FIRST_LINE) -> VoipLine:
        """Have a line register with a SIP server, and return it as it reads back.

        The line is turned on and P2P off. What the account leaves out (None) stays as it is,
        but the user name, which is then the number. ``AccountRefused`` names the field the door
        station does not take, before anything is sent.

        It registers in its own time: ask :meth:`wait_registered`.
        """
        path = line_path(line)
        await self._line(line)
        account.check(await self.limits(line))
        document = RawDocument((await self.link.call("GET", path)).text)
        edits = server_edits(document, account.server, account.port) | {
            "Standard/authID": account.number,
            "Standard/userName": account.login,
        }
        if account.display_name is not None:
            edits["Standard/displayName"] = account.display_name
        if account.expires is not None:
            edits[EXPIRES] = str(account.expires)
        for element, value in edits.items():
            if not document.set(element, value):
                msg = f"{path} has no element {element}"
                raise Unsupported(msg)
        if account.password is not None and not document.set(PASSWORD, account.password):
            # The device leaves it out of what it answers, and takes it at the end of the line
            last = EXPIRES if document.has(EXPIRES) else "Standard/authID"
            document.insert_after(last, "password", account.password)
        await self.link.write_xml(path, document.text)
        await read_back(self.link, path, edits)
        if await read_p2p(self.link):
            await set_p2p(self.link, enabled=False)
        return await self._line(line)

    async def _line(self, line: int) -> VoipLine:
        """Read a line; ``Unsupported`` when the door station has no such one."""
        found = await read_voip_line(self.link, line)
        if found is None:
            msg = f"the door station has no standard SIP on VoIP line {line}"
            raise Unsupported(msg)
        return found

    @untried
    async def turn_off(self, line: int = FIRST_LINE) -> None:
        """Turn a line off: it no longer registers nor calls. Its account stays."""
        await patch_and_verify(self.link, line_path(line), {"Standard/enabled": "false"})

    async def wait_registered(
        self,
        line: int = FIRST_LINE,
        *,
        timeout: float = REGISTRATION_TIMEOUT,  # noqa: ASYNC109  # it answers, instead of raising
        interval: float = REGISTRATION_INTERVAL,
    ) -> bool:
        """Wait until a line says it is registered; False when it does not within ``timeout`` seconds.

        False means a wrong address, number, user name or password, or a server that does not
        answer: the door station does not say which. A line registered before its account changed
        may say so a while longer: what tells for sure is its registration on the server.
        """
        loop = asyncio.get_running_loop()
        until = loop.time() + timeout
        while True:
            if (await self._line(line)).registered:
                return True
            if loop.time() + interval > until:
                return False
            await asyncio.sleep(interval)

    # ------------------------------------------------------------ P2P

    async def set_p2p(self, *, enabled: bool) -> None:
        """Have it call by P2P, or by the SIP server of its lines, and read it back."""
        await set_p2p(self.link, enabled=enabled)

    async def p2p_limits(self) -> dict[str, FieldLimits]:
        """Read what a P2P number takes, as the device names it: ``callNumber``, ``addressingFormatType``.

        A DS-KD8003 takes numbers from 1 to 9999 and IPv4 addresses only. Empty when it does not say.
        """
        return parse_limits(await self.link.read_text(P2P_LIMITS, optional=True) or "")

    async def p2p_numbers(self) -> tuple[P2pNumber, ...]:
        """Read the numbers it calls by P2P; ``Unsupported`` on a device without P2P."""
        search = str(uuid.uuid4())
        found: list[P2pNumber] = []
        for _ in range(MAX_PAGES):
            asked = {"searchID": search, "maxResults": PAGE, "searchResultPosition": len(found)}
            answer = (await self._command("POST", "Search", asked)).json()
            page = parse.parse_p2p_numbers(answer)
            found += page
            total = integer(answer.get("totalMatches")) if isinstance(answer, dict) else None
            if not page or len(found) >= (total or 0):
                break
        return tuple(found)

    @untried
    async def add_p2p_number(
        self,
        number: int,
        address: str,
        port: int = SIP_PORT,
        *,
        period: int | None = None,
        building: int | None = None,
        unit: int | None = None,
    ) -> P2pNumber:
        """Add a number to call by P2P, and return it as it reads back.

        The period, the building and the unit are for a device that asks for them (an outer door
        station). It calls it once P2P is on (:meth:`set_p2p`).
        """
        wanted = P2pNumber(0, number, address, port, period, building, unit)
        body = await self._p2p_body(wanted)
        before = {entry.id for entry in await self.p2p_numbers()}
        await self._command("POST", "Add", body)
        return _kept([entry for entry in await self.p2p_numbers() if entry.id not in before], wanted)

    @untried
    async def change_p2p_number(self, entry: P2pNumber) -> P2pNumber:
        """Change a number to what ``entry`` says (``dataclasses.replace`` of one read)."""
        body = await self._p2p_body(entry)
        await self._command("PUT", "Modify", {"P2PID": entry.id, **body})
        return _kept([kept for kept in await self.p2p_numbers() if kept.id == entry.id], entry)

    @untried
    async def remove_p2p_numbers(self, *entries: P2pNumber) -> None:
        """Remove numbers it calls by P2P."""
        if not entries:
            return
        ids = {entry.id for entry in entries}
        body = {"P2PIDList": [{"P2PID": entry_id} for entry_id in sorted(ids)]}
        await self._command("POST", "Delete", body)
        if any(entry.id in ids for entry in await self.p2p_numbers()):
            msg = "the door station kept a P2P number"
            raise VerifyMismatch(msg, 200, "verify", element="P2PID")

    async def _p2p_body(self, entry: P2pNumber) -> dict[str, Any]:
        """Return a number as the device takes it; ``ValueError`` for one it does not."""
        kind = parse.address_kind(entry.address)
        limits = await self.p2p_limits()
        for name, value in (("callNumber", entry.number), ("port", entry.port)):
            taken = limits.get(name)
            if taken is not None and not (taken.minimum or 0) <= value <= (taken.maximum or value):
                msg = f"{name} is from {taken.minimum} to {taken.maximum}"
                raise ValueError(msg)
        kinds = limits.get("addressingFormatType")
        if kinds is not None and kind not in kinds.options:
            msg = f"the door station calls {', '.join(kinds.options)} only, not {kind}"
            raise ValueError(msg)
        place = {"periodNumber": entry.period, "buildingNumber": entry.building, "unitNumber": entry.unit}
        return {
            "callNumber": entry.number,
            "addressingFormatType": kind,
            parse.ADDRESS_FIELDS[kind]: entry.address,
            "port": entry.port,
            **{name: value for name, value in place.items() if value is not None},
        }

    async def _command(self, method: str, command: str, body: dict[str, Any]) -> Any:  # noqa: ANN401  # the link's reply
        return await self.link.call(
            method,
            P2P_COMMAND.format(command=command),
            body=json.dumps(body),
            content_type="application/json",
        )

    # ------------------------------------------------------------ codecs

    async def codecs(self) -> tuple[str, ...]:
        """Read the sound codecs it offers in a call, the first first; empty when it does not say."""
        return parse.parse_codecs(await self.link.read_json(CODECS, optional=True))

    async def codec_options(self) -> tuple[str, ...]:
        """Read the codecs it can offer, as it writes them; empty when it does not say."""
        limits = parse_limits(await self.link.read_text(CODEC_LIMITS, optional=True) or "")
        codecs = limits.get("priorityParamsList/audioEncoding")
        return codecs.options if codecs is not None else ()

    @untried
    async def set_codecs(self, codecs: Sequence[str] = G711) -> None:
        """Have it offer these sound codecs only, the first first, and read it back.

        G.711 alone, the default, is what servers and browsers agree on without converting.
        """
        options = await self.codec_options()
        if not codecs or len(set(codecs)) != len(codecs):
            msg = "one codec or more, each once"
            raise ValueError(msg)
        if options and not set(codecs) <= set(options):
            msg = f"the door station offers {', '.join(options)}"
            raise ValueError(msg)
        ranked = [{"priorityID": rank, "audioEncoding": codec} for rank, codec in enumerate(codecs, 1)]
        await self.link.call(
            "PUT",
            CODECS,
            body=json.dumps({"priorityParamsList": ranked}),
            content_type="application/json",
        )
        if await self.codecs() != tuple(codecs):
            msg = "the door station did not keep the codecs"
            raise VerifyMismatch(msg, 200, "verify", element="audioEncoding")


def _kept(entries: Sequence[P2pNumber], wanted: P2pNumber) -> P2pNumber:
    """Return the entry written, as it reads back; ``VerifyMismatch`` when the device did not keep it."""
    for entry in entries:
        if (entry.number, entry.address, entry.port) == (wanted.number, wanted.address, wanted.port):
            return entry
    msg = f"the door station did not keep the P2P number {wanted.number}"
    raise VerifyMismatch(msg, 200, "verify", element="callNumber")


__all__ = ["G711", "Voip"]
