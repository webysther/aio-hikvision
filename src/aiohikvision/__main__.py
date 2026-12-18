"""aiohikvision from a terminal: ``python -m aiohikvision report <host>``, ``live <host>`` or ``api``.

- ``report`` reads a device the way :meth:`aiohikvision.Device.report` does (GET only,
  nothing is changed), prints what the library makes of it, and writes the anonymized report
  to a file to attach to an issue.
- ``live`` plays a stream of its camera for a few seconds, as a browser would get it, and
  prints how it came: the codec, how long the first picture took, the pictures a second,
  the key pictures and the sound.
- ``api`` serves the page of a device in a browser, as ESPHome's ``web_server`` shows one:
  what the library reads of it as a table, next to its log (``aiohikvision[api]``). Without a
  host, the page asks for it.

The password is read from ``AIOHIKVISION_PASSWORD`` or ``DEVICE_PASSWORD`` (as ``.env.example``
names it), or asked for: never from the command line, where the shell's history keeps it. ``api``
reads the account of the Hik-Connect app of its Cloud protocol from ``DEVICE_CLOUD_USERNAME`` and
``DEVICE_CLOUD_PASSWORD`` as well.

``report`` reaches a device through Hikvision's cloud too: ``report <serial number> --cloud
--username <user>`` with an account of the Hik-Connect app, or ``--cloud europe --username
<appKey>`` with the keys of one of Hik-Connect for Teams, its ``secretKey`` given as the password.
"""

from __future__ import annotations

import argparse
import asyncio
import contextlib
import getpass
import itertools
import logging
import os
import re
import sys
import time
from pathlib import Path
from typing import TYPE_CHECKING, Final

from aiohikvision._extras import require
from aiohikvision.errors import HELP_URL, ISSUE_URL
from aiohikvision.media.webcodecs import AudioChunk, AudioConfig, DecoderConfig, VideoChunk
from aiohikvision.models.cloud import CloudRegion
from aiohikvision.models.streaming import StreamId

if TYPE_CHECKING:
    from aiohikvision.patterns.hikvision import Connecting

PASSWORD_VARIABLE: Final = "AIOHIKVISION_PASSWORD"  # noqa: S105  # the name of a variable
DEFAULT_ACCOUNT: Final = "admin"
CLOUD_OF_THE_APP: Final = "app"
"""The ``--cloud`` without a region."""
DEVICE_PASSWORD_VARIABLE: Final = "DEVICE_PASSWORD"  # noqa: S105  # the one of .env.example
WWW_VARIABLE: Final = "AIOHIKVISION_WWW"
"""The folder of a build of ESPHome's page, for ``api``: the Docker image sets it."""
DEFAULT_WEB_PORT: Final = 8080
"""The port ``api`` serves on: ESPHome's dashboard is on 6052, and 8080 is free on most machines."""
CLOUD_PASSWORD_VARIABLE: Final = "AIOHIKVISION_CLOUD_PASSWORD"  # noqa: S105 - its name, not a password
DEVICE_CLOUD_USERNAME_VARIABLE: Final = "DEVICE_CLOUD_USERNAME"  # the one of .env.example
DEVICE_CLOUD_PASSWORD_VARIABLE: Final = "DEVICE_CLOUD_PASSWORD"  # noqa: S105 - its name, as .env.example's
"""The password of the Hik-Connect app's account ``api --cloud-username`` names: never on the command line."""


def main(argv: list[str] | None = None) -> int:
    """Run a command of the terminal; return the exit status."""
    parser = argparse.ArgumentParser(prog="python -m aiohikvision", description=__doc__.split("\n")[0])
    commands = parser.add_subparsers(dest="command", required=True)
    report = commands.add_parser("report", help="read a device and write its anonymized report")
    live = commands.add_parser("live", help="play a stream for a few seconds, and say how it came")
    for command in (report, live):
        command.add_argument("host", help="the address of the device")
        command.add_argument("--port", type=int, help="its HTTP(S) port (80, or 443 with --https)")
        command.add_argument("--https", action="store_true", help="reach it over HTTPS")
        command.add_argument(
            "--sdk", action="store_true", help="reach it through port 8000 (aiohikvision[sdk])"
        )
        command.add_argument("--username", default=DEFAULT_ACCOUNT, help="the account (default: admin)")
    report.add_argument(
        "--cloud",
        nargs="?",
        const=CLOUD_OF_THE_APP,
        choices=[CLOUD_OF_THE_APP, *CloudRegion],
        metavar="REGION",
        help="reach it through Hikvision's cloud (aiohikvision[cloud]), the host being its serial number: "
        "with the user and password of the Hik-Connect app, or, given the region of an account of "
        f"Hik-Connect for Teams ({', '.join(CloudRegion)}), with its appKey and secretKey",
    )
    report.add_argument("--output", type=Path, help="the file to write (default: named after the model)")
    live.add_argument("--stream", default="101", help="the stream: 101 main, 102 sub (default: 101)")
    live.add_argument("--seconds", type=float, default=10.0, help="how long to play (default: 10)")
    live.add_argument("--audio", action="store_true", help="its sound too")
    api = commands.add_parser("api", help="serve the page of a device in a browser, as ESPHome's web_server")
    api.add_argument("host", nargs="?", help="the address of the device (default: the page asks for it)")
    api.add_argument("--username", default=DEFAULT_ACCOUNT, help="the account (default: admin)")
    api.add_argument("--port", type=int, help="its HTTP(S) port (80, or 443 with --https)")
    api.add_argument("--https", action="store_true", help="reach it over HTTPS")
    api.add_argument("--sdk", action="store_true", help="reach it through port 8000 (aiohikvision[sdk])")
    api.add_argument("--listen", default="127.0.0.1", help="the address to serve on (default: 127.0.0.1)")
    api.add_argument(
        "--web-port", type=int, default=DEFAULT_WEB_PORT, help="the port to serve on (default: 8080)"
    )
    api.add_argument("--allow-writes", action="store_true", help="let the page change the device")
    api.add_argument(
        "--allow-generic-writes",
        action="store_true",
        help="let the page change what Map every resource finds too, an experiment (with --allow-writes)",
    )
    api.add_argument(
        "--allowed-host",
        action="append",
        default=[],
        help="a name to answer under besides an address and localhost: that of a proxy in front of it",
    )
    api.add_argument(
        "--cloud-username",
        default=os.environ.get(DEVICE_CLOUD_USERNAME_VARIABLE) or None,
        help="the account of the Hik-Connect app the Cloud protocol goes through"
        f" (default: ${DEVICE_CLOUD_USERNAME_VARIABLE}; its password: ${CLOUD_PASSWORD_VARIABLE}"
        f" or ${DEVICE_CLOUD_PASSWORD_VARIABLE})",
    )
    api.add_argument(
        "--www",
        default=os.environ.get(WWW_VARIABLE),
        help=f"a folder with a build of ESPHome's page (default: ${WWW_VARIABLE}, else ESPHome's own)",
    )
    args = parser.parse_args(argv)
    if args.command == "api":
        if args.allow_generic_writes and not args.allow_writes:
            parser.error("--allow-generic-writes needs --allow-writes")
        return asyncio.run(run_api(args))
    through_cloud = args.command == "report" and args.cloud
    if through_cloud and args.username == DEFAULT_ACCOUNT:
        parser.error("--cloud needs the account of the cloud: --username <user, or appKey>")
    password = (
        os.environ.get(PASSWORD_VARIABLE)
        or os.environ.get(DEVICE_PASSWORD_VARIABLE)
        or getpass.getpass(f"Password of {args.username}: ")
    )
    if through_cloud:
        return asyncio.run(
            run_cloud_report(args.host, args.username, password, args.cloud, output=args.output)
        )
    options = {"port": args.port, "https": args.https, "sdk": args.sdk}
    if args.command == "live":
        return asyncio.run(
            run_live(
                args.host, args.username, password, args.stream, args.seconds, audio=args.audio, **options
            )
        )
    return asyncio.run(run_report(args.host, args.username, password, output=args.output, **options))


async def run_api(args: argparse.Namespace) -> int:
    """Serve the page of a device, connecting first to the one the command names, if any."""
    require("api")
    from aiohikvision.api import Server, serve  # noqa: PLC0415  # needs aiohikvision[api]
    from aiohikvision.errors import HikvisionError  # noqa: PLC0415
    from aiohikvision.patterns.hikvision import connect  # noqa: PLC0415

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    server = Server(
        lambda host, username, password, sdk: connect(
            host, username, password, port=args.port, https=args.https, sdk=sdk
        ),
        allow_writes=args.allow_writes,
        allow_generic_writes=args.allow_generic_writes,
        www=args.www,
        allowed_hosts=frozenset(name.lower() for name in args.allowed_host),
        cloud_username=args.cloud_username,
        cloud_password=os.environ.get(CLOUD_PASSWORD_VARIABLE)
        or os.environ.get(DEVICE_CLOUD_PASSWORD_VARIABLE),
    )
    if args.host:
        password = (
            os.environ.get(PASSWORD_VARIABLE)
            or os.environ.get(DEVICE_PASSWORD_VARIABLE)
            or getpass.getpass(f"Password of {args.username}: ")
        )
        try:
            await server.open(args.host, args.username, password, sdk=args.sdk)
        except HikvisionError as err:
            print(f"The device could not be read: {type(err).__name__} {err}", file=sys.stderr)
            return 1
    with contextlib.suppress(asyncio.CancelledError):
        await serve(server, args.listen, args.web_port)
    return 0


async def run_report(
    host: str,
    username: str,
    password: str,
    *,
    port: int | None,
    https: bool,
    output: Path | None,
    sdk: bool = False,
) -> int:
    """Read a device, print what the library makes of it, and write its report."""
    require("isapi")
    from aiohikvision.patterns.hikvision import connect  # noqa: PLC0415  # needs aiohikvision[isapi]

    return await _report_of(connect(host, username, password, port=port, https=https, sdk=sdk), output=output)


async def run_cloud_report(
    serial: str, username: str, password: str, region: str, *, output: Path | None
) -> int:
    """Read a device through the cloud, as :func:`run_report` does; ``app`` is the one of the app."""
    require("cloud")
    from aiohikvision.cloud.account import CloudAccount  # noqa: PLC0415  # needs aiohikvision[cloud]
    from aiohikvision.cloud.teams import HikConnectTeams  # noqa: PLC0415
    from aiohikvision.patterns.hikvision import connect_cloud  # noqa: PLC0415

    route = None if region == CLOUD_OF_THE_APP else HikConnectTeams(region)
    async with CloudAccount(username, password, route) as account:
        return await _report_of(connect_cloud(account, serial), output=output)


def file_safe(text: str | None, fallback: str) -> str:
    """Return a text as the report command writes it in the name of its file.

    What is not a letter, a digit, a dot or a dash becomes ``-``, none at either end; ``fallback``
    stands for no text.
    """
    return re.sub(r"[^A-Za-z0-9.-]+", "-", text or fallback).strip("-")


async def _report_of(connecting: Connecting, *, output: Path | None) -> int:
    """Read the device of a connection, print what the library makes of it, and write its report."""
    from aiohikvision.errors import HikvisionError  # noqa: PLC0415

    try:
        async with connecting as hik:
            report = await hik.report()
    except HikvisionError as err:
        print(f"The device could not be read: {type(err).__name__} {err}", file=sys.stderr)
        return 1
    target = output or Path(f"aiohikvision-report-{file_safe(report.device['model'], 'device')}.json")
    target.write_text(report.to_json() + "\n", encoding="utf-8")
    print(f"{report.device['model']} {report.device['firmware']} ({report.device['device_type']})")
    print("Domains:", ", ".join(f"{domain} ({how})" for domain, how in report.coverage.items()))
    for name, behaviour in report.behaviours.items():
        print(f"  {name}: {behaviour['value']} ({behaviour['decided_by']})")
    if not any(behaviour["rule"] for behaviour in report.behaviours.values()):
        print("  These are the defaults, as nothing special was needed so far for this model and firmware")
    for note in (*report.unknown, *(f"failed: {entry.path}" for entry in report.failed)):
        print(f"  ! {note}")
    if report.not_covered:
        print(f"This device also offers {len(report.not_covered)} things aiohikvision cannot do yet:")
        for write in report.not_covered:
            print(f"  + {write.does}")
        print(f"Your report brings them closer. To test them, or to lend or donate a device: {HELP_URL}")
    print(f"Report written to {target}: read it, then attach it to {ISSUE_URL}")
    return 0


async def run_live(
    host: str,
    username: str,
    password: str,
    stream: str,
    seconds: float,
    *,
    audio: bool,
    port: int | None,
    https: bool,
    sdk: bool = False,
) -> int:
    """Play a stream for ``seconds``, then print how it came."""
    require("isapi")
    from aiohikvision.errors import HikvisionError  # noqa: PLC0415
    from aiohikvision.patterns.hikvision import connect  # noqa: PLC0415  # needs aiohikvision[isapi]

    tally = LiveTally()
    try:
        async with connect(host, username, password, port=port, https=https, sdk=sdk) as hik:
            if hik.camera is None:
                print(f"{hik.model} has no camera", file=sys.stderr)
                return 1
            async with hik.camera.live(StreamId.parse(stream), audio=audio) as view, asyncio.timeout(seconds):
                async for item in view:
                    tally.take(item)
    except TimeoutError:
        pass  # played for as long as asked
    except HikvisionError as err:
        print(f"The stream could not be played: {type(err).__name__} {err}", file=sys.stderr)
        return 1
    for line in tally.lines(seconds):
        print(line)
    return 0 if tally.pictures else 1


class LiveTally:
    """What a stream sent, as it came: its codec, pictures, key pictures and sound."""

    def __init__(self) -> None:
        """Start counting now."""
        self.started = time.monotonic()
        self.first_picture: float | None = None
        self.codec: str | None = None
        self.pictures = 0
        self.keys: list[int] = []
        self.last_us = 0
        self.picture_bytes = 0
        self.sound = 0
        self.sound_codec: str | None = None

    def take(self, item: DecoderConfig | AudioConfig | VideoChunk | AudioChunk) -> None:
        """Count an item of the stream."""
        if isinstance(item, DecoderConfig):
            self.codec = item.codec
        elif isinstance(item, AudioConfig):
            self.sound_codec = item.codec
        elif isinstance(item, VideoChunk):
            if self.first_picture is None:
                self.first_picture = time.monotonic() - self.started
            self.pictures += 1
            self.picture_bytes += len(item.data)
            self.last_us = item.timestamp_us
            if item.keyframe:
                self.keys.append(item.timestamp_us)
        else:
            self.sound += 1

    def lines(self, seconds: float) -> list[str]:
        """Say how the stream came."""
        if not self.pictures or self.first_picture is None:
            return [f"No picture in {seconds:g} s"]
        played = self.last_us / 1_000_000
        lines = [
            f"Codec: {self.codec}",
            f"First picture after {self.first_picture:.2f} s",
            f"{self.pictures} pictures, {self.pictures / played:.1f} a second"
            if played
            else f"{self.pictures} pictures",
            f"{self.picture_bytes * 8 / 1000 / played:.0f} kbit/s"
            if played
            else f"{self.picture_bytes} bytes",
        ]
        if len(self.keys) > 1:
            gaps = [(b - a) / 1_000_000 for a, b in itertools.pairwise(self.keys)]
            lines.append(f"{len(self.keys)} key pictures, every {sum(gaps) / len(gaps):.2f} s")
        else:
            lines.append(f"{len(self.keys)} key picture")
        lines.append(f"{self.sound} chunks of sound" + (f" ({self.sound_codec})" if self.sound_codec else ""))
        return lines


if __name__ == "__main__":
    sys.exit(main())
