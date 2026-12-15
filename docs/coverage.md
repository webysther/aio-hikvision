# Feature coverage

This page lists what six Hikvision projects for Python and Home Assistant do, and what
aiohikvision offers for each of those features. It shows what a project would gain or lose by
moving to aiohikvision, and what the library still lacks. The README's table gives the
percentage of each project; the
[migration guides](https://github.com/webysther/aio-hikvision#migrating-to-it) give the code
before and after.

| Project | What it is | Read at | License |
|---|---|---|---|
| [pyHik](https://github.com/mezz64/pyHik) | The library of Home Assistant core's `hikvision` integration: the event stream (`HikCamera`) and an ISAPI client (`ISAPIClient`) | 0.5.1, commit of 2026-12-07 | MIT |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | A Home Assistant integration for cameras and recorders, with its own ISAPI client | branch `dev`, 2026-02-09 (after 1.1.1) | none: facts only |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | A library for the AX PRO alarm panel. This fork has every feature of [gunkutzeybek/hikaxpro](https://github.com/gunkutzeybek/hikaxpro) (last changed 2022) | 2.3.1, 2026-09-14 | MIT |
| [hikvision](https://github.com/fbradyirl/hikvision) | A library that reads and switches a camera's motion detection | 2.0.4 (2020) | MIT |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | A Home Assistant integration that shows the alert stream as binary sensors | 2021-07-06 | MIT |
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | The Hikvision Doorbell add-on: door and indoor stations in Home Assistant over MQTT, through Hikvision's proprietary SDK, with ISAPI tunnelled through it | 3.0.37, 2026-12-13 | MIT, except the bundled SDK: facts only |

The table compares them with aiohikvision 0.2.11. A ● marks what a project does (🟡 when it
does it only in part). The last column shows aiohikvision: ✅ covered, 🟡 in part, ❌ not
yet. "L2" means level 2 (`hik.device`), where an integration reaches below what `connect()`
returns.

A project's percentage in the README counts its own features: each ✅ counts as 1, each 🟡
as half, each ❌ as 0, divided by the number of its features.

## The table

| Feature | pyHik | next | AX PRO | hikvision | corvis | Addons | aiohikvision |
|---|:-:|:-:|:-:|:-:|:-:|:-:|---|
| **Connection** | | | | | | | |
| Asynchronous (asyncio) | | ● | | | ● | | ✅ aiohttp, with Home Assistant's session (`session=`) |
| Digest authentication | ● | ● | | ● | | | ✅ the strongest algorithm offered |
| Basic authentication | ● | ● | | ● | ● | | 🟡 only when the device offers no digest. Over plain HTTP it logs in to the device's web session instead, or raises `InsecureAuth` on purpose when the device has none, because Basic would send the password in clear text |
| Web session login (`sessionLogin`, SHA-256 challenge, cookie) | | | ● | | | | ✅ for a device that offers no usable HTTP authentication, or with `connect(session_login=True)`; logs in again when the session expires |
| HTTPS with the device's own certificate | ● | ● | | ● | ● | | ✅ `https=`, `ssl_context=`, `trusted=` |
| Stops before the device locks the account | ● | | | | | | ✅ `LockedOut`, with the time the device gives |
| Raw ISAPI request | ● | ● | ● | | | ● | ✅ L2 `device.link`: `read_xml()`, `read_json()`, `write_xml()`, `call()` |
| **The device** | | | | | | | |
| Name, model, serial, firmware | ● | ● | | ● | ● | ● | ✅ `hik.name`, `model`, `serial`, `firmware` |
| MAC address | ● | ● | ● | | | | ✅ L2 `device.identity.mac` |
| A stable id for unique IDs | ● | ● | | | | | ✅ `hik.id` |
| Camera or recorder | ● | ● | | | ● | | ✅ `hik.kind`, which also knows door stations |
| What the device can do, in short | ● | ● | | | | | ✅ `hik.supports`; in full, L2 `device.capabilities` |
| Reboot | ● | ● | | | | ● | ✅ `hik.reboot()` |
| An anonymized dump to report a device | ● | ● | | | | | ✅ `hik.report()`, `python -m aiohikvision report` |
| **Cameras and streams** | | | | | | | |
| The channels of a camera or recorder | ● | ● | | | ● | | ✅ `hik.cameras`, `hik.channels()` |
| A recorder's IP cameras: model and serial | ● | ● | | | | | ✅ `channel.source`, with their firmware, address and whether they are online |
| A DVR's analog channels | ● | ● | | | | | ✅ `hik.channels()` (`channel.local`) |
| Each channel's streams (main, sub, third, transcoded) | ● | ● | | | | | ✅ `camera.streams`, `main`, `sub` |
| Snapshot | ● | ● | | | | ● | ✅ `camera.snapshot()` |
| Snapshot at a given size | ● | ● | | | | ● | ✅ L2 `device.streaming.snapshot(width=, height=)` |
| Snapshot relayed by the recorder, and a retry when the device is busy | | ● | | | | | ✅ in `camera.snapshot()` |
| RTSP address on the port the device reports | | ● | | | | | ✅ `camera.stream_url()`, `credentials=False` to log it |
| RTSP port given by hand | ● | ● | | | | | ❌ |
| Whether video encryption is on | ● | | | | | | ✅ `hik.video_encryption()`; encrypted recordings are decrypted (`ProgramStream`, `[scrambling]`) |
| **Events** | | | | | | | |
| The alert stream | ● | | | | ● | | ✅ `hik.events.watch()`, `run()` |
| JSON alerts | ● | | | | | | ✅ |
| Alerts posted to a notification host (push) | ● | ● | | | | | ✅ `events.push(body, content_type)` |
| Read the notification host | ● | ● | | | | | ✅ L2 `device.events.alarm_servers()` |
| Set the notification host | | ● | | | | | ✅ L2 `device.events.set_alarm_server()` |
| Which events the device notifies | ● | ● | | | | | ✅ `events.sources` |
| Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry | ● | ● | | | ● | | ✅ 24 kinds (`source.kind`) |
| Event types: video mismatch, bad video, attended or unattended baggage, recording failure | ● | | | | ● | | ✅ kinds `video_mismatch`, `bad_video`, `attended_baggage`, `unattended_baggage`, `recording_failure` |
| Duration alerts, read as the event they carry | | ● | | | | | ✅ |
| Detection target, target type, region | | ● | | | | | ✅ `state.target`; the region in L2's frames (`device.events.feed()`) |
| An event turns off when the device stops posting it | ● | | | | ● | | 🟡 after 5 s, fixed; corvis lets each alert type choose its time |
| A callback when an event changes | ● | | | | ● | | ✅ `events.subscribe()` |
| **Detections** | | | | | | | |
| Motion detection on and off | ● | ● | | ● | | ● | ✅ `camera.switch(Detection.MOTION, on=)` |
| Line crossing, intrusion, region entrance and exiting, tamper, scene change, video loss | ● | ● | | | | | ✅ `camera.detections()`, `camera.switch()` |
| PIR on and off | | ● | | | | | ✅ `Detection.PIR` |
| Thermometry on and off | | ● | | | | | ❌ (its alerts are recognised: kind `thermometry`) |
| Detections that exclude each other, checked before switching on (`mutexFunction`) | | ● | | | | | ❌ the device's refusal raises `DeviceRejected` |
| **Inputs and outputs** | | | | | | | |
| Alarm inputs and relay outputs, those of a recorder's cameras too | ● | ● | | | | | ✅ `hik.ports` |
| Whether each is active | ● | ● | | | | | ✅ `hik.io_states()` |
| Switch an output | ● | ● | | | | | ✅ `hik.set_output(port, on=)` |
| Arm or disarm an input | ● | | | | | | ✅ L2 `device.io.arm()`, `armed()` |
| **Picture** | | | | | | | |
| Image settings: their ranges, values, and a change, through a recorder too | ● | | | | | | ✅ `camera.image()`, `set_image()` |
| Conflicting settings resolved (WDR, HLC, BLC, defog), linked selects, per-feature fallback | ● | | | | | | ❌ one section written at a time |
| Custom text written over the video | | 🟡 | | | | | ❌ (door stations: the date and name overlays, `door.write_setting()`) |
| **Recording and storage** | | | | | | | |
| Disks and NAS: status, capacity, free space | ● | ● | | | | | ✅ `hik.disks()` |
| Holiday mode | ● | ● | | | | | ✅ L2 `device.system.holidays()`, `set_holiday()`; `hik.supports.holidays` |
| Days with recordings, search, download | ● | | | | | | ✅ `camera.recorded_days()`, `recordings()`, `download()` |
| **Door and indoor stations** | | | | | | | |
| A visitor rings | | | | | | ● | ✅ over SIP: `CallServer` |
| Call status | | | | | | ● | ✅ `door.call_status()` |
| The device of the call | | | | | | ● | ✅ `door.read_caller()` |
| Answer, reject, hang up | | | | | | ● | 🟡 over SIP, the calls to the server (`calls.answer()`, `reject()`, `hangup()`); ISAPI's `callSignal`, which the add-on also sends to indoor stations, does nothing on door stations |
| Open a door; how many doors | | | | | | ● | ✅ `door.open_door()`, `door.info.doors` |
| A door station's motion alerts | | | | | | ● | ✅ `hik.events` (kind `motion`) |
| Speaker and talk volumes | | | | | | ● | ✅ `door.read_settings()`, `write_setting()` |
| Motion sensitivity | | | | | | ● | ✅ a setting of `door.read_settings()` |
| Call button backlight | | | | | | ● | ✅ the `button_backlight` setting |
| Talk through the door's speaker, and play a sound on it | | | | | | ● | ✅ `door.talk()`: `send()`, `play()` (G.711) |
| Access events: card, password, exit button, remote, held or forced open, tamper | | | | | | ● | ✅ `door.read_access_events()` |
| Face and fingerprint passes; intercom alarms (hijacking, SOS, smart lock, fire input…) | | | | | | ● | 🟡 the passes (`AccessKind.FACE`, `FINGERPRINT`), and every access log code named (`extra["minor_name"]`, `parsers.acs_codes`); not yet the intercom alarms |
| Persons and their cards: read, add, change, remove | | | | | | ● | ✅ `door.people` |
| Door passwords: which are set, set one, remove | | | | | | ● | ✅ `door.read_door_passwords()`, `set_door_password()`, `remove_door_passwords()` |
| Whether the device answers | | | | | | ● | ✅ `hik.check()`, `Unreachable` |
| Ring an indoor station | | | | | | ● | ❌ |
| A notice, with text and a picture, on an indoor station | | | | | | ● | ❌ |
| An indoor station's scene (at home, out, asleep, custom) | | | | | | ● | ❌ |
| An indoor station's alarm on and off, and its state | | | | | | ● | ❌ |
| An indoor station's relays | | | | | | ● | ❌ |
| Register as an extension of an indoor station's SIP server (its Asterisk guide) | | | | | | ● | ❌ |
| **Alarm panel (AX PRO)** | | | | | | | |
| Arm away, arm home, disarm, per subsystem and with a code | | | ● | | | | ❌ |
| Subsystem and area status | | | ● | | | | ✅ `hik.alarm_panel.partitions()`, or all at once in `status()` |
| Zones: status, bypass, end a bypass | | | ● | | | | 🟡 the status (`hik.alarm_panel.zones()`); not yet the bypass |
| Panel, sirens, keypads, repeaters, outputs, batteries | | | ● | | | | ✅ `hik.alarm_panel.status()`: the peripherals, the panel's batteries, mains power, networks and cloud |

hikvision_next writes its overlay text through its raw ISAPI action, in a blueprint, so it
counts as partial. corvis also says in its README that it monitors CPU, memory and disks, but
its code does not. The add-on gets rings, door events and talk from the SDK; aiohikvision gets
them without it, over SIP and ISAPI, so those rows count what the add-on does, not how.

## What aiohikvision still lacks

Most needed first:

1. **The AX PRO alarm panel**, which only hikaxpro covers: arming and disarming, and the
   bypass of a zone. Its state is read (`hik.alarm_panel`), with digest or the web session
   login (`session_login=True`).
2. **Indoor stations** (Hikvision-Addons): ring one, send it a notice, set its scene, switch
   its alarm and its relays, and answer, reject or hang up its calls (`callSignal`).
3. **The intercom alarms** (Hikvision-Addons): hijacking, SOS, smart lock, fire input… The
   face and fingerprint passes are there.
4. **Image settings that conflict** (pyHik): switch off what blocks the new value (HLC
   against WDR and defog), report what changed with it, write a select and its `enabled` flag
   together, and fall back to a feature's own resource when the device refuses the whole
   document.
5. **Detections that exclude each other** (hikvision_next): ask `System/mutexFunction`
   before switching a detection on, and raise an error that names the detections in the way.
6. **Thermometry on and off** (hikvision_next), as a `Detection`.
7. **An RTSP port given by hand** (pyHik, hikvision_next), for a device behind port
   forwarding that reports its own port.
8. **Custom text over the video** (hikvision_next's blueprint), as a camera verb.
9. **When an event turns off**, as an option of the event monitor (corvis).
10. **Registering with an indoor station's SIP server** as one of its extensions
    (Hikvision-Addons' Asterisk guide).

These stay out on purpose:

- **Basic authentication over plain HTTP**, which corvis uses alone. It would send the
  password in clear text. Over HTTPS, aiohikvision uses it when the device offers nothing else;
  over plain HTTP, it logs in to the device's web session instead when there is one.
- **What an integration does on unload.** hikvision_next resets the notification host when it
  is removed. That belongs to the integration: aiohikvision gives it `set_alarm_server()`.
- **Hikvision's SDK** (port 8000), which the add-on bundles: aiohikvision reaches the same
  over ISAPI and SIP, in Python, under MIT.

Some features are only on level 2: the snapshot size, the notification host, holidays and
arming an input. If integrations need them often, each could get a level-3 verb.
