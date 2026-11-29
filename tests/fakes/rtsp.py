"""An RTSP server on loopback that plays synthetic H.264, as a Hikvision camera describes it.

It asks for digest authentication (MD5, qop=auth) from DESCRIBE on, sets tracks up interleaved
on the connection, and plays what the test pushes: :meth:`FakeRtspServer.picture` sends the
next picture of a synthetic stream (``tests.fakes.video``: flat colours encoded with x264, the
parameter sets before each key picture), each NAL unit in one packet or in FU-A pieces
(RFC 6184), and :meth:`FakeRtspServer.sound` 20 ms of PCMU. No real video.
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import re
import secrets
import struct
from dataclasses import dataclass, field

from tests.fakes.video import encoded

PICTURES = encoded()
SPS, PPS = PICTURES[0][1][0], PICTURES[0][1][1]
"""The parameter sets of the synthetic stream, as its description gives them."""
MTU = 400
"""Small, so that a key picture goes in FU-A pieces."""
_PARAM = re.compile(r'(\w+)=(?:"([^"]*)"|([^\s,]+))')


def _md5(text: str) -> str:
    return hashlib.md5(text.encode(), usedforsecurity=False).hexdigest()


def sdp(video: str = "H264", *, sprop: bool = True, audio: bool = True) -> str:
    """Return a description as a Hikvision camera gives it (made-up values, documentation address)."""
    fmtp = f"a=fmtp:96 profile-level-id={SPS[1:4].hex()};packetization-mode=1"
    if sprop:
        sets = ",".join(base64.b64encode(nal).decode() for nal in (SPS, PPS))
        fmtp += f";sprop-parameter-sets={sets}"
    lines = [
        "v=0",
        "o=- 1 1 IN IP4 192.0.2.10",
        "s=Media Presentation",
        "c=IN IP4 0.0.0.0",
        "t=0 0",
        "a=control:*",
        "m=video 0 RTP/AVP 96",
        f"a=rtpmap:96 {video}/90000",
        fmtp,
        "a=control:trackID=1",
    ]
    if audio:
        lines += ["m=audio 0 RTP/AVP 0", "a=rtpmap:0 PCMU/8000", "a=control:trackID=2"]
    lines += ["m=application 0 RTP/AVP 107", "a=rtpmap:107 isapi.metadata/90000", "a=control:trackID=3"]
    return "\r\n".join(lines) + "\r\n"


@dataclass
class Played:
    """A connection of a player: what it set up and whether it plays."""

    writer: asyncio.StreamWriter
    channels: dict[str, int] = field(default_factory=dict)
    playing: bool = False
    session: str = field(default_factory=lambda: str(secrets.randbelow(10**8)))
    sequence: dict[int, int] = field(default_factory=dict)


@dataclass
class FakeRtspServer:
    """A camera's RTSP server: digest, interleaved tracks, and pictures pushed by the test."""

    username: str = "operator"
    password: str = "s3cret-pass"  # noqa: S105  # the test account
    realm: str = "IP Camera(TEST1)"
    description: str = field(default_factory=sdp)
    session_timeout: int = 60
    max_sessions: int | None = None
    refuse_keepalives: int = 0
    """Answer this many keepalives 401 with a new nonce (an expired one)."""
    session_lost: bool = False
    """Answer keepalives 454 (Session Not Found)."""
    public: str = "OPTIONS, DESCRIBE, SETUP, PLAY, TEARDOWN, GET_PARAMETER"
    requests: list[tuple[str, str, dict[str, str]]] = field(default_factory=list)
    failed_logins: int = 0
    players: list[Played] = field(default_factory=list)
    nonces: set[str] = field(default_factory=set)
    port: int = 0
    _server: asyncio.Server | None = None
    _timestamp: int = 0
    _next: int = 0

    async def start(self) -> None:
        """Listen on loopback."""
        self._server = await asyncio.start_server(self._serve, "127.0.0.1", 0)
        self.port = self._server.sockets[0].getsockname()[1]

    async def stop(self) -> None:
        """Stop listening and close the connections."""
        for played in self.players:
            played.writer.close()
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()

    def url(self, path: str = "/Streaming/Channels/101", *, account: bool = True) -> str:
        """Return the address of a stream, the account in it unless told not to."""
        user = f"{self.username}:{self.password}@" if account else ""
        return f"rtsp://{user}127.0.0.1:{self.port}{path}"

    @property
    def playing(self) -> list[Played]:
        """Return the connections that play."""
        return [played for played in self.players if played.playing]

    def methods(self) -> list[str]:
        """Return the methods asked, in order."""
        return [method for method, _, _ in self.requests]

    async def picture(self, *, key: bool = False, in_band: bool = True) -> None:
        """Send the next picture to every player, or the next key picture.

        A key picture carries its parameter sets, unless told not to (``in_band``).
        """
        self._timestamp += 3000
        if key:
            self._next = next(
                i for i in range(self._next, self._next + len(PICTURES)) if PICTURES[i % len(PICTURES)][0]
            )
        _, nals = PICTURES[self._next % len(PICTURES)]
        self._next += 1
        payloads = []
        for nal in nals:
            if not in_band and nal[0] & 0x1F in {7, 8}:
                continue
            payloads.extend(_fragments(nal) if len(nal) > MTU else [nal])
        for played in self.playing:
            for index, payload in enumerate(payloads):
                self._send(played, "video", 96, payload, marker=index == len(payloads) - 1)
            await played.writer.drain()

    async def flush(self) -> None:
        """Send one more picture: FFmpeg's parser hands a picture on once the next one begins."""
        await self.picture()

    async def sound(self) -> None:
        """Send 20 ms of PCMU silence to every player that set the sound up."""
        for played in self.playing:
            if "audio" in played.channels:
                self._send(played, "audio", 0, b"\xff" * 160, marker=False)
                await played.writer.drain()

    async def frame(self, channel: int, data: bytes) -> None:
        """Send a raw interleaved frame to every player (RTCP, junk)."""
        for played in self.playing:
            played.writer.write(b"$" + bytes([channel]) + struct.pack("!H", len(data)) + data)
            await played.writer.drain()

    async def say(self, text: str) -> None:
        """Send a message of the server's own to every player (a request, as ANNOUNCE)."""
        for played in self.playing:
            played.writer.write(text.encode())
            await played.writer.drain()

    def hang_up(self) -> None:
        """Close the connection of every player."""
        for played in self.playing:
            played.writer.close()

    def _send(self, played: Played, track: str, payload_type: int, payload: bytes, *, marker: bool) -> None:
        channel = played.channels.get(track)
        if channel is None:
            return
        sequence = played.sequence.get(channel, 0)
        played.sequence[channel] = (sequence + 1) & 0xFFFF
        timestamp = self._timestamp if track == "video" else self._timestamp // 90 * 8
        header = struct.pack("!BBHII", 0x80, (0x80 if marker else 0) | payload_type, sequence, timestamp, 7)
        packet = header + payload
        played.writer.write(b"$" + bytes([channel]) + struct.pack("!H", len(packet)) + packet)

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        played = Played(writer)
        self.players.append(played)
        with contextlib.suppress(asyncio.IncompleteReadError, ConnectionError):
            while True:
                head = (await reader.readuntil(b"\r\n\r\n")).decode()
                start, *lines = head.strip().split("\r\n")
                method, uri, _ = start.split(" ")
                headers = {
                    k.strip().lower(): v.strip() for k, _, v in (line.partition(":") for line in lines)
                }
                self.requests.append((method, uri, headers))
                writer.write(self._answer(played, method, uri, headers))
                await writer.drain()
                if method == "TEARDOWN":
                    break
        played.playing = False
        writer.close()

    def _answer(self, played: Played, method: str, uri: str, headers: dict[str, str]) -> bytes:
        extra: dict[str, str] = {}
        body = ""
        if method != "OPTIONS" and (denied := self._check(method, uri, headers)) is not None:
            return self._response(headers, *denied)
        if method == "OPTIONS":
            extra["Public"] = self.public
        elif method == "DESCRIBE":
            if self.max_sessions is not None and len(self.playing) >= self.max_sessions:
                return self._response(headers, 453, "Not Enough Bandwidth", {})
            if not uri.endswith("/Streaming/Channels/101") and not uri.endswith("/Streaming/Channels/102"):
                return self._response(headers, 404, "Not Found", {})
            extra["Content-Base"] = uri + "/"
            extra["Content-Type"] = "application/sdp"
            body = self.description
        elif method == "SETUP":
            track = {"1": "video", "2": "audio"}.get(uri.rpartition("=")[2], "metadata")
            found = re.search(r"interleaved=(\d+)", headers.get("transport", ""))
            channel = int(found[1]) if found else 0
            played.channels[track] = channel
            extra["Transport"] = f"RTP/AVP/TCP;unicast;interleaved={channel}-{channel + 1}"
            extra["Session"] = f"{played.session};timeout={self.session_timeout}"
        elif method == "PLAY":
            played.playing = True
            extra["Session"] = played.session
        elif method in {"GET_PARAMETER", "OPTIONS"} and played.playing and self.session_lost:
            return self._response(headers, 454, "Session Not Found", {})
        return self._response(headers, 200, "OK", extra, body)

    def _check(
        self, method: str, uri: str, headers: dict[str, str]
    ) -> tuple[int, str, dict[str, str]] | None:
        header = headers.get("authorization", "")
        if not header.startswith("Digest "):
            return 401, "Unauthorized", {"WWW-Authenticate": self._challenge()}
        params = {m[0]: m[1] or m[2] for m in _PARAM.findall(header[7:])}
        nonce = params.get("nonce", "")
        if method == "GET_PARAMETER" and self.refuse_keepalives > 0:
            self.refuse_keepalives -= 1
            return 401, "Unauthorized", {"WWW-Authenticate": self._challenge()}
        ha1 = _md5(f"{params.get('username')}:{self.realm}:{self.password}")
        ha2 = _md5(f"{method}:{params.get('uri')}")
        expected = _md5(f"{ha1}:{nonce}:{params.get('nc')}:{params.get('cnonce')}:auth:{ha2}")
        if nonce not in self.nonces or params.get("response") != expected or params.get("uri") != uri:
            self.failed_logins += 1
            return 401, "Unauthorized", {"WWW-Authenticate": self._challenge()}
        return None

    def _challenge(self) -> str:
        nonce = secrets.token_hex(12)
        self.nonces.add(nonce)
        return f'Digest realm="{self.realm}", nonce="{nonce}", qop="auth", stale="FALSE"'

    @staticmethod
    def _response(
        headers: dict[str, str], status: int, reason: str, extra: dict[str, str], body: str = ""
    ) -> bytes:
        lines = [f"RTSP/1.0 {status} {reason}", f"CSeq: {headers.get('cseq', '0')}"]
        lines += [f"{name}: {value}" for name, value in extra.items()]
        if body:
            lines.append(f"Content-Length: {len(body.encode())}")
        return ("\r\n".join(lines) + "\r\n\r\n" + body).encode()


def _fragments(nal: bytes) -> list[bytes]:
    """Return a NAL unit in FU-A pieces (RFC 6184 5.8)."""
    indicator = (nal[0] & 0xE0) | 28
    kind = nal[0] & 0x1F
    data = nal[1:]
    pieces = [data[at : at + MTU] for at in range(0, len(data), MTU)]
    out = []
    for index, piece in enumerate(pieces):
        header = kind | (0x80 if index == 0 else 0) | (0x40 if index == len(pieces) - 1 else 0)
        out.append(bytes([indicator, header]) + piece)
    return out
