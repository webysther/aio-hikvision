# Migrating from hikaxpro to aiohikvision

For maintainers of Home Assistant integrations and scripts that control an AX PRO
alarm panel with [hikaxpro](https://github.com/petrleocompel/hikaxpro) 2.3.1 (or
[the library it was forked from](https://github.com/gunkutzeybek/hikaxpro)).
hikaxpro is MIT-licensed.

hikaxpro is synchronous and returns the panel's JSON. aiohikvision is asynchronous
and returns typed values: `hik.alarm_panel` reads the panel's partitions, zones and
peripherals, and arms, disarms and bypasses.

> [!NOTE]
> The alarm panel is newer than aiohikvision 0.2.11: it comes with the next release.
> It was compared with hikaxpro on a fake panel, not tried on a real AX PRO yet. Try
> it on yours before you depend on it, and if something is missing, send the output
> of `python -m aiohikvision report <address>`: it only reads, and it is anonymized.

## Install and connect

```sh
pip install "aiohikvision[isapi]"
```

**Before.** `connect()` returns False when the panel refuses the account.

```python
from hikaxpro import HikAxPro

panel = HikAxPro("<panel-host>", "<username>", "<password>")
if not panel.connect():
    raise SystemExit("not logged in")
```

**After.** The connection is a context manager; a refused account raises.

```python
import asyncio
import os

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["PANEL_HOST"],
        os.environ["PANEL_USERNAME"],
        os.environ["PANEL_PASSWORD"],
        session_login=True,
    ) as hik:
        panel = hik.alarm_panel
        if panel is None:
            raise SystemExit(f"{hik.model} is not an alarm panel")
        for partition in await panel.partitions():
            print(partition.id, partition.name, partition.arming)


asyncio.run(main())
```

- `session_login=True` logs in as hikaxpro does, as the panel's web page: a hashed
  answer to a challenge, then a cookie. Without it, the library takes HTTP digest
  when the panel offers it, and the web login only when it offers nothing safe.
- The session renews itself: an expired cookie is replaced once, as hikaxpro does on
  a 401.
- The port is an argument of its own, `port=`, not part of the host. HTTPS is
  `https=True`, with `ssl_context=` for the panel's own certificate; hikaxpro has only
  HTTP.
- In Home Assistant, pass its session: `session=async_get_clientsession(hass)`.

## Arm and disarm

**Before.**

```python
panel.arm_away()
panel.arm_home(1)
panel.disarm(1, "<code>")
```

**After.** "Home" is `arm_stay()`, the panel's own word. A subsystem is a
*partition*: give its number, or none for all of them.

```python
async def night(hik, code: str) -> None:
    panel = hik.alarm_panel
    await panel.arm_away()
    await panel.arm_stay(1)
    await panel.disarm(1, code=code)
```

Nothing is returned: a command the panel refuses raises. Leave `code` out for a panel
that asks for none.

## Read the panel

**Before.** The caller walks the JSON.

```python
for entry in panel.subsystem_status()["SubSysList"]:
    subsystem = entry["SubSys"]
    print(subsystem["id"], subsystem["arming"], subsystem["alarm"])
for entry in panel.zone_status()["ZoneList"]:
    print(entry["Zone"]["name"], entry["Zone"]["status"])
```

**After.** `status()` reads everything in one request; a part alone is `partitions()`,
`zones()`, `peripherals()`, `batteries()` or `links()`.

```python
from aiohikvision.models.alarm_panel import Arming, PeripheralKind, Presence


async def show(hik) -> None:
    status = await hik.alarm_panel.status()
    for partition in status.partitions:
        armed = partition.arming in (Arming.STAY, Arming.AWAY)
        print(partition.name, "armed" if armed else partition.arming, partition.alarm)
    for zone in status.zones:
        triggered = zone.presence is Presence.TRIGGERED
        print(zone.name, zone.detector, triggered, zone.bypassed, zone.battery)
    for siren in status.peripherals_of(PeripheralKind.SIREN):
        print(siren.name, siren.presence, siren.tampered)
    print("Mains power:", status.mains, "Batteries:", status.batteries)
```

A field the panel leaves out is None, and a value the library does not know is
`OTHER`, so a new firmware does not break a reader. Panels write flags and numbers
loosely (`"true"`, `"3"`): the library reads both.

| The panel's JSON | aiohikvision |
|---|---|
| `SubSys.arming`: `disarm`, `stay`, `away`, `arming` | `partition.arming`: `Arming.DISARMED`, `STAY`, `AWAY`, `ARMING` |
| `SubSys.alarm`, `enabled` | `partition.alarm`, `partition.enabled` |
| `Zone.status`: `notRelated`, `online`, `offline`, `trigger`, `breakDown`, `heartbeatAbnormal` | `zone.presence`: `Presence.NOT_LINKED`, `ONLINE`, `OFFLINE`, `TRIGGERED`, `FAULT`, `HEARTBEAT_LOST` |
| `Zone.tamperEvident`, `bypassed`, `shielded` | `zone.tampered`, `zone.bypassed`, `zone.shielded` |
| `Zone.charge`, `chargeValue`, `signal`, `temperature` | `zone.battery` (`low`, `percent`), `zone.signal`, `zone.temperature` |
| `Zone.detectorType`, `zoneType`, `model` | `zone.detector`, `zone.zone_type`, `zone.model`, as the panel writes them |

## Bypass a zone

```python
async def leave_open(hik, zone: int) -> None:
    await hik.alarm_panel.bypass(zone)
    # … and watch it again
    await hik.alarm_panel.end_bypass(zone)
```

`hik.alarm_panel.clear_alarm(1)` clears the alarms of a partition, which hikaxpro has
no method for.

## Errors

Every error is an `aiohikvision.HikvisionError`.

| hikaxpro | aiohikvision |
|---|---|
| `connect()` returns False | `BadCredentials` (with `retries_left`), or `LockedOut` (with `retry_after`) |
| `UnexpectedResponseCodeError` | `Forbidden`, `Unsupported` or `DeviceRejected`, which has the HTTP `status` and the panel's `sub_status` |
| `IncorrectResponseContentError` | `NotIsapi` |
| `requests` errors, and a request without a timeout | `Unreachable`, after 10 seconds to connect and 15 to read |

Do not retry a refused account in a loop: failed logins count toward the panel's lock.

## In Home Assistant

One coordinator reads the whole panel, in one request, for every entity:

```python
import logging
from datetime import timedelta

from aiohikvision import Hikvision, HikvisionError
from aiohikvision.models.alarm_panel import PanelStatus

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

_LOGGER = logging.getLogger(__name__)


class PanelCoordinator(DataUpdateCoordinator[PanelStatus]):
    """Read the panel for its entities."""

    def __init__(self, hass: HomeAssistant, hik: Hikvision) -> None:
        """Read this panel every 10 seconds."""
        super().__init__(hass, _LOGGER, name=hik.name, update_interval=timedelta(seconds=10))
        self.hik = hik

    async def _async_update_data(self) -> PanelStatus:
        """Return the whole state of the panel."""
        if self.hik.alarm_panel is None:
            raise UpdateFailed("not an alarm panel")
        try:
            return await self.hik.alarm_panel.status()
        except HikvisionError as err:
            raise UpdateFailed(str(err)) from err
```

Unique IDs made from the MAC address stay as they are: it is
`hik.device.identity.mac`. For new ones, `hik.id` is the panel's serial.

## Advanced: the requests without a method

hikaxpro names more paths than it has methods for. `hik.device.link` sends any of
them, with the same login:

```python
async def panel_time(hik) -> object:
    return await hik.device.link.read_json("/ISAPI/SecurityCP/Configuration/deviceTime?format=json")
```

`link.call(method, path, body=…, content_type=…)` is hikaxpro's `make_request()`: it
returns the answer as it came (`status`, `text`, `json()`), and raises on a refusal.

## What has no equivalent

- `user_level` and its `X-Userlevel` header: the library does not send it.
- `logout()`: leaving the context manager closes the connection, and the panel ends
  the session by itself.
- `get_interface_mac_address(2)`, the MAC of another network interface: read
  `/ISAPI/System/Network/interfaces` with `hik.device.link.read_xml()`.
- `get_area_arm_status(id)`, one area alone: `partitions()` gives them all in one
  request.

<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->

## Reference: every feature, before and after

The rows come from tests that run the project's own client and aiohikvision against the same fake
device, and compare what they read and write.
They describe the library in the same commit as this page: what the
[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.

### Connection

| Feature | Before | After |
|---|---|---|
| Web session login (`sessionLogin`, SHA-256 challenge, cookie) | `HikAxPro(host, user, password).connect()` | `aiohikvision.connect(host, user, password, session_login=True)` |
| Raw ISAPI request | `panel.make_request(url, "GET")` | `await hik.device.link.call("GET", path)` |

### The device

| Feature | Before | After |
|---|---|---|
| MAC address | `panel.get_interface_mac_address(1)` (from the network interfaces) | `hik.device.identity.mac` (from deviceInfo) |

### Alarm panel (AX PRO)

| Feature | Before | After |
|---|---|---|
| Arm away, arm home, disarm, per subsystem and with a code | `panel.arm_away(1, code)`, `panel.arm_home(1, code)`, `panel.disarm(1, code)` | `await hik.alarm_panel.arm_away(1, code=code)`, `await hik.alarm_panel.arm_stay(1, code=code)`, `await hik.alarm_panel.disarm(1, code=code)`; no number is every subsystem, as in hikaxpro |
| Subsystem and area status | `panel.subsystem_status()` (the JSON) | `await hik.alarm_panel.partitions()` (`partition.arming`: `Arming.DISARMED`, `STAY`, `AWAY`, `ARMING`) |
| Zones: status, bypass, end a bypass | `panel.zone_status()` (the JSON) | `await hik.alarm_panel.zones()` (`zone.presence`, `zone.alarm`, `zone.armed`, `zone.bypassed`, `zone.battery`…) |
|  | `panel.bypass_zone(1)`, `panel.recover_bypass_zone(1)` | `await hik.alarm_panel.bypass(1)`, `await hik.alarm_panel.end_bypass(1)` |
| Panel, sirens, keypads, repeaters, outputs, batteries | `panel.peripherals_status()`, `panel.siren_status()`, `panel.keypad_status()`… (the JSON) | `await hik.alarm_panel.peripherals()` (`peripheral.kind`), or the whole panel at once in `await hik.alarm_panel.status()` |

### What changes when you move

Where the same call does not give the same thing:

- **Web session login (`sessionLogin`, SHA-256 challenge, cookie)**: hikaxpro's `connect()` returns False when the panel refuses the account; the library raises `BadCredentials`, or `LockedOut`.
- **Arm away, arm home, disarm, per subsystem and with a code**: the code is given by name; nothing is returned, where hikaxpro gives the panel's JSON.
- **Subsystem and area status**: the library calls a subsystem a partition.
- **Zones: status, bypass, end a bypass**: to end a bypass the library asks `bypassRecover` first, and hikaxpro's `Recoverbypass` only when the panel says it does not know the first; a refusal raises, where `recover_bypass_zone()` returns False.

<!-- reference: end -->
