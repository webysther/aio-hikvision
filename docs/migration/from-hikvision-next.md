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

## What has no equivalent

Do not port private request helpers just to recreate the former client. The public model covers
normal integration work, preserves the device's documents around writes and gives typed errors.
Where an ISAPI operation is missing, `hik.device.link` sends it, and a library service is the
place for it in the long run.

- The identity has no `manufacturer` field: write it yourself.
- A recorder's cameras are found by the serial in `channel.source`, from `await hik.channels()`;
  no method looks one up.

<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->

## Reference: every feature, before and after

The rows come from tests that run the project's own client and aiohikvision against the same fake
device, and compare what they read and write. Those without such a test are [listed at the end](#not-compared-by-a-test).
They describe the library in the same commit as this page: what the
[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.

### Connection

| Feature | Before | After |
|---|---|---|
| Asynchronous (asyncio) | `await client.get_hardware_info()` | `async with aiohikvision.connect(...) as hik` |
| Digest authentication | `ISAPIClient("http://host", user, password)` | `connect(host, user, password)` |
| Basic authentication | `ISAPIClient(...)`, which takes Basic whenever it is offered | `connect(..., allow_basic_over_http=True)` |
| HTTPS with the device's own certificate | `ISAPIClient("https://host", ..., verify_ssl=False)`, which does not check it | `connect(..., https=True, ssl_context=context)`, the context trusting that certificate |
| Raw ISAPI request | the action `hikvision_next.isapi_request` (`client.request(method, path, present="xml", data=payload)`) | `await hik.device.link.call(method, path, body=...)` (`.text`) |

### The device

| Feature | Before | After |
|---|---|---|
| Name, model, serial, firmware | `client.device_info` (`name`, `model`, `serial_no`, `firmware`) | `hik.name`, `hik.model`, `hik.serial`, `hik.firmware` |
| MAC address | `client.device_info.mac_address` | `hik.device.identity.mac` |
| A stable id for unique IDs | `client.device_info.serial_no` (the device's identifier; slugified in the unique IDs) | `hik.serial`, the same text, to keep those; `hik.id` for new ones |
| Camera or recorder | `client.device_info.is_nvr` (more than one camera input in its capabilities) | `hik.kind is Kind.RECORDER` |
| What the device can do, in short | `client.capabilities` (`input_ports`, `output_ports`, `support_holiday_mode`) | `hik.supports` (`inputs`, `outputs`, `holidays`) |
| Reboot | `await client.reboot()` | `await hik.reboot()` |
| An anonymized dump to report a device | the diagnostics of its Home Assistant entry | `await hik.report()` |

### Cameras and streams

| Feature | Before | After |
|---|---|---|
| The channels of a camera or recorder | `client.cameras` (`.id`) | `hik.cameras` (`.channel`) for a camera's own, `await hik.channels()` for a recorder's |
| A recorder's IP cameras: model and serial | `client.cameras` (`name`, `model`, `serial_no`, `firmware`, `ip_addr`) | `await hik.device.system.proxy_channels()`, or `channel.source` of `await hik.channels()` (`name`, `model`, `serial`, `firmware`, `address`) |
| A DVR's analog channels | the `AnalogCamera` of `client.cameras` | the local ones of `await hik.channels()` (`channel.local`) |
| Each channel's streams (main, sub, third, transcoded) | `camera.streams` (`id`, `codec`, `width`, `height`, `audio`) | `camera.streams` (`stream.id.isapi`, `stream.video`, `stream.audio`) |
| Snapshot | `await client.get_camera_image(stream)` | `await hik.camera.snapshot()` |
| Snapshot at a given size | `await client.get_camera_image(stream, width=...)` | `await hik.device.streaming.snapshot(width=..., height=...)` |
| Snapshot relayed by the recorder, and a retry when the device is busy | `await client.get_camera_image(stream)` | `await hik.camera.snapshot()` |
| RTSP address on the port the device reports | `client.get_stream_source(stream)` | `await hik.camera.stream_url()` |
| RTSP port given by hand | `ISAPIClient(..., rtsp_port_forced=8554)` | `connect(..., rtsp_port=8554)` |

### Events

| Feature | Before | After |
|---|---|---|
| Alerts posted to a notification host (push) | the view of `/api/hikvision`, through `ISAPIClient.parse_event_notification(xml)` | `hik.events.push(body, content_type)` |
| Read the notification host | `await client.get_alarm_server()` (the first host) | `await hik.device.events.alarm_servers()` (every host) |
| Set the notification host | `await client.set_alarm_server("http://192.0.2.50:8123", "/api/hikvision")` | `await hik.device.events.set_alarm_server(AlarmServer(1, "192.0.2.50", 8123, "/api/hikvision"))` |
| Which events the device notifies | `client.supported_events` (`id`, `channel_id` or `io_port_id`), the ones notified to the surveillance center (`"center"`) | `hik.events.sources` (`source.kind`, `source.channel`) |
| Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry | the event ids of `isapi.const.EVENTS` ("motiondetection") | `source.kind` ("motion"), `source.type` ("vmd") |
| Duration alerts, read as the event they carry | `parse_event_notification(xml).event_id` | nothing to do: the event itself turns on in `hik.events` |
| Detection target, target type, region | `alert.detection_target`, `target_type`, `region_id` | `state.target`; the region in the frames of `hik.device.events.feed()` |

### Detections

| Feature | Before | After |
|---|---|---|
| Motion detection on and off | `await client.get_event_enabled_state(event)`, `await client.set_event_enabled_state(channel, event, on)` | `await camera.detections()`, `await camera.switch(Detection.MOTION, on=...)` |
| Line crossing, intrusion, region entrance and exiting, tamper, scene change, video loss | `await client.get_event_enabled_state(event)`, `await client.set_event_enabled_state(channel, event, on)` | `await camera.detections()`, `await camera.switch(Detection.LINE_CROSSING, on=...)` (`INTRUSION`, `REGION_ENTRANCE`, `REGION_EXITING`, `TAMPER`, `SCENE_CHANGE`, `VIDEO_LOSS`) |
| PIR on and off | `await client.get_event_enabled_state(event)`, `await client.set_event_enabled_state(channel, event, on)`, the event's id "pir" | `(await camera.detections()).get(Detection.PIR)`, `await camera.switch(Detection.PIR, on=...)` |
| Thermometry on and off | `await client.get_event_enabled_state(event)`, `await client.set_event_enabled_state(channel, event, on)`, the event's id "thermometry" | `(await camera.detections()).get(Detection.THERMOMETRY)`, `await camera.switch(Detection.THERMOMETRY, on=...)` |
| Detections that exclude each other, checked before switching on (`mutexFunction`) | `client.set_event_enabled_state()` raises `ISAPISetEventStateMutexError` (`mutex_issues`) | `camera.switch()` raises `DetectionExcluded` (`exclusions`); `await camera.exclusions(detection)` asks without switching |

### Inputs and outputs

| Feature | Before | After |
|---|---|---|
| Alarm inputs and relay outputs, those of a recorder's cameras too | the `io` events of `client.supported_events` (`io_port_id`, `is_proxy`), and `client.capabilities.output_ports`, counted | `hik.ports` (`port.kind`, `port.id`, `port.proxy`) |
| Whether each is active | `await client.get_io_port_status("input", 1)`, one request each | `await hik.io_states()`, every port at once, from the device's list, or port by port when it has none |
| Switch an output | `await client.set_output_port_state(1, on)` | `await hik.set_output(port, on=on)` |

### Picture

| Feature | Before | After |
|---|---|---|
| Custom text written over the video | the action `hikvision_next.isapi_request`, with the list written by hand (its blueprint) | `await camera.text_overlays()`, `await camera.set_text_overlay(1, text="21 °C", enabled=True)` |

### Recording and storage

| Feature | Before | After |
|---|---|---|
| Disks and NAS: status, capacity, free space | `client.storage` (`id`, `type`, `status`, `capacity`, `freespace`, in MB) | `await hik.disks()` (`id`, `nas`, `path`, `status`, `capacity_mb`, `free_mb`) |
| Holiday mode | `await client.get_holiday_enabled_state()`, `await client.set_holiday_enabled_state(on)` | `await hik.device.system.holidays()`, `await hik.device.system.set_holiday(1, enabled=...)` |

### What changes when you move

Where the same call does not give the same thing:

- **Basic authentication**: a device that offers only Basic over plain HTTP raises `InsecureAuth` and is sent no password, which would cross the network in clear text, unless `allow_basic_over_http=True`. This is by design.
- **Name, model, serial, firmware**: `str(hik.firmware)` is the version and its build ("V5.7.3 build 220112").
- **A stable id for unique IDs**: `hik.id` is the serial in lower case, letters and digits only.
- **What the device can do, in short**: each is None where hikvision_next gives 0 or False, for a device that does not say.
- **The channels of a camera or recorder**: a recorder's camera without any stream is no channel of the library's: `await hik.device.system.proxy_channels()` has it.
- **A recorder's IP cameras: model and serial**: hikvision_next makes up the serial of a camera whose recorder gives none or repeats one, and writes "Unknown" for a missing model; the library gives what the recorder says, None when it says nothing.
- **Each channel's streams (main, sub, third, transcoded)**: the library lists the enabled streams, from one request; hikvision_next asks for each by its id, and keeps the switched off ones.
- **Snapshot at a given size**: without a size, hikvision_next asks for the stream's own; the library leaves it to the device.
- **Which events the device notifies**: the library also lists the event types hikvision_next leaves out.
- **Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry**: hikvision_next's ids are its own; keep a map from `source.kind` to them where they are part of unique IDs.
- **Custom text written over the video**: the library writes the one text, and leaves the others alone.
- **Holiday mode**: switched on, hikvision_next also moves the holiday, a year from today, whatever it was; the library leaves its dates.

### Not compared by a test

These were matched by reading both sides, without running them together:

- **An anonymized dump to report a device**: hikvision_next's dump is its Home Assistant diagnostics, not loaded by the harness.

<!-- reference: end -->
