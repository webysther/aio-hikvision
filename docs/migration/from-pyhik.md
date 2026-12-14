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
| `get_video_encryption()` | `await hik.video_encryption()`: True, False, or None when the device has no such setting. It asks `/ISAPI/Streaming/encryption` first, then pyHik's `/ISAPI/Security/videoEncryption`. |
| Picture settings, privacy mask and PTZ | `await camera.image()`, `await camera.set_image(setting, value)`, `await camera.privacy_mask()`, `await camera.set_privacy_mask(on=True)`, `await camera.presets()`, `goto()`, `move()` and `stop()`. |
| Recording search and download | `await camera.recorded_days(year, month)`, `await camera.recordings(start, end)`, and `camera.download(recording)`. |
| pyHik errors, `None` returns and `auth_failed` | `HikvisionError` and typed faults such as `BadCredentials`, `LockedOut`, `Forbidden`, `Unreachable`, `Unsupported`, `DeviceRejected`, `InsecureAuth` and `NotIsapi`. |
| Diagnostics assembled by the integration | `await hik.report()`, an anonymized `CapabilityReport`. |

The RTSP address follows the port reported by the device rather than assuming
554. There is no automatic retry policy around authentication: the link obtains
the device's challenge and stops before a bad password consumes its login
allowance.

## Before and after: the pyHik README examples

The two "Before" snippets below are abridged from the
[pyHik 0.5.0 README](https://github.com/mezz64/pyHik/blob/e0ebc24/README.md).
They keep its public API calls but replace its address and account placeholders.
pyHik is MIT-licensed. Each "After" has the same purpose, but starts at level 3
and removes setup and cleanup that aiohikvision owns.

### Event streaming

**Before — pyHik README.** The application creates a blocking camera, registers
a callback, starts a thread, then must explicitly disconnect it.

```python
import pyhik.hikvision as hikvision

camera = hikvision.HikCamera("<device-url>", port=80, usr="<username>", pwd="<password>")
camera.add_update_callback(lambda message: print("Update:", message), camera.get_id)
camera.start_stream()
print(camera.get_name, camera.current_event_states)
camera.disconnect()
```

**After — aiohikvision.** `hik` is the value from the `async with
aiohikvision.connect(...)` shown in the table above. That context manager closes
the connection, and `watch()` runs the monitor for the loop. No thread,
callback key or separate stale-event timer is needed.

```python
async def stream_events(hik):
    print(hik.id, hik.name)
    if monitor := hik.events:
        async for source, state in monitor.watch():
            print(source, state.active)
```

For entities that need to share one monitor task, start `monitor.run()` once;
each entity uses `monitor.subscribe(callback, source)` and
`monitor.state(source)`. An event that stops posting becomes inactive after
five seconds. `EventSource.type` is the raw lower-case ISAPI type, not pyHik's
display label; preserve an existing label map if it forms part of entity IDs.

### Device information, snapshot and RTSP

**Before — pyHik README.** A separate synchronous client exposes information,
capabilities, a snapshot and an RTSP URL as four distinct calls.

```python
from pyhik.isapi import ISAPIClient

with ISAPIClient("<device-host>", port=80, username="<username>", password="<password>") as client:
    print(client.get_device_name(), client.get_firmware_version())
    print(client.get_capabilities())
    snapshot = client.get_snapshot(channel=1)
    rtsp_url = client.get_rtsp_url(channel=1)
```

**After — aiohikvision.** `connect()` reads the identity, capabilities and
camera list once. The camera supplies the picture and URL, and its default is
the main stream.

```python
async def read_camera(hik):
    camera = hik.camera
    if camera is not None:
        print(hik.name, hik.firmware, hik.supports)
        snapshot = await camera.snapshot()
        rtsp_url = await camera.stream_url(credentials=False)
```

`credentials=False` makes the RTSP address safe to log. Use `hik.cameras` for
every recorder channel rather than reconstructing a channel inventory. The
camera's `name` is what the device gives the channel. A separate enabled flag
for a channel is **Not in 0.2.0**.

### Image settings

**Before — pyHik README.** The README first makes a dictionary because a
consumer must retain and look up each discovered setting itself.

```python
settings = {setting.path: setting for setting in client.get_image_settings()}
brightness = settings["Color/brightnessLevel"].value
```

**After — aiohikvision.** The camera returns typed settings directly; each
setting describes its current value and accepted range or options.

```python
async def read_image(camera):
    settings = await camera.image()
    return next(setting for setting in settings if str(setting) == "Color/brightnessLevel")
```

`await camera.set_image(brightness, value)` writes one setting and preserves
the rest of the device document. Configuring a motion region directly is
**Not in 0.2.0**; `await camera.switch(Detection.MOTION, on=True)` only changes
whether the existing detection runs.

### Other level-3 operations

The remaining pyHik helpers likewise do not require a consumer to parse or
rebuild XML: `await camera.detections()`, `await camera.switch()`, `hik.ports`,
`await hik.io_states()`, `await hik.set_output()`, `await hik.disks()`,
`camera.recorded_days()`, `camera.recordings()` and `camera.download()`.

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
