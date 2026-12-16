"""The system of a device: who it is, what it can do, its clock, and how it is kept."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.xmlview import RawDocument
from aiohikvision.models.maintenance import HardwareSwitch
from aiohikvision.parsers.capabilities import SYSTEM_CAPABILITIES, parse_capabilities
from aiohikvision.parsers.identity import DEVICE_INFO, parse_identity
from aiohikvision.parsers.maintenance import (
    AUTO_RESTART,
    AUTO_RESTART_ROOT,
    FIRMWARE_SERVER,
    FIRMWARE_VERSION,
    HARDWARE,
    HARDWARE_DEFOG,
    HARDWARE_ELEMENTS,
    LANGUAGE,
    LANGUAGE_CAPABILITIES,
    ONLINE_UPGRADE_STATUS,
    SERIAL_PORTS,
    TIME_SERVERS,
    TIME_ZONE,
    UPGRADE_STATUS,
    auto_restart_edits,
    auto_restart_of,
    hardware_value,
    local_time_text,
    parse_auto_restart,
    parse_firmware_update,
    parse_hardware,
    parse_language,
    parse_serial_ports,
    parse_time_servers,
    parse_upgrade,
)
from aiohikvision.parsers.system import (
    HOLIDAYS,
    PROTOCOLS,
    PROXY_CHANNELS,
    PROXY_STATUS,
    REBOOT,
    TIME,
    parse_clock,
    parse_holidays,
    parse_protocols,
    parse_proxy_channels,
    parse_proxy_status,
    with_status,
)
from aiohikvision.services._host import point_at
from aiohikvision.services._switch import switch
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch, patch_and_verify, patch_json_and_verify
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from datetime import datetime, time

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.capabilities import Capabilities
    from aiohikvision.models.identity import Identity
    from aiohikvision.models.maintenance import (
        AutoRestart,
        FirmwareUpdate,
        Language,
        SerialPort,
        TimeServer,
        UpgradeProgress,
    )
    from aiohikvision.models.system import Clock, Holiday, Protocol, ProxyChannel

CLOCK_TOLERANCE: Final = timedelta(minutes=1)
"""How far from the time written a clock may read back: it ran on while it was read."""
_WEEKDAYS: Final = range(1, 8)
"""The days of a week, as ``date.isoweekday`` numbers them."""


class System:
    """The system of a device, which every ISAPI device has."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def identity(self) -> Identity:
        """Return who the device is; an answer without device information is no ISAPI device."""
        return parse_identity(await self.link.read_xml(DEVICE_INFO, needed=True))

    async def capabilities(self) -> Capabilities:
        """Return what the device says it can do; a device that does not say has UNKNOWN domains."""
        return parse_capabilities(await self.link.read_xml(SYSTEM_CAPABILITIES, optional=True, needed=True))

    async def protocols(self) -> tuple[Protocol, ...]:
        """Return the protocols the device is reached by, with their ports."""
        return parse_protocols(await self.link.read_xml(PROTOCOLS, optional=True))

    async def proxy_channels(self) -> tuple[ProxyChannel, ...]:
        """Return the cameras a recorder reaches through its input proxy channels.

        With their status read too: whether each is online, and the channel that streams it.
        """
        channels = parse_proxy_channels(await self.link.read_xml(PROXY_CHANNELS, optional=True))
        if not channels:
            return ()
        return with_status(
            channels, parse_proxy_status(await self.link.read_xml(PROXY_STATUS, optional=True))
        )

    async def clock(self) -> Clock | None:
        """Return the time the device keeps, and how it is set; None when it does not say."""
        return parse_clock(await self.link.read_xml(TIME, optional=True))

    @untried
    async def set_clock(self, moment: datetime) -> None:
        """Set the device's clock by hand: it stops following its time servers.

        ``moment`` is the time now, with its time zone. It is written in the device's own offset
        from UTC, which stays as it is; for a device that does not tell its offset, give
        ``moment`` in the device's time zone. :meth:`follow_time_servers` undoes it.
        """
        if moment.tzinfo is None:
            msg = "the time of a clock needs its time zone"
            raise ValueError(msg)
        raw = RawDocument(await self.link.read_text(TIME) or "")
        text = local_time_text(moment, raw.get("localTime"))
        if not raw.set("timeMode", "manual"):
            msg = f"{TIME} has no element timeMode"
            raise Unsupported(msg)
        if not raw.set("localTime", text):
            raw.insert_after("timeMode", "localTime", text)
        await self.link.write_xml(TIME, raw.text)
        kept = parse_clock(await self.link.read_xml(TIME))
        if kept is None or kept.mode != "manual":
            msg = "timeMode did not stick"
            raise VerifyMismatch(msg, 200, "verify", element="timeMode")
        ahead = kept.ahead_of(moment)
        if ahead is not None and abs(ahead) > CLOCK_TOLERANCE:
            msg = "localTime did not stick"
            raise VerifyMismatch(msg, 200, "verify", element="localTime")

    @untried
    async def follow_time_servers(self) -> None:
        """Set the device's clock by its time servers (:meth:`time_servers`), as ``ntp`` in its mode."""
        await patch_and_verify(self.link, TIME, {"timeMode": "NTP"})

    @untried
    async def set_time_zone(self, time_zone: str) -> None:
        """Set the device's time zone, written as it writes it (:attr:`Clock.time_zone`).

        That is a POSIX time zone with the hours west of UTC counted positive, and the summer time
        after ``DST``: ``CST-1:00:00DST01:00:00,M3.5.0/02:00:00,M10.5.0/02:00:00`` is central
        Europe, ``CST5:00:00`` New York without summer time. A clock set by hand may keep its
        hands: check :meth:`clock`, and :meth:`set_clock` after.
        """
        await patch_and_verify(self.link, TIME_ZONE, {"timeZone": time_zone}, fallback_path=TIME)

    async def time_servers(self) -> tuple[TimeServer, ...]:
        """Return the time servers the device can set its clock by, whether or not it follows them."""
        servers = parse_time_servers(await self.link.read_xml(TIME_SERVERS, optional=True))
        # A device may answer for one server and not for the list
        return servers or parse_time_servers(await self.link.read_xml(f"{TIME_SERVERS}/1", optional=True))

    @untried
    async def set_time_server(
        self,
        host: str | None = None,
        *,
        port: int | None = None,
        interval_minutes: int | None = None,
        server: int = 1,
    ) -> None:
        """Change a time server: its host name or IP address, its port, how often it is asked.

        What is None stays as it is. The device follows it when its clock is set by time servers
        (:meth:`follow_time_servers`).
        """
        others = {} if interval_minutes is None else {"synchronizeInterval": str(interval_minutes)}
        if host is None and port is None and not others:
            msg = "nothing to change"
            raise ValueError(msg)
        await point_at(self.link, f"{TIME_SERVERS}/{server}", host, port, others)

    @not_yet("POST", "/ISAPI/System/time/ntpServers/test")
    async def test_time_server(self, address: str) -> None:
        """Not implemented yet: have the device try a time server."""

    async def holidays(self) -> tuple[Holiday, ...]:
        """Return the holidays of the device's schedules; none when it has no holidays."""
        return parse_holidays(await self.link.read_xml(HOLIDAYS, optional=True))

    async def set_holiday(self, holiday: int, *, enabled: bool) -> None:
        """Enable or disable a holiday of the schedules (the recordings follow its plan)."""
        await switch(self.link, HOLIDAYS, on=enabled, element="holiday", number=holiday)

    async def reboot(self) -> None:
        """Restart the device: it is unreachable for a minute or two."""
        await self.link.write_xml(REBOOT, "")

    @not_yet("PUT", "/ISAPI/System/shutdown")
    async def shut_down(self) -> None:
        """Not implemented yet: switch the device off: only a hand at it starts it again."""

    async def auto_restart(self) -> AutoRestart | None:
        """Return the weekly restart the device does by itself; None when it has none to set."""
        document = await self.link.read_json(AUTO_RESTART, optional=True)
        return parse_auto_restart(auto_restart_of(document))

    @untried
    async def set_auto_restart(
        self, *, enabled: bool | None = None, weekday: int | None = None, at: time | None = None
    ) -> None:
        """Change the weekly restart: whether it is done, the day and the time on the device's clock.

        ``weekday`` is 1 (Monday) to 7 (Sunday), as ``date.isoweekday`` says it. What is None
        stays as it is.
        """
        if enabled is None and weekday is None and at is None:
            msg = "nothing to change"
            raise ValueError(msg)
        if weekday is not None and weekday not in _WEEKDAYS:
            msg = f"{weekday} is no day of the week: 1 is Monday, 7 is Sunday"
            raise ValueError(msg)
        body = auto_restart_of(await self.link.read_json(AUTO_RESTART))
        edits = auto_restart_edits(body, enabled=enabled, weekday=weekday, at=at)
        await patch_json_and_verify(self.link, AUTO_RESTART, AUTO_RESTART_ROOT, edits)

    async def hardware(self) -> dict[HardwareSwitch, bool]:
        """Return whether each switch of the hardware is on: only those the device has."""
        found = parse_hardware(await self.link.read_xml(HARDWARE, optional=True))
        if HardwareSwitch.DEFOG not in found:
            alone = await self.link.read_xml(HARDWARE_DEFOG, optional=True)
            on = alone.flag("enabled") if alone is not None else None
            if on is not None:
                found[HardwareSwitch.DEFOG] = on
        return found

    @untried
    async def switch_hardware(self, part: HardwareSwitch, *, on: bool) -> None:
        """Switch a part of the hardware on or off; ``Unsupported`` when the device lacks it."""
        edits = {HARDWARE_ELEMENTS[part]: hardware_value(part, on=on)}
        try:
            await patch_and_verify(self.link, HARDWARE, edits)
        except Unsupported:
            if part is not HardwareSwitch.DEFOG:
                raise
            await switch(self.link, HARDWARE_DEFOG, on=on)

    async def firmware_update(self) -> FirmwareUpdate | None:
        """Return whether a newer firmware is offered, and its version; None when it cannot tell.

        The device asks its maker's server, so it needs the internet. Nothing is downloaded.
        """
        version, server = await asyncio.gather(
            self.link.read_xml(FIRMWARE_VERSION, optional=True),
            self.link.read_xml(FIRMWARE_SERVER, optional=True),
        )
        return parse_firmware_update(version, server)

    async def upgrade_progress(self) -> UpgradeProgress | None:
        """Return how far an upgrade of the firmware is; None when the device does not say.

        The library never starts one: this follows one begun on the device's web page or app.
        """
        status, online = await asyncio.gather(
            self.link.read_xml(UPGRADE_STATUS, optional=True),
            self.link.read_xml(ONLINE_UPGRADE_STATUS, optional=True),
        )
        return parse_upgrade(status, online)

    async def serial_ports(self) -> tuple[SerialPort, ...]:
        """Return the serial ports (RS-232, RS-485) and how each is set; none when it has none."""
        return parse_serial_ports(await self.link.read_xml(SERIAL_PORTS, optional=True))

    async def language(self) -> Language | None:
        """Return the language the device speaks and shows, and those it offers; None without one."""
        document, capabilities = await asyncio.gather(
            self.link.read_xml(LANGUAGE, optional=True),
            self.link.read_xml(LANGUAGE_CAPABILITIES, optional=True),
        )
        return parse_language(document, capabilities)

    @untried
    async def set_language(self, language: str) -> None:
        """Change the language, to one of :attr:`Language.options`; the device may restart.

        Refused (``Unsupported``) for a language the device does not offer, and on a device that
        changes its firmware with the language.
        """
        offered = await self.language()
        if offered is None or (offered.options and language not in offered.options):
            msg = f"the device does not offer the language {language}"
            raise Unsupported(msg)
        if offered.changes_firmware:
            msg = "the device changes its firmware with the language"
            raise Unsupported(msg)
        await patch_and_verify(self.link, LANGUAGE, {"language": language})
