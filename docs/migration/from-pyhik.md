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
the rest of the device document. `await camera.switch(Detection.MOTION, on=True)`
only changes whether the existing detection runs; where motion is looked for is
read and changed with `hik.device.areas.motion()` and `change_motion()`, after
0.2.11.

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

<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->

## Reference: every feature, before and after

The rows come from tests that run the project's own client and aiohikvision against the same fake
device, and compare what they read and write. Those without such a test are [listed at the end](#not-compared-by-a-test).
They describe the library in the same commit as this page: what the
[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.

### Connection

| Feature | Before | After |
|---|---|---|
| Digest authentication | `HikCamera(host, port, user, password)` (it tries Basic, then digest); `ISAPIClient(...)` (digest first) | `aiohikvision.connect(host, user, password, port=port)` |
| Basic authentication | `HikCamera(...)`, which tries Basic first | `connect(..., allow_basic_over_http=True)` |
| HTTPS with the device's own certificate | `HikCamera("https://host", port, ..., verify_ssl=...)`, `ISAPIClient(..., ssl=True, verify_ssl=...)` | `connect(..., https=True, ssl_context=context)` |
| Stops before the device locks the account | `HikCamera` sets `auth_failed` and its stream slows down after two refusals | `connect()` raises `BadCredentials` after one refusal, or `LockedOut`, whose `retry_after` says when the device opens again |
| Raw ISAPI request | `client.request_raw("GET", path)` (`.content`) | `await hik.device.link.call("GET", path)` (`.body`), or `read_xml()` to parse it |
| Hikvision's CGI, the paths without `/ISAPI` of older cameras | `HikCamera(host, port, user, password)` | `aiohikvision.connect(host, user, password, port=port)`, as for any camera |

### The device

| Feature | Before | After |
|---|---|---|
| Name, model, serial, firmware | `cam.name`, `cam.device_model`, `cam.serial_number`, `cam.firmware_version` (and `firmware_build`); `client.get_device_name()`… | `hik.name`, `hik.model`, `hik.serial`, `hik.firmware` |
| MAC address | `cam.mac_address` | `hik.device.identity.mac` |
| A stable id for unique IDs | `cam.get_id` (`deviceID` when longer than 10 characters, else a UUID made from the serial and the MAC) | `hik.id` |
| Camera or recorder | `cam.get_type` (`"NVR"` or `"CAM"`), `client.get_device_type()` (the raw `deviceType`) | `hik.kind` (`Kind.RECORDER`, `Kind.CAMERA`, `Kind.DOOR_STATION`…) |
| What the device can do, in short | `client.get_capabilities()` (`num_io_inputs`, `num_io_outputs`, `support_holiday_mode`) | `hik.supports` (`inputs`, `outputs`, `holidays`) |
| Reboot | `client.reboot()` | `await hik.reboot()` |
| An anonymized dump to report a device | `python -m pyhik dump` (`pyhik.dump.dump(client, folder)`) | `await hik.report()`, `python -m aiohikvision report <address>` |

### Cameras and streams

| Feature | Before | After |
|---|---|---|
| The channels of a camera or recorder | `cam.get_channels()` (the channels with events, else 1); `client.get_cameras()` (`.id`), from the list of streams | `hik.cameras` (`.channel`), `await hik.channels()` |
| A recorder's IP cameras: model and serial | `pyhik.dump.parse_proxy_cameras(document)` (channel, model, firmware) | `await hik.channels()`: `channel.source.model`, `serial`, `firmware`, `online` |
| A DVR's analog channels | `pyhik.hikvision.get_video_channels(host, port, user, password)` | `await hik.channels()`, the local ones (`channel.local`) |
| Each channel's streams (main, sub, third, transcoded) | `client.get_streaming_channels()` (`.id`: "101", "102") | `camera.streams` (`stream.id.isapi`), `camera.main`, `camera.sub` |
| Snapshot | `cam.get_snapshot()`, `client.get_snapshot()` | `await hik.camera.snapshot()` |
| Snapshot at a given size | `client.get_snapshot(width=640, height=360)` | `await hik.device.streaming.snapshot(width=640, height=360)` |
| RTSP port given by hand | `ISAPIClient(..., rtsp_port=8554).get_rtsp_url()` | `connect(..., rtsp_port=8554)`, then `await hik.camera.stream_url()` |
| Whether video encryption is on | `cam.get_video_encryption()` | `await hik.video_encryption()` |

### Events

| Feature | Before | After |
|---|---|---|
| The alert stream | `cam.start_stream()`, then `cam.current_event_states` | `async for source, state in hik.events.watch()`, or `hik.events.run()` and `state(source)` |
| JSON alerts | `cam.start_stream()`, as for an XML alert | `hik.events.watch()`, as for an XML alert |
| Alerts posted to a notification host (push) | `cam.process_stream(tree)` with the posted XML parsed | `hik.events.push(body, content_type)` |
| Read the notification host | `client.get_alarm_server_info()` (the first host) | `await hik.device.events.alarm_servers()` (every host) |
| Which events the device notifies | `cam.current_event_states` (friendly names, each with its channels) | `hik.events.sources` (`source.type`, `source.channel`, `source.kind`) |
| Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry | `pyhik.constants.SENSOR_MAP` (type → friendly name) | `source.kind` ("motion"), `source.type` ("vmd") |
| Event types: video mismatch, bad video, attended or unattended baggage, recording failure | `pyhik.constants.SENSOR_MAP` | `source.kind` ("video_mismatch", "bad_video", "attended_baggage", "unattended_baggage", "recording_failure") |
| An event turns off when the device stops posting it | `cam.update_stale()`, run with each packet | nothing to call: `hik.events` turns them off; `hik.events.off_after` changes the 5 seconds |
| A callback when an event changes | `cam.add_update_callback(callback, f"{cam.get_id}.Motion.1")` | `hik.events.subscribe(callback, source)`, which returns the function that stops it |

### Detections

| Feature | Before | After |
|---|---|---|
| Motion detection on and off | `cam.current_motion_detection_state`, `cam.enable_motion_detection()`, `disable_motion_detection()`; `client.set_detection_enabled("motionDetection", on)` | `(await hik.camera.detections())[Detection.MOTION]`, `await hik.camera.switch(Detection.MOTION, on=...)` |
| Line crossing, intrusion, region entrance and exiting, tamper, scene change, video loss | `client.get_detection_enabled(name, channel)`, `set_detection_enabled(name, on, channel)` | `await camera.detections()`, `await camera.switch(detection, on=...)` |

### Inputs and outputs

| Feature | Before | After |
|---|---|---|
| Alarm inputs and relay outputs, those of a recorder's cameras too | `client.get_input_ports()`, `get_output_ports()`, with `proxy=True` for a recorder's cameras | `hik.ports` (`port.kind`, `port.id`, `port.proxy`) |
| Whether each is active | `client.get_io_status()` | `await hik.io_states()` |
| Switch an output | `client.set_output_active("1", on)` | `await hik.set_output(port, on=on)` |
| Arm or disarm an input | `client.get_input_enabled("1")`, `set_input_enabled("1", on)` | `await hik.device.io.armed()`, `await hik.device.io.arm(port, on=...)` |

### Picture

| Feature | Before | After |
|---|---|---|
| Image settings: their ranges, values, and a change, through a recorder too | `client.get_image_settings(1)` (`path`, `value`, `min_value`, `max_value`, `options`), `client.set_image_setting("Color/brightnessLevel", "40")` | `await hik.camera.image()` (`str(setting)`, `value`, `minimum`, `maximum`, `options`), `await hik.camera.set_image(setting, 40)` |
| Conflicting settings resolved (WDR, HLC, BLC, defog), linked selects, per-feature fallback | `client.set_image_setting(path, value)` and `client.set_image_linked_setting(setting, value)` (`result.also_changed`) | `await hik.camera.set_image(setting, value)`, which returns what else changed |

### Recording and storage

| Feature | Before | After |
|---|---|---|
| Disks and NAS: status, capacity, free space | `client.get_storage_devices()` (`capacity`, `free_space`) | `await hik.disks()` (`disk.capacity_mb`, `disk.free_mb`) |
| Holiday mode | `client.get_holidays()`, `client.set_holiday_enabled(id, on)` | `await hik.device.system.holidays()`, `await hik.device.system.set_holiday(id, enabled=...)` |

### What changes when you move

Where the same call does not give the same thing:

- **Basic authentication**: a device that offers only Basic over plain HTTP raises `InsecureAuth` and is sent no password, which would cross the network in clear text, unless `allow_basic_over_http=True`. This is by design.
- **Hikvision's CGI, the paths without `/ISAPI` of older cameras**: pyHik asks for each ISAPI path first, then for the older one; the library decides once, by who the camera is (`hik.device.link.cgi` is then True), and also switches its motion detection. CGI numbers the triggers, and pyHik takes that number for the channel: the motion of a camera with one alarm input, its trigger 2, is on channel 2 there, which the alert stream never names; the library puts it on channel 1.
- **Name, model, serial, firmware**: `str(hik.firmware)` is the version and its build ("V5.7.3 build 220112"), which pyHik keeps apart.
- **A stable id for unique IDs**: the library's id is its own (Identity.stable_id); the unique IDs made from pyHik's live on in Home Assistant core, which migrates them. This is by design.
- **What the device can do, in short**: a count is None where pyHik gives 0, for a device that does not list its ports.
- **What the device can do, in short**: Supports counts a recorder's own ports and reads holidays from its capabilities; pyHik counts every port listed, its cameras' too, and asks the holiday list. This is by design.
- **Snapshot at a given size**: the query names differ: the library asks videoResolutionWidth and videoResolutionHeight, as hikvision_next does, pyHik width and height; which ones devices honour is not measured.
- **Which events the device notifies**: pyHik leaves video loss out (its watchdog) and keeps one entry for the types of one name (tamper); the library lists each.
- **Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry**: pyHik drops `duration` alerts ("Ongoing Events"); the library reads them as the event they carry.
- **Conflicting settings resolved (WDR, HLC, BLC, defog), linked selects, per-feature fallback**: what it returns names the switch of a linked select too, which pyHik leaves out; and the library writes a section's own resource, where pyHik writes the whole document first and a section only when that is refused (the camera ends in the same state).
- **Disks and NAS: status, capacity, free space**: the sizes are in megabytes where pyHik's are in bytes; a device without storage gives no disk, where a door station's refusal makes pyHik raise `ISAPIAuthError`.

### Not compared by a test

These were matched by reading both sides, without running them together:

- **Days with recordings, search, download**: no test yet. aiohikvision: ✅ `camera.recorded_days()`, `recordings()`, `download()`

<!-- reference: end -->
