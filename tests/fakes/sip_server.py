"""A SIP server that registers extensions, as Asterisk or an indoor station does, for tests."""

from __future__ import annotations

import asyncio
import hashlib
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Final

from aiosipua import SipMessage, SipRequest

if TYPE_CHECKING:
    from aiosipua import SipResponse

REALM: Final = "REDACTED"
NONCE: Final = "5f0c"
CHALLENGE: Final = f'WWW-Authenticate: Digest realm="{REALM}",nonce="{NONCE}",algorithm=MD5\r\n'


def _md5(text: str) -> str:
    return hashlib.md5(text.encode()).hexdigest()  # noqa: S324  # what SIP's digest asks for


@dataclass
class FakeSipServer(asyncio.DatagramProtocol):
    """It challenges a REGISTER, checks its password, and keeps who registered."""

    user: str = "200"
    password: str = "REDACTED-1"  # noqa: S105  # an invented one
    granted: int = 600
    """The seconds it grants."""
    at_least: int = 0
    """The shortest registration it takes (423 for a shorter one)."""
    silent: bool = False
    """Whether it leaves everything unanswered, as one out of reach."""
    refuses: str = ""
    """What it answers every REGISTER, when not empty."""
    requests: list[SipRequest] = field(default_factory=list)
    """Every REGISTER it got."""
    contacts: dict[str, str] = field(default_factory=dict)
    """Where each number that registered is."""

    def __post_init__(self) -> None:
        """Start with no socket."""
        self._socket: asyncio.DatagramTransport | None = None

    async def start(self, host: str = "127.0.0.1") -> int:
        """Listen, and return the port."""
        loop = asyncio.get_running_loop()
        self._socket, _ = await loop.create_datagram_endpoint(lambda: self, local_addr=(host, 0))
        return int(self._socket.get_extra_info("sockname")[1])

    def stop(self) -> None:
        """Stop listening."""
        assert self._socket is not None
        self._socket.close()

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        """Answer a REGISTER."""
        message: SipRequest | SipResponse = SipMessage.parse(data)
        assert isinstance(message, SipRequest)
        self.requests.append(message)
        if not self.silent:
            status, headers = self._answer(message)
            self._send(message, status, headers, addr)

    def _answer(self, request: SipRequest) -> tuple[str, str]:
        number = re.search(r"sip:([^@]+)@", request.get_header("to") or "")
        assert number is not None
        expires = int(request.get_header("expires") or 0)
        if self.refuses:
            return self.refuses, ""
        if self.password and not self._knows(request.get_header("authorization") or ""):
            return "401 Unauthorized", CHALLENGE
        if expires == 0:
            self.contacts.pop(number[1], None)
            return "200 OK", ""
        if expires < self.at_least:
            return "423 Interval Too Brief", f"Min-Expires: {self.at_least}\r\n"
        self.contacts[number[1]] = request.get_header("contact") or ""
        return "200 OK", f"Expires: {self.granted}\r\n"

    def _knows(self, authorization: str) -> bool:
        """Whether the answer to the challenge is the one of the user and password (RFC 2617)."""
        said = dict(re.findall(r'(\w+)="?([^",]+)"?', authorization))
        ha1 = _md5(f"{self.user}:{REALM}:{self.password}")
        ha2 = _md5(f"REGISTER:{said.get('uri')}")
        middle = f"{said['nc']}:{said['cnonce']}:{said['qop']}:" if "qop" in said else ""
        return said.get("username") == self.user and said.get("response") == _md5(
            f"{ha1}:{NONCE}:{middle}{ha2}"
        )

    def _send(self, request: SipRequest, status: str, headers: str, addr: tuple[str, int]) -> None:
        assert self._socket is not None
        same = "".join(
            f"{name}: {request.get_header(name.lower())}\r\n" for name in ("Via", "From", "Call-ID", "CSeq")
        )
        self._socket.sendto(
            f"SIP/2.0 {status}\r\n{same}To: {request.get_header('to')};tag=1\r\n{headers}"
            "Content-Length: 0\r\n\r\n".encode(),
            addr,
        )
