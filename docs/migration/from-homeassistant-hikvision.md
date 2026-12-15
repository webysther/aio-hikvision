# Migrating from homeassistant_hikvision to aiohikvision

For maintainers of forks of
[homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) (the
`hikvision_isapi` integration, last changed in July 2021), and of code that borrowed
its ISAPI client. It is MIT-licensed.

The integration listens to a device's alert stream and shows each alert as a binary
sensor. Both sides are asynchronous and use aiohttp, so the move is short: the client,
the XML models, the queue and the recovery timers all go, and `hik.events` takes their
place.

## Install and connect

```sh
pip install "aiohikvision[isapi]"
```

**Before.**

```python
from hikvision_isapi.isapi.client import ISAPIClient


async def setup() -> None:
    async with ISAPIClient("http://<device-host>:80", "<username>", "<password>") as client:
        info = await client.get_device_info()
        print(info.device_name, info.model, info.is_nvr())
```

**After.** The address is in parts: the host, `port=` and `https=True`. Connecting
already reads the device, its channels and its events.

```python
import asyncio
import os

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        print(hik.name, hik.model, hik.kind)


asyncio.run(main())
```

The client sends Basic authentication, whose password anyone on the network can read.
aiohikvision uses digest whenever the device offers it, and needs no setting for it.
For an old camera that knows only Basic over plain HTTP, see
`allow_basic_over_http` in [the reference](#what-changes-when-you-move) below.

A config entry that keeps `base_url` can be read with yarl, which aiohttp brings:

```python
import aiohikvision
from yarl import URL


async def connect(data: dict, session) -> aiohikvision.Hikvision:
    url = URL(data["base_url"])
    return await aiohikvision.connect(
        url.host or "",
        data["username"],
        data["password"],
        session=session,
        port=url.port,
        https=url.scheme == "https",
    )
```

For `ignore_ssl_errors`, pass Home Assistant's session that does not check the
certificate, `async_get_clientsession(hass, verify_ssl=False)`; better, give
`ssl_context=` a context that trusts the device's own.

## Channels

**Before.** A recorder's inputs are asked for; a camera is channel "1".

```python
async def channels(client, info) -> list[str]:
    if info.is_nvr():
        return [channel.input_id for channel in await client.get_available_inputs()]
    return ["1"]
```

**After.** A camera and a recorder answer the same way, and a channel is a number.

```python
async def channels(hik) -> list[int]:
    return [camera.channel for camera in hik.cameras]
```

`await hik.channels()` adds what a recorder knows of each camera: its name
(`channel.name`), whether it is online (`channel.online`), its model and address
(`channel.source`).

## Alerts

**Before.** One task reads the stream into a queue, another takes the alerts out.

```python
import asyncio


async def listen(client) -> None:
    queue = asyncio.Queue()
    reader = asyncio.create_task(client.listen_hikvision_event_stream(queue))
    try:
        while True:
            alert = await queue.get()
            print(alert.type, alert.channel_id, alert.state)
    finally:
        reader.cancel()
```

**After.** `watch()` gives an alert once when it starts and once when it ends, not at
each of the device's posts.

```python
async def listen(hik) -> None:
    if hik.events is None:
        return
    async for source, state in hik.events.watch():
        print(source.type, source.channel, state.active)
```

- `source.type` is the device's type in lower case, the value of `AlertType`
  (`vmd`, `linedetection`). `source.kind` is a name that does not depend on the model
  (`motion`).
- The stream reconnects by itself. `hik.events.connected` says whether it is open, and
  `hik.events.fault` why it dropped.
- `hik.events.sources` lists the alerts the device can send, so a configuration form
  need not offer all 23 types.

## The recovery period

Many devices post "active" while an alert lasts, and never "inactive". The library turns an
event off 5 seconds after its last post. To keep the integration's minute, or an
alert's own time:

```python
from datetime import timedelta

from aiohikvision import EventSource


def keep_periods(hik) -> None:
    hik.events.off_after = {
        "motion": timedelta(minutes=1),
        EventSource("linedetection", 2): timedelta(seconds=20),
    }
```

A single `timedelta` sets them all. Automations may notice the change: the
integration's own check compares the period the wrong way round, so it turns an alert
off at its next 20-second check, whatever the option says.

## In Home Assistant

The binary sensors, whole. The config entry holds the connected device
(`entry.runtime_data = await aiohikvision.connect(…)` in `async_setup_entry` of the
integration).

```python
from aiohikvision import EventMonitor, EventSource, Hikvision, Kind

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry[Hikvision],
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Add a sensor for each event the device sends, and open its alert stream."""
    hik = entry.runtime_data
    if hik.events is None:
        return
    async_add_entities(AlertSensor(entry, hik.events, source) for source in hik.events.sources)
    entry.async_create_background_task(hass, hik.events.run(), "alert stream")


class AlertSensor(BinarySensorEntity):
    """An alert of a device, on while it lasts."""

    _attr_should_poll = False

    def __init__(
        self, entry: ConfigEntry[Hikvision], events: EventMonitor, source: EventSource
    ) -> None:
        """Show this event, under the unique ID it had."""
        self._events = events
        self._source = source
        recorder = entry.runtime_data.kind is Kind.RECORDER
        channel = f"cam{source.channel:02}" if recorder else None
        title = entry.title.strip().replace(" ", "_").replace("-", "_").lower()
        self._attr_unique_id = "_".join(filter(None, (title, channel, source.type)))
        self._attr_name = " ".join(filter(None, (entry.title, channel, source.kind)))
        if source.kind == "motion":
            self._attr_device_class = BinarySensorDeviceClass.MOTION

    async def async_added_to_hass(self) -> None:
        """Follow the event, and whether the stream is open."""
        self.async_on_remove(self._events.subscribe(self.async_write_ha_state, self._source))

    @property
    def available(self) -> bool:
        """Return whether the alert stream is open."""
        return self._events.connected

    @property
    def is_on(self) -> bool:
        """Return whether the alert lasts."""
        return self._events.state(self._source).active
```

Unique IDs are made of the entry's title, the channel of a recorder (`cam01`) and the
alert type, so the sensor above keeps them. They change when the entry is renamed: for a
new installation, make them from `hik.id`, the device's serial.

`state.changed` is when the event last turned on or off, which replaces the
`last_triggered` attribute.

## Errors

The client raises aiohttp's errors, and logs those of the stream.

| When | aiohikvision raises |
|---|---|
| The account is refused | `BadCredentials`, or `LockedOut` when the device locked it |
| The account lacks a privilege | `Forbidden` |
| No connection, or no answer in time | `Unreachable`; `ConfigEntryNotReady` in Home Assistant |
| The address is not a Hikvision device | `NotIsapi` |

All are `aiohikvision.HikvisionError`. A stream refused for its account ends
`hik.events.run()`, with the fault in `hik.events.fault`; nothing retries a wrong
password until the device locks the account.

## Advanced: the alert as the device sent it

An event's state has no channel name, description nor region. The frames of the stream
have them, at level 2:

```python
async def frames(hik) -> None:
    feed = hik.device.events.feed(
        lambda frame: print(frame.raw_type, frame.channel_name, frame.description, frame.region_id),
        lambda connected, fault: print("stream", connected, fault),
    )
    if feed is not None:
        await feed.run()
```

Open one stream per device, this one or `hik.events`: each takes a place on the device.

## What has no equivalent

Every request of the client has one. What stays yours is the integration's own:

- the labels of the alert types (`ALERT_TYPES_MAP`);
- which alerts of which channel the user chose: compare them with `source.type` and
  `source.channel`.

Moving also brings snapshots, stream addresses, the detections' switches, inputs and
outputs, disks and recordings: see
[everything it does](https://github.com/webysther/aio-hikvision#everything-it-does).

<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->

## Reference: every feature, before and after

The rows come from tests that run the project's own client and aiohikvision against the same fake
device, and compare what they read and write. Those without such a test are [listed at the end](#not-compared-by-a-test).
They describe the library in the same commit as this page: what the
[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.

### Connection

| Feature | Before | After |
|---|---|---|
| Asynchronous (asyncio) | `await client.get_device_info()` | `async with aiohikvision.connect(...) as hik` |
| Basic authentication | `ISAPIClient(base_url, user, password)`, Basic always | `connect(..., allow_basic_over_http=True)` |
| HTTPS with the device's own certificate | `ISAPIClient("https://host", ..., ignore_ssl_errors=True)`, which does not check it | `connect(..., https=True, ssl_context=context)`, the context trusting that certificate |

### The device

| Feature | Before | After |
|---|---|---|
| Name, model, serial, firmware | `info.device_name`, `info.model`, `info.serial_number` (`firmwareVersion` is in the parsed document, with no property) | `hik.name`, `hik.model`, `hik.serial`, `hik.firmware` |
| Camera or recorder | `info.is_nvr()` (`deviceType` is `NVR`) | `hik.kind is Kind.RECORDER`, which a DVR is too |

### Cameras and streams

| Feature | Before | After |
|---|---|---|
| The channels of a camera or recorder | `await client.get_available_inputs()` for a recorder (`input_id`), channel "1" for anything else | `hik.cameras` (`camera.channel`) |

### Events

| Feature | Before | After |
|---|---|---|
| The alert stream | `await client.listen_hikvision_event_stream(queue)`, alerts from the queue (`alert.type`, `alert.channel_id`, `alert.state`) | `async for source, state in hik.events.watch()` |
| Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry | `const.AlertType(alert.type)` | `source.kind` ("motion"); `source.type` is the device's type ("vmd"), the value of `AlertType` |
| Event types: video mismatch, bad video, attended or unattended baggage, recording failure | `const.AlertType(alert.type)` | `source.kind` ("video_mismatch", "bad_video", "attended_baggage", "unattended_baggage", "recording_failure") |
| An event turns off when the device stops posting it | the integration's option `default_recovery_period` ("00:01:00"), and the `recovery_period` of each alert (`AlertDef`: an alert type on a channel) | `hik.events.off_after`, a `timedelta` for every event, or a mapping whose keys are an `EventSource(type, channel)` for an alert's own time (a type or a kind for all of them) |
| A callback when an event changes | `async_dispatcher_connect(hass, const.SIGNAL_ALERT_NAME, callback)`, called with the data of every post of every configured alert | `hik.events.subscribe(callback, source)`, called with nothing when that event turns on or off (`hik.events.state(source)` says which) and when the alert stream connects or drops; it returns the function that stops it |

### What changes when you move

Where the same call does not give the same thing:

- **Basic authentication**: a device that offers only Basic over plain HTTP raises `InsecureAuth` and is sent no password, which would cross the network in clear text, unless `allow_basic_over_http=True`. This is by design.
- **The channels of a camera or recorder**: a channel is a number (1), where corvis's is a text ("1").
- **An event turns off when the device stops posting it**: the library's default is 5 seconds, corvis's a minute.

### Not compared by a test

These were matched by reading both sides, without running them together:

- **A callback when an event changes**: corvis's callbacks are Home Assistant's dispatcher (binary_sensor.py), not loaded by the harness.

<!-- reference: end -->
