"""``python -m aiohikvision report``: a device's report from a terminal, to attach to an issue."""

from __future__ import annotations

import asyncio
import json
from typing import TYPE_CHECKING

from aiohikvision import VideoChunk
from aiohikvision.__main__ import DEVICE_PASSWORD_VARIABLE, PASSWORD_VARIABLE, LiveTally, main, run_report
from aiohikvision.media.webcodecs import h264_codec
from tests.fakes import FakeIsapiDevice, FakeRtspServer
from tests.fakes.rtsp import SPS
from tests.rtsp.conftest import until

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable
    from pathlib import Path

    import pytest
    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]


async def test_a_report_from_the_terminal(
    serve: Serve, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The command reads the device, says what it found and writes the report to a file."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    monkeypatch.setenv(PASSWORD_VARIABLE, fake.password)
    monkeypatch.chdir(tmp_path)
    argv = ["report", "127.0.0.1", "--port", str(server.port), "--username", fake.username]
    # The command runs its own event loop: in a thread, while the fake device answers here
    assert await asyncio.to_thread(main, argv) == 0
    report = json.loads((tmp_path / "aiohikvision-report-DS-KD8003-IME1-B.json").read_text())
    assert report["device"]["model"] == "DS-KD8003-IME1(B)"
    printed = capsys.readouterr().out
    assert "DS-KD8003-IME1(B) V3.7.3 build 260915 (VIS)" in printed
    assert "talk_packet: 40ms (rule)" in printed
    assert "These are the defaults" not in printed
    assert "things aiohikvision cannot do yet:" in printed
    assert "  + Change whether the device connects to Hik-Connect." in printed
    assert "attach it to https://github.com/webysther/aio-hikvision/issues/new" in printed
    assert fake.password not in printed


async def test_what_the_terminal_says_of_a_device_it_cannot_read(
    serve: Serve, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """A refused account is said, and no file is written."""
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    output = tmp_path / "report.json"
    status = await run_report(
        "127.0.0.1", fake.username, "wrong", port=server.port, https=False, output=output
    )
    assert status == 1
    assert "BadCredentials" in capsys.readouterr().err
    assert not output.exists()


async def test_a_device_that_offers_nothing_more(
    serve: Serve, tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """Nothing is asked for a device whose every announced write is covered."""
    monkeypatch.setattr("aiohikvision.report.offered", lambda _documents: ())
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    output = tmp_path / "report.json"
    assert not await run_report(
        "127.0.0.1", fake.username, fake.password, port=server.port, https=False, output=output
    )
    assert "cannot do yet" not in capsys.readouterr().out


async def test_what_was_not_recognised_is_printed(
    serve: Serve, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The documents that failed are pointed out; a model no rule knows is said plainly, as no failure."""
    fake = FakeIsapiDevice("camera_g3", overrides={"/ISAPI/System/status": (500, "")})
    server = await serve(fake)
    output = tmp_path / "camera.json"
    assert (
        await run_report(
            "127.0.0.1", fake.username, fake.password, port=server.port, https=False, output=output
        )
        == 0
    )
    printed = capsys.readouterr().out
    assert (
        "\n  These are the defaults, as nothing special was needed so far for this model and firmware\n"
        in printed
    )
    assert "! no rule" not in printed
    assert "! failed: /ISAPI/System/status" in printed
    assert output.exists()


def test_the_password_is_asked_for(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without the variable the password is asked for, never taken from the command line."""
    monkeypatch.delenv(PASSWORD_VARIABLE, raising=False)
    monkeypatch.delenv(DEVICE_PASSWORD_VARIABLE, raising=False)
    asked: list[str] = []

    def getpass(prompt: str) -> str:
        asked.append(prompt)
        return "pw"

    monkeypatch.setattr("getpass.getpass", getpass)
    monkeypatch.setattr("aiohikvision.__main__.asyncio.run", lambda coroutine: coroutine.close() or 7)
    assert main(["report", "192.0.2.10"]) == 7
    assert asked == ["Password of admin: "]


def rtsp_at(port: int) -> dict[str, tuple[int, str]]:
    """Return the answer of a device whose RTSP is on ``port``."""
    accesses = (
        '<AdminAccessProtocolList xmlns="http://www.isapi.org/ver20/XMLSchema"><AdminAccessProtocol>'
        f"<protocol>RTSP</protocol><portNo>{port}</portNo></AdminAccessProtocol></AdminAccessProtocolList>"
    )
    return {"/ISAPI/Security/adminAccesses": (200, accesses)}


async def test_a_stream_played_from_the_terminal(
    serve: Serve, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """``live`` plays the stream for the seconds asked, then says how it came."""
    rtsp = FakeRtspServer()
    await rtsp.start()
    fake = FakeIsapiDevice("door_station", overrides=rtsp_at(rtsp.port))
    rtsp.username, rtsp.password = fake.username, fake.password
    server = await serve(fake)
    monkeypatch.setenv(PASSWORD_VARIABLE, fake.password)
    argv = ["live", "127.0.0.1", "--port", str(server.port), "--username", fake.username]
    playing = asyncio.ensure_future(asyncio.to_thread(main, [*argv, "--seconds", "1", "--audio"]))
    await until(lambda: rtsp.playing)
    for key in (True, False, True, False):
        await rtsp.picture(key=key)
        await rtsp.sound()
    await rtsp.flush()
    assert await playing == 0
    printed = capsys.readouterr().out
    assert f"Codec: {h264_codec(SPS)}" in printed
    assert "First picture after" in printed
    assert "4 pictures, 40.0 a second" in printed
    assert "2 key pictures, every 0.07 s" in printed
    assert "3 chunks of sound (ulaw)" in printed  # the sound before the first picture is not kept
    await rtsp.stop()


async def test_what_the_terminal_says_of_a_stream_it_cannot_play(
    serve: Serve, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """A stream that does not play, one that sends nothing, a device without a camera."""
    rtsp = FakeRtspServer()
    await rtsp.start()
    fake = FakeIsapiDevice("door_station", overrides=rtsp_at(rtsp.port))
    rtsp.username, rtsp.password = fake.username, "another password on RTSP"
    server = await serve(fake)
    monkeypatch.setenv(PASSWORD_VARIABLE, fake.password)
    argv = ["live", "127.0.0.1", "--port", str(server.port), "--username", fake.username, "--seconds"]
    # It ends with the refusal, however long a busy machine takes to get there
    assert await asyncio.to_thread(main, [*argv, "30"]) == 1
    refused = capsys.readouterr().err
    assert "The stream could not be played: RtspAuthFailed" in refused
    assert fake.password not in refused
    rtsp.password = fake.password
    assert await asyncio.to_thread(main, [*argv, "0.3"]) == 1
    assert "No picture in 0.3 s" in capsys.readouterr().out
    await rtsp.stop()
    ns = 'xmlns="http://www.isapi.org/ver20/XMLSchema"'
    blind = FakeIsapiDevice(
        "camera_g3",
        overrides={"/ISAPI/System/capabilities": (200, f"<DeviceCap {ns}><EventCap/></DeviceCap>")},
    )
    server = await serve(blind)
    monkeypatch.setenv(PASSWORD_VARIABLE, blind.password)
    argv = ["live", "127.0.0.1", "--port", str(server.port), "--username", blind.username]
    assert await asyncio.to_thread(main, argv) == 1
    assert "has no camera" in capsys.readouterr().err


def test_a_tally_of_one_picture() -> None:
    """One key picture: no rate to say, and no interval between key pictures."""
    tally = LiveTally()
    tally.take(VideoChunk(0, keyframe=True, data=b"1234"))
    assert tally.lines(1)[2:] == ["1 pictures", "4 bytes", "1 key picture", "0 chunks of sound"]
