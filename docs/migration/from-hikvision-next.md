# Migrating hikvision_next to aiohikvision

This guide maps the ISAPI client of
[hikvision_next](https://github.com/maciej-or/hikvision_next) to aiohikvision
0.2.0. Its repository has no license file, so this document names its methods
and describes the migration without reproducing its source.

aiohikvision has three levels. Begin at level 3:
`aiohikvision.connect()` returns `Hikvision`, whose attributes and verbs cover
an integration's normal work. Use `hik.device` (level 2) only for a service
that intentionally has no level-3 answer; use `hik.device.link` only for a
new, device-specific ISAPI feature that should first be added to the library.

```sh
pip install "aiohikvision[isapi]"
```

## Method map

| hikvision_next | aiohikvision 0.2.0 |
|---|---|
| `ISAPIClient(host, username, password, verify_ssl, rtsp_port_forced, session)` | `aiohikvision.connect(host, username, password, session=, port=, https=, ssl_context=, trusted=)`. The session is aiohttp, not httpx. The host and HTTP port are separate. A forced RTSP port is `connect(rtsp_port=)` (after 0.2.11). |
| `get_device_info()` | `hik.name`, `model`, `serial`, `firmware` and `id`; the rest is `hik.device.identity`. |
| `get_hardware_info()` and capability flags | `hik.kind`, `hik.supports`, `hik.cameras`, `hik.events` and `hik.ports`; full capabilities stay at `hik.device.capabilities`. |
| `device_info.is_nvr` | `hik.kind is Kind.RECORDER`, based on the device type and capabilities rather than an input count. |
| `get_cameras()` and `get_camera_streams()` | `hik.cameras`; each `Camera` has `channel`, `name`, `streams`, `main` and `sub`. |
| `get_camera_by_id()` and `get_camera_by_serial_no()` | Select from `hik.cameras` by `camera.channel`. Lookup of an attached camera by its own serial is **Not in 0.2.0**. |
| `get_protocols()` | `await hik.device.system.protocols()` returns `Protocol` values. |
| `get_supported_events()` and event parsing | `hik.events.sources` and `EventMonitor`; its events are `EventSource` and their state is `EventState`. |
| `get_event_enabled_state()` and `set_event_enabled_state()` | `await camera.detections()` and `await camera.switch(detection, on=)`. |
| `get_event_switch_mutex()` | `await camera.exclusions(detection)` (after 0.2.11) returns `DetectionExclusion` values. `camera.switch(detection, on=True)` asks first and raises `DetectionExcluded`, which names them, as `ISAPISetEventStateMutexError` did. |
| `get_io_port_status()` and `set_output_port_state()` | `hik.ports`, `await hik.io_states()` and `await hik.set_output(port, on=)`. |
| Holiday methods | `await hik.device.system.holidays()` and `await hik.device.system.set_holiday(id, enabled=)`. |
| Alarm-server methods | `await hik.device.events.alarm_servers()` and `await hik.device.events.set_alarm_server(server)`. |
| `reboot()` | `await hik.reboot()`. |
| Storage methods | `await hik.disks()`. |
| `get_camera_image()` | `await camera.snapshot()`; for an explicit stream or size use `await hik.device.streaming.snapshot(stream, width=, height=)`. |
| `get_stream_source()` | `await camera.stream_url()`; pass `credentials=False` before logging it. |
| Recording search and download | `camera.recorded_days()`, `camera.recordings()` and `camera.download()`. |
| Raw `request()` and `request_bytes()` | `hik.device.link`: `read_xml`, `read_json`, `read_text`, `read_bytes`, `write_xml` and `call`. This is level 1, not the normal migration target. |
| Authentication detection and HTTP faults | Handled by the link. Catch `HikvisionError` and its typed subclasses, including `BadCredentials`, `LockedOut`, `Forbidden`, `Unreachable`, `Unsupported` and `DeviceRejected`. |

## Before and after

### Connecting and reading cameras

**Before.** `HikvisionDevice` holds an httpx client, calls the ISAPI client's
device-information and hardware methods, then separately discovers cameras and
their streams.

**After.** Pass the application's aiohttp session to `connect()`. Its result
already contains identity, capabilities, camera channels and their streams.

```python
import os

import aiohikvision


async def setup(session: object) -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"],
        os.environ["DEVICE_USERNAME"],
        os.environ["DEVICE_PASSWORD"],
        session=session,
    ) as hik:
        print(hik.id, hik.kind, hik.supports)
        for camera in hik.cameras:
            print(camera.channel, camera.name, camera.main, camera.sub)
```

`session` is an `aiohttp.ClientSession` in an application. It is left open by
aiohikvision when supplied by the caller. `hik.id` is the stable serial for
identifiers; the raw `deviceID`, MAC and hardware are in
`hik.device.identity`.

### Snapshots, RTSP and live video

**Before.** The client builds an RTSP URL, applies an optional forced port and
requests a still image, falling back to another recorder path when necessary.

**After.** A camera resolves the documented stream itself. Recorder camera
snapshots use the recorder's relay when the channel needs it.

```python
from aiohikvision import Hikvision, StreamKind


async def picture_and_stream(hik: Hikvision) -> tuple[bytes, str] | None:
    camera = hik.camera
    if camera is None:
        return None
    picture = await camera.snapshot(StreamKind.MAIN)
    address = await camera.stream_url(StreamKind.SUB, credentials=False)
    return picture, address
```

`camera.live()` is available with the `[rtsp]` extra when a consumer needs the
encoded pictures for a WebCodecs player. It is not necessary to reconstruct an
RTSP URL to use live video. A device behind port forwarding takes its RTSP port
from `connect(rtsp_port=)` (after 0.2.11) instead of the one it reports.

### Events, detections and outputs

**Before.** hikvision_next finds event paths, parses notifications, owns state
and asks the client to switch a detection or output.

**After.** The event monitor owns the alert stream and state; `Camera` and
`Hikvision` own the high-level write operations.

```python
import asyncio

from aiohikvision import Detection, EventSource, Hikvision, PortKind


async def monitor_and_operate(hik: Hikvision) -> None:
    monitor = hik.events
    camera = hik.camera
    if monitor is None or camera is None:
        return

    source = EventSource("vmd", camera.channel)

    def update() -> None:
        state = monitor.state(source)
        print(source, state.active, state.changed)

    stop_listening = monitor.subscribe(update, source)
    runner = asyncio.create_task(monitor.run())
    try:
        await camera.switch(Detection.MOTION, on=True)
        output = next((port for port in hik.ports if port.kind is PortKind.OUTPUT), None)
        if output is not None:
            await hik.set_output(output, on=True)
    finally:
        stop_listening()
        runner.cancel()
```

Use `async for source, state in monitor.watch()` when no subscriptions are
needed. `EventMonitor` turns a source off after five seconds without a new
active notification, because many devices do not send an inactive one.

### Settings, storage, recordings and device administration

**Before.** The client exposes independent methods for storage, recording
searches, image settings, PTZ, holidays, HTTP notification servers and reboot.

**After.** The object that owns the concept exposes the operation.

```python
from datetime import UTC, datetime, timedelta

from aiohikvision import AlarmServer, Hikvision


async def administer(hik: Hikvision) -> None:
    camera = hik.camera
    events = hik.device.events
    if camera is None or events is None:
        return

    now = datetime.now(UTC)
    print(await hik.disks())
    print(await camera.recorded_days(now.year, now.month))
    print(await camera.recordings(now - timedelta(hours=1), now))
    print(await camera.image())
    print(await camera.presets())
    print(await hik.device.system.holidays())
    print(await events.alarm_servers())

    server = AlarmServer(1, "<ha-host>", 8123, "/api/hikvision")
    # await events.set_alarm_server(server)
```

The commented line changes the device and is intentionally not part of setup.
`camera.set_image()`, `set_privacy_mask()`, `goto()`, `move()`, `stop()`,
`set_holiday()` and `hik.reboot()` are likewise writes: call them only from an
explicit user action or a documented integration service.

## Boundaries of 0.2.0

Do not port private request helpers just to recreate the former client. The
public model covers normal integration work, preserves device documents around
writes and gives typed errors. Add a library service when a general ISAPI
operation is absent instead of introducing a new consumer-specific parser.

The following have no direct 0.2.0 equivalent:

- lookup of recorder cameras by their attached-device serial;
- a `manufacturer` field in the identity;
- repair of malformed alert XML before it is parsed.

They are **Not in 0.2.0**. They are not compatibility layers to rebuild on top
of `hik.device.link`.
