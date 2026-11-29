# Migrating from pyHik to aiohikvision

For maintainers of Home Assistant's `hikvision` integration and other pyHik
consumers. This guide maps the parts of pyHik that an integration normally uses
to aiohikvision 0.2.0.

aiohikvision is asynchronous. Start with level 3, `aiohikvision.connect()`,
which returns `Hikvision`: its identity, capabilities, cameras, events and
ports are already arranged for an integration. `hik.device` is level 2 and is
only useful where level 3 deliberately exposes no verb.

Install the HTTP API first:

```sh
pip install "aiohikvision[isapi]"
```

For a Home Assistant integration, pass Home Assistant's aiohttp session as
`session=`. `connect()` does GET requests only while it identifies the device
and reads its capabilities.

## What changes

| pyHik | aiohikvision 0.2.0 |
|---|---|
| `HikCamera(host, port, username, password, verify_ssl)` run in an executor | `async with aiohikvision.connect(host, username, password, session=, port=, https=, ssl_context=, trusted=) as hik`. It is asyncio; `session` is an aiohttp session. |
| `get_id()` | `hik.id`, the stable serial used for identifiers. `hik.device.identity.device_id` is the raw device `deviceID` when a consumer specifically needs it. |
| `get_name()` | `hik.name`; it falls back to the model when the device gives no name. |
| `get_type()` | `hik.kind`: `Kind.CAMERA`, `RECORDER`, `DOOR_STATION` or `OTHER`. The raw value remains `hik.device.identity.device_type`. |
| `get_video_channels()` | `hik.cameras`, one `Camera` per channel. A camera has `channel`, `name`, `streams`, `main` and `sub`. |
| `get_snapshot(channel)` | `await camera.snapshot()`, or `await camera.snapshot(StreamKind.SUB)`. It returns JPEG bytes and raises `DeviceRejected` when the device does not return a JPEG. |
| `get_stream_url(channel, stream_type)` | `await camera.stream_url()` or `await camera.stream_url(StreamKind.SUB)`. `credentials=False` omits the account for safe logging. |
| `get_event_triggers()` and the alert thread | `hik.events`: an `EventMonitor` with its `sources`, `state()`, `subscribe()`, `run()` and `watch()`. It is `None` when the device has no event service. |
| `current_event_states`, `update_stale()` and update callbacks | `EventMonitor.state(source)` returns an `EventState`; `subscribe(callback, source)` returns an unsubscribe function. Events that stop posting turn off after five seconds. |
| Event labels from `SENSOR_MAP` | `EventSource(type, channel)` keeps the device event type and channel. Keep a consumer's existing labels when they are part of its entity unique IDs. |
| Detection documents and switches | `await camera.detections()` and `await camera.switch(Detection.MOTION, on=True)`. |
| Alarm inputs and relay outputs | `hik.ports`, `await hik.io_states()` and `await hik.set_output(port, on=True)`. Ports include a recorder's proxied camera ports. |
| Storage and reboot | `await hik.disks()` and `await hik.reboot()`. |
| Picture settings, privacy mask and PTZ | `await camera.image()`, `await camera.set_image(setting, value)`, `await camera.privacy_mask()`, `await camera.set_privacy_mask(on=True)`, `await camera.presets()`, `goto()`, `move()` and `stop()`. |
| Recording search and download | `await camera.recorded_days(year, month)`, `await camera.recordings(start, end)`, and `camera.download(recording)`. |
| pyHik errors, `None` returns and `auth_failed` | `HikvisionError` and typed faults such as `BadCredentials`, `LockedOut`, `Forbidden`, `Unreachable`, `Unsupported`, `DeviceRejected`, `InsecureAuth` and `NotIsapi`. |
| Diagnostics assembled by the integration | `await hik.report()`, an anonymized `CapabilityReport`. |

The RTSP address follows the port reported by the device rather than assuming
554. There is no automatic retry policy around authentication: the link obtains
the device's challenge and stops before a bad password consumes its login
allowance.

## Before and after

### Connecting and keeping stable identifiers

**Before.** A pyHik integration constructs a blocking camera object, calls its
setup methods in an executor, and uses the result of `get_id()` as its config
entry and device identifier.

**After.** Connect once during setup and retain `hik` in the entry runtime.
The serial, `hik.id`, is the stable identifier; do not replace existing
registered unique IDs without an explicit migration.

```python
import os

import aiohikvision
from aiohikvision import HikvisionError


async def connect_device(session: object) -> None:
    try:
        async with aiohikvision.connect(
            os.environ["DEVICE_HOST"],
            os.environ["DEVICE_USERNAME"],
            os.environ["DEVICE_PASSWORD"],
            session=session,  # Home Assistant's aiohttp session
        ) as hik:
            print(hik.id, hik.name, hik.kind)
            print(hik.device.identity.device_id)
    except HikvisionError as err:
        print(type(err).__name__)
```

`session` is deliberately typed as `object` in this short example so it does
not introduce an aiohttp import a pyHik integration did not need. In production
it is an `aiohttp.ClientSession`, normally Home Assistant's shared session.

### Cameras, snapshots and RTSP

**Before.** pyHik asks for video channels, chooses one by number, then asks the
same blocking object for a snapshot or an RTSP URL.

**After.** `connect()` has already read `hik.cameras`. A camera carries its
listed streams, and the verbs need no device or account arguments.

```python
from aiohikvision import Hikvision, StreamKind


async def camera_details(hik: Hikvision) -> None:
    camera = hik.camera
    if camera is None:
        return

    jpeg = await camera.snapshot()
    substream_url = await camera.stream_url(StreamKind.SUB, credentials=False)
    print(camera.channel, camera.name, len(jpeg), substream_url)
```

Use `hik.cameras` rather than rebuilding a recorder's channel inventory. The
camera's `name` is what the device gives the channel. A separate enabled flag
for a channel is **Not in 0.2.0**.

### Events and binary-sensor state

**Before.** pyHik owns an alert-stream thread. The integration routes its
updates, tracks each event's state itself and later marks stale events off.

**After.** Start `EventMonitor.run()` as an entry task. Entities subscribe to
the monitor, then read its current state. The monitor owns the five-second
stale timeout and reconnects the alert stream.

```python
import asyncio

from aiohikvision import EventSource, Hikvision


async def follow_events(hik: Hikvision) -> None:
    monitor = hik.events
    if monitor is None:
        return

    source = EventSource("vmd", 1)

    def changed() -> None:
        state = monitor.state(source)
        print("on" if state.active else "off", state.changed, state.count)

    unsubscribe = monitor.subscribe(changed, source)
    task = asyncio.create_task(monitor.run())
    try:
        await asyncio.Event().wait()
    finally:
        unsubscribe()
        task.cancel()
```

`async for source, state in monitor.watch()` is the compact alternative for a
consumer that only needs a stream of changes. `EventSource.type` is the raw
lower-case ISAPI type, not pyHik's display label; retain the existing label map
where it contributes to already-published entity IDs.

### Detections, I/O and recordings

**Before.** A consumer opens individual XML documents to determine which
detections, inputs and outputs exist, and keeps recorder-search details beside
the integration.

**After.** Level 3 exposes the corresponding device concepts directly.

```python
from datetime import UTC, datetime, timedelta

from aiohikvision import Detection, Hikvision, PortKind


async def operate(hik: Hikvision) -> None:
    camera = hik.camera
    if camera is None:
        return

    detections = await camera.detections()
    if Detection.MOTION in detections:
        await camera.switch(Detection.MOTION, on=True)

    states = await hik.io_states()
    output = next((port for port in hik.ports if port.kind is PortKind.OUTPUT), None)
    if output is not None:
        await hik.set_output(output, on=True)

    now = datetime.now(UTC)
    recordings = await camera.recordings(now - timedelta(hours=1), now)
    print(states, recordings)
```

The high-level detection switch preserves the rest of the device document and
verifies motion switches after writing. Configuring a motion region directly is
**Not in 0.2.0**; the library only preserves the device's existing region while
switching the detection.

## Level 2 and unsupported pyHik conveniences

`hik.device` has the full `Identity`, `Capabilities`, resolved behaviours and
services. Prefer it only when level 3 has no equivalent, for example
`await hik.device.system.protocols()` or `await hik.device.system.holidays()`.
Do not construct a second link to the same device: failed logins count together
toward its lockout.

The following pyHik conveniences have no direct equivalent in 0.2.0:

- A random fallback identifier when `deviceID` is absent. Use the stable serial
  (`hik.id`) and choose the consumer's migration policy if its old identifier
  differed.
- A per-channel enabled value separate from the streams the device lists.
- pyHik's display-label taxonomy. The raw type and channel are `EventSource`;
  presentation belongs to the consumer.

These are **Not in 0.2.0**, rather than compatibility shims. Keep any required
consumer-specific behavior local and do not rebuild pyHik's XML layer on top of
aiohikvision.
