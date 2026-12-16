# Feature coverage

This page lists what other Hikvision projects for Python and Home Assistant do, and what
aiohikvision offers for each of those features. It shows what a project would gain or lose by
moving to aiohikvision, and what the library still lacks. **Covered** is the
percentage of each project, as in the README. Code written for pyHik, hikvision, hikaxpro or
hikconnect moves by a change of import, with
[the `shim` extra](https://github.com/webysther/aio-hikvision#migrating-to-it).

| Library | What it is | Read at | License | Covered |
|---|---|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | The library of Home Assistant core's `hikvision` integration: the event stream (`HikCamera`) and an ISAPI client (`ISAPIClient`) | 0.5.1, commit of 2026-12-07 | MIT | 100% |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | A library for the AX PRO alarm panel. This fork has every feature of [gunkutzeybek/hikaxpro](https://github.com/gunkutzeybek/hikaxpro) (last changed 2022) | 2.3.1, 2026-09-14 | MIT | 100% |
| [hikvision](https://github.com/fbradyirl/hikvision) | A library that reads and switches a camera's motion detection | 2.0.4 (2020) | MIT | 100% |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | The library of the Hik-Connect integration: devices through the cloud of the Hik-Connect app, by the user and password of a person | 3.5.2, commit 460a719 of 2026-12-10 | MIT up to that commit; AGPL-3.0 from the next one, which changes the license only | 100% |

The projects: integrations, add-ons and servers, which a person installs. The last six put a video
intercom in Home Assistant or HomeKit, and have [a table of features of their own](#the-intercom-projects),
whose columns are named as in parentheses here. The other seven, libraries included, are in
[the first one](#the-table).

| Project | What it is | Read at | License | Covered |
|---|---|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | The Hikvision Doorbell add-on: door and indoor stations in Home Assistant over MQTT, through Hikvision's proprietary SDK, with ISAPI tunnelled through it | 3.0.37, 2026-12-13 | MIT, except the bundled SDK: facts only | 100% |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | A Home Assistant integration for cameras and recorders, with its own ISAPI client. Not maintained: migrate to [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | branch `dev`, 2026-02-09 (after 1.1.1) | none: facts only | 100% |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | A Home Assistant integration that shows the alert stream as binary sensors. Not maintained: migrate to [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 2021-07-06 | MIT | 100% |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) (SIS) | A SIP server for door stations, of Hikvision and other brands, joined to the browser by WebRTC. An [integration](https://github.com/arturzx/sip-indoor-station-integration), a [card](https://github.com/arturzx/sip-indoor-station-card) and an [add-on](https://github.com/arturzx/hass-addons) use it | 0.1.11, 2026-07-12 | none: facts only | 100% |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) (server) | A server in Go that talks through a door station, and plays files on it. An [integration](https://github.com/acardace/hikvision-doorbell-integration) uses it. Unchanged since November 2025: to talk from Home Assistant, use [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 2025-11-14 | Apache-2.0 | 100% |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) (ISAPI) | An integration over ISAPI alone, made on a DS-KB8113-IME1(B) | 0.1.0, 2026-11-25 | MIT | 100% |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) (2-wire) | An integration and an add-on for 2-wire kits without ISAPI over HTTP, through Hikvision's SDK | 0.1.0, 2026-07-31 | MIT, except the SDK it downloads: facts only | 100% |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) (HomeKit) | An add-on that makes a door station a HomeKit doorbell, made on a DS-KV6113-WPE1(B) | 0.7.1, 2026-11-18 | MIT, except the bundled SDK: facts only | 100% |
| [hikvision-isapi-bridge](https://github.com/emilianogetino/hikvision-isapi-bridge) (bridge) | An add-on that tells over MQTT whether each door is open and locked, made on a DS-KV6124-WBE1 | 1.0.2, 2026-12-10 | MIT | 100% |

The tables compare them with aiohikvision 0.3.0b3 and the changes not released yet. A ● marks what a project does (🟡 when it
does it only in part). The last column shows aiohikvision: ✅ covered, 🟡 in part, ❌ not
yet. "L2" means level 2 (`hik.device`), where an integration reaches below what `connect()`
returns.

A project's percentage counts its own features: each ✅ counts as 1, each 🟡
as half, each ❌ as 0, divided by the number of its features.

The parity tests (`pytest -m parity`) measure the rows of the seven projects of [the first table](#the-table): each project's
own client and aiohikvision run against the same fake device, and what they read and write is
compared. Hikvision-Addons runs without Hikvision's SDK, which the tests stand in for by
passing its ISAPI requests on to the fake device. The ring and the notice it hands the SDK are
compared with what aiohikvision sends through port 8000; a visitor's ring, motion alerts,
talking and whether the device answers are not measured. hikconnect and aiohikvision run against
the same double of the cloud, its servers of video, sound and messages included: neither reaches
Hikvision's, so a row says that both do the same, not that the cloud of today still takes it.
`scripts/parity_report.py` gives the measured percentage. It is lower than the table's where a
difference is by design: the add-on answers a door station through the SDK (aiohikvision over
SIP) and numbers the door's passwords otherwise; pyHik's ids (aiohikvision has its own; Home Assistant core migrates the unique IDs made from
pyHik's), how a recorder's ports and holidays are counted, and the snapshot size, whose
query aiohikvision names as hikvision_next does (`videoResolutionWidth`), pyHik otherwise
(`width`): which one devices honour is not measured.

## The table

| Feature | pyHik | next | AX PRO | hikvision | corvis | Addons | hikconnect | aiohikvision |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|---|
| **Connection** | | | | | | | | |
| Asynchronous (asyncio) | | ● | | | ● | | ● | ✅ aiohttp, with Home Assistant's session (`session=`) |
| Digest authentication | ● | ● | | ● | | | | ✅ the strongest algorithm offered |
| Basic authentication | ● | ● | | ● | ● | | | ✅ only when the device offers no digest. Over plain HTTP the device's web session login comes first; without one it raises `InsecureAuth`, unless `connect(allow_basic_over_http=True)`, which sends Basic and warns once that the password travels readable |
| Web session login (`sessionLogin`, SHA-256 challenge, cookie) | | | ● | | | | | ✅ for a device that offers no usable HTTP authentication, or with `connect(session_login=True)`; logs in again when the session expires |
| HTTPS with the device's own certificate | ● | ● | | ● | ● | | | ✅ `https=`, `ssl_context=`, `trusted=` |
| Stops before the device locks the account | ● | | | | | | | ✅ `LockedOut`, with the time the device gives |
| Raw ISAPI request | ● | ● | ● | | | ● | | ✅ L2 `device.link`: `read_xml()`, `read_json()`, `write_xml()`, `call()` |
| Hikvision's CGI, the paths without `/ISAPI` of older cameras | ● | | | ● | | | | ✅ `connect()` finds it when the camera has no ISAPI (`[cgi]`); `hik.device.link.cgi`. The projects read who it is, its motion detection and its events; aiohikvision the rest of it too ([below](#what-only-aiohikvision-does)) |
| **The device** | | | | | | | | |
| Name, model, serial, firmware | ● | ● | | ● | ● | ● | | ✅ `hik.name`, `model`, `serial`, `firmware` |
| MAC address | ● | ● | ● | | | | | ✅ L2 `device.identity.mac` |
| A stable id for unique IDs | ● | ● | | | | | | ✅ `hik.id` |
| Camera or recorder | ● | ● | | | ● | | | ✅ `hik.kind`, which also knows door and indoor stations |
| What the device can do, in short | ● | ● | | | | | | ✅ `hik.supports`; in full, L2 `device.capabilities` |
| Reboot | ● | ● | | | | ● | | ✅ `hik.reboot()` |
| An anonymized dump to report a device | ● | ● | | | | | | ✅ `hik.report()`, `python -m aiohikvision report` |
| **Cameras and streams** | | | | | | | | |
| The channels of a camera or recorder | ● | ● | | | ● | | | ✅ `hik.cameras`, `hik.channels()` |
| A recorder's IP cameras: model and serial | ● | ● | | | | | | ✅ `channel.source`, with their firmware, address and whether they are online |
| A DVR's analog channels | ● | ● | | | | | | ✅ `hik.channels()` (`channel.local`) |
| Each channel's streams (main, sub, third, transcoded) | ● | ● | | | | | | ✅ `camera.streams`, `main`, `sub` |
| Snapshot | ● | ● | | | | ● | | ✅ `camera.snapshot()` |
| Snapshot at a given size | ● | ● | | | | ● | | ✅ L2 `device.streaming.snapshot(width=, height=)`; a camera that refuses the size gives its own |
| Snapshot relayed by the recorder, and a retry when the device is busy | | ● | | | | | | ✅ in `camera.snapshot()` |
| RTSP address on the port the device reports | | ● | | | | | | ✅ `camera.stream_url()`, `credentials=False` to log it |
| RTSP port given by hand | ● | ● | | | | | | ✅ `connect(rtsp_port=)` replaces the port the device reports in every stream address and live session |
| Whether video encryption is on | ● | | | | | | | ✅ `hik.video_encryption()`; encrypted recordings are decrypted (`ProgramStream`, `[crypto]`) |
| **Events** | | | | | | | | |
| The alert stream | ● | | | | ● | | | ✅ `hik.events.watch()`, `run()` |
| JSON alerts | ● | | | | | | | ✅ |
| Alerts posted to a notification host (push) | ● | ● | | | | | | ✅ `events.push(body, content_type)` |
| Read the notification host | ● | ● | | | | | | ✅ L2 `device.events.alarm_servers()` |
| Set the notification host | | ● | | | | | | ✅ L2 `device.events.set_alarm_server()` |
| Which events the device notifies | ● | ● | | | | | | ✅ `events.sources` |
| Event types: motion, tamper, video loss, scene change, intrusion, line crossing, region entrance and exiting, PIR, inputs, disks, network, illegal access, face, defocus, thermometry | ● | ● | | | ● | | | ✅ 58 kinds (`source.kind`) |
| Event types: video mismatch, bad video, attended or unattended baggage, recording failure | ● | | | | ● | | | ✅ kinds `video_mismatch`, `bad_video`, `attended_baggage`, `unattended_baggage`, `recording_failure` |
| Duration alerts, read as the event they carry | | ● | | | | | | ✅ |
| Detection target, target type, region | | ● | | | | | | ✅ `state.target`; the region in L2's frames (`device.events.feed()`) |
| An event turns off when the device stops posting it | ● | | | | ● | | | ✅ after 5 s, or `hik.events.off_after` for every event, by type, kind or source |
| A callback when an event changes | ● | | | | ● | | | ✅ `events.subscribe()` |
| **Detections** | | | | | | | | |
| Motion detection on and off | ● | ● | | ● | | | | ✅ `camera.switch(Detection.MOTION, on=)` |
| Line crossing, intrusion, region entrance and exiting, tamper, scene change, video loss | ● | ● | | | | | | ✅ `camera.detections()`, `camera.switch()` |
| PIR on and off | | ● | | | | | | ✅ `Detection.PIR` |
| Thermometry on and off | | ● | | | | | | ✅ `camera.switch(Detection.THERMOMETRY, on=)`, only where the capabilities show `ThermalCap/isSupportThermometry` |
| Detections that exclude each other, checked before switching on (`mutexFunction`) | | ● | | | | | | ✅ `camera.switch()` raises `DetectionExcluded`, naming them; `camera.exclusions()` asks alone, and `camera.analysis()` which kind of analysis runs, on a camera that runs one at a time |
| **Inputs and outputs** | | | | | | | | |
| Alarm inputs and relay outputs, those of a recorder's cameras too | ● | ● | | | | | | ✅ `hik.ports` |
| Whether each is active | ● | ● | | | | | | ✅ `hik.io_states()` (the device's list, in one request) |
| Switch an output | ● | ● | | | | | | ✅ `hik.set_output(port, on=)` |
| Arm or disarm an input | ● | | | | | | | ✅ L2 `device.io.arm()`, `armed()` |
| **Picture** | | | | | | | | |
| Image settings: their ranges, values, and a change, through a recorder too | ● | | | | | | | ✅ `camera.image()`, `set_image()` |
| Conflicting settings resolved (WDR, HLC, BLC, defog), linked selects, per-feature fallback | ● | | | | | | | ✅ `camera.set_image()` switches off what the camera's refusal names and returns it; a choice written with its switch; the section's resource, else the whole document |
| Custom text written over the video | | 🟡 | | | | | | ✅ `camera.text_overlays()`, `camera.set_text_overlay()` (door stations: the date and name overlays, `door.write_setting()`) |
| **Recording and storage** | | | | | | | | |
| Disks and NAS: status, capacity, free space | ● | ● | | | | | | ✅ `hik.disks()`, with the folder a NAS shares (`disk.path`) |
| Holiday mode | ● | ● | | | | | | ✅ L2 `device.system.holidays()`, `set_holiday()`; `hik.supports.holidays` |
| Days with recordings, search, download | ● | | | | | | | ✅ `camera.recorded_days()`, `recordings()`, `download()` |
| **Door and indoor stations** | | | | | | | | |
| A visitor rings | | | | | | ● | | ✅ over SIP: `CallServer`; through port 8000, `hik.events` (`doorbell`) tells it without answering |
| Call status | | | | | | ● | | ✅ `door.call_status()` |
| The device of the call | | | | | | ● | | ✅ `door.read_caller()` |
| Answer, reject, hang up | | | | | | ● | | ✅ over SIP on door stations (`calls.answer()`, `reject()`, `hangup()`), since a DS-KD8003 ignores the request the add-on sends; `hik.indoor_station.answer_call()`, `reject_call()`, `hang_up()` on indoor stations, with the same request as the add-on (`callSignal`) |
| Open a door; how many doors | | | | | | ● | | ✅ `door.open_door()`, `door.info.doors`; from an indoor station, L2 `device.indoor.open_door()` |
| A door station's motion alerts | | | | | | ● | | ✅ `hik.events` (kind `motion`), from the alert stream or through port 8000 |
| Speaker and talk volumes | | | | | | ● | | ✅ `door.read_settings()`, `write_setting()` |
| Motion sensitivity | | | | | | | | ✅ a setting of `door.read_settings()` |
| Call button backlight | | | | | | ● | | ✅ the `button_backlight` setting |
| Talk through the door's speaker, and play a sound on it | | | | | | ● | | ✅ `door.talk()`: `send()`, `play()` (G.711) |
| Access events: card, password, exit button, remote, held or forced open, tamper | | | | | | ● | | ✅ `door.read_access_events()`; as they happen, over the alert stream or through port 8000, `hik.events` (`access_event_of`), an access controller's included |
| Face and fingerprint passes; intercom alarms (hijacking, SOS, smart lock, fire input…) | | | | | | ● | | ✅ the passes, and the alarms of the access log and alert stream (`AccessKind.DURESS`, `PANIC_BUTTON`, `FIRE_INPUT`, `FIRE_BUTTON`, `MODULE_TAMPER`, `CARD_FAILURES`, `TAMPER`); every intercom alarm as it happens, the smart lock and SOS ones too, through port 8000 (`door.alarms()`), or afterwards over HTTP, from the device's log (L2 `device.logs.entries()`, `entry.alarm`) |
| Persons and their cards: read, add, change, remove | | | | | | ● | | ✅ `door.people` |
| Door passwords: which are set, set one, remove | | | | | | ● | | ✅ `door.read_door_passwords()`, `set_door_password()`, `remove_door_passwords()` |
| Whether the device answers | | | | | | ● | | ✅ `hik.check()`, `Unreachable` |
| Ring an indoor station | | | | | | ● | | ✅ `hik.indoor_station.ring()`, through port 8000 (`connect(sdk=True)`); not tried on a real device yet |
| A notice, with text and a picture, on an indoor station | | | | | | ● | | ✅ `hik.indoor_station.notify()`, through port 8000 (`connect(sdk=True)`); not tried on a real device yet |
| An indoor station's scene (at home, out, asleep, custom) | | | | | | ● | ● | ✅ `hik.indoor_station.read_scene()`, `set_scene()` |
| An indoor station's alarm on and off, and its state | | | | | | ● | ● | ✅ `hik.indoor_station.read_alarm()`, `set_alarm(armed=)` |
| An indoor station's relays | | | | | | ● | ● | ✅ `hik.indoor_station.read_relays()`, `set_relay()` |
| Register as an extension of an indoor station's SIP server (its Asterisk guide) | | | | | | ● | | ✅ over SIP: `calls.register(indoor_extension(address, password))`, and with any other SIP server (`ExtensionAccount`); not tried on an indoor station yet |
| **Alarm panel (AX PRO)** | | | | | | | | |
| Arm away, arm home, disarm, per subsystem and with a code | | | ● | | | | | ✅ `hik.alarm_panel.arm_away()`, `arm_stay()`, `disarm()`: one partition or all, with `code=`; also `clear_alarm()` |
| Subsystem and area status | | | ● | | | | | ✅ `hik.alarm_panel.partitions()`, or all at once in `status()` |
| Zones: status, bypass, end a bypass | | | ● | | | | | ✅ `hik.alarm_panel.zones()`, `bypass()`, `end_bypass()` |
| Panel, sirens, keypads, repeaters, outputs, batteries | | | ● | | | | | ✅ `hik.alarm_panel.status()`: the peripherals, the panel's batteries, mains power, networks and cloud |
| **Through Hikvision's cloud** | | | | | | | | |
| Log in with the user and password of the Hik-Connect app | | | | | | | ● | ✅ `CloudAccount(username, password)`; the keys of Hik-Connect for Teams too, with another route |
| A login that asks for a captcha | | | | | | | ● | ✅ `CaptchaNeeded`, then `account.captcha()`, `answer_captcha()` |
| The devices of the account: whether each is online, its addresses, its updates | | | | | | | ● | ✅ `account.devices()` |
| A device's cameras, as the account has them | | | | | | | ● | ✅ `account.at(device).cameras()` |
| Open a door through the cloud | | | | | | | ● | ✅ `account.at(device).open_door()` |
| Calls through the cloud: state, who rings, answer, reject, hang up | | | | | | | ● | ✅ `account.at(device)`: `read_call()`, `answer_call()`, `reject_call()`, `hang_up()` |
| Snapshot through the cloud, encrypted ones too | | | | | | | ● | ✅ `account.at(device).snapshot()`; `camera.snapshot()` after `connect_cloud()` |
| Live video through the cloud, encrypted by the device too | | | | | | | ● | ✅ `account.at(device).live()` |
| Two-way audio through the cloud | | | | | | | ● | ✅ `account.at(device).talk()` |
| Rings, alarms and devices gone, as the cloud tells them | | | | | | | ● | ✅ `account.messages()` |
| The alarm areas of the app: read, arm, make, change, remove | | | | | | | ● | ✅ `account.at(device).areas` |

hikvision_next writes its overlay text through its raw ISAPI action, in a blueprint, so it
counts as partial. corvis also says in its README that it monitors CPU, memory and disks, but
its code does not. The add-on gets rings, door events and talk from the SDK; aiohikvision gets
them without it, over SIP and ISAPI or through the SDK's port in Python, so those rows count what
the add-on does, not how.

## The intercom projects

Six projects put a Hikvision video intercom in Home Assistant or HomeKit. They are
applications, not libraries: no parity test runs them, so their percentage counts the marks below,
by the rule above, and no test measures it. The marks, the same as above, say what their code and
documents do, at the commit read. Hikvision-Addons and hikconnect, which serve intercoms too, are in
[the first table](#the-table).

| Feature | SIS | server | ISAPI | 2-wire | HomeKit | bridge | aiohikvision |
|---|:-:|:-:|:-:|:-:|:-:|:-:|---|
| **Calls** | | | | | | | |
| A visitor rings | ● | | ● | ● | ● | | ✅ over SIP, `CallServer`; through port 8000, `hik.events` (`doorbell`) |
| The door station's SIP server, without a PBX | ● | | | | | | ✅ `CallServer` with its `Registrar`; a repeated INVITE stays one call |
| A password for the door station's registration | ● | | | | | | ✅ `Registrar(passwords=)`, off by default: without it, `Transport(allowed_hosts=)` hears only the door stations you name. Not tried on a device yet |
| Answer, reject, hang up | ● | | ● | ● | ● | | ✅ over SIP: `calls.answer()`, `reject()`, `hangup()`. The ISAPI request (`callSignal`) is for indoor stations alone: a DS-KD8003 accepts it and does nothing |
| Call status | ● | | ● | | ● | | ✅ `door.call_status()` |
| Whether a call was answered or missed | ● | | ● | | | | ✅ of a call over SIP, `call.answered_at` and `end_reason`; of one between the door and another indoor station, `door.rings()`, by how long it rang |
| How long it rings, talks and records a message | | | ● | | | | ✅ settings `max_ring_time`, `talk_time`, `message_time` |
| The calls of the past days | ● | | | | | | ✅ `CallHistory`: who rang, when, what became of it and a picture, in a SQLite file, for 30 days or as long as you say |
| A fixed range of RTP ports, for a container without the host's network | ● | | | | | | ✅ `CallServer(rtp_ports=range(…))`: one port a call, two more with its video |
| **Sound and picture** | | | | | | | |
| Talk through the speaker | ● | ● | | | ● | | ✅ `door.talk()`; in a call over SIP, `call.push()` |
| Play a recorded sound on it | | ● | | | | | ✅ `talk.play()`, at the pace of the speaker |
| Talk to a model that refuses two-way audio over ISAPI (DS-KV61xx) | ● | | | | ● | | ✅ in a call over SIP, or through port 8000 (`connect(sdk=True)`); not tried on that model. Over ISAPI, `door.info.talk` is None on a DS-KV6113-WPE1(B), known to refuse it |
| Switch on the two-way audio channel of a model that ships it off | | | ● | | | | ✅ `door.talk()` does, on a DS-KB8113-IME1(B), or where you say so (`talk_channel`): a DS-KD8003 talks with the channel marked off. Not tried on that model |
| Hear the door | ● | ● | | | ● | | ✅ in a call, `CallServer(on_audio=)`; at any time, the sound of the stream, `camera.live(audio=True)`; while talking through the speaker, `door.talk(on_sound=)`, from the two-way audio channel over ISAPI (not tried on a device yet) or through port 8000 |
| WebRTC to the browser | ● | ● | | | | | ✅ `BrowserSound` (`[webrtc]`): the sound, both ways, in the door's own G.711. The picture goes as WebCodecs takes it, `camera.live()`. Tested against aiortc, not in a browser yet |
| Snapshot | ● | | ● | | ● | | ✅ `camera.snapshot()`, within the seconds you give (`within=`) |
| Address of the live video | | | ● | ● | ● | | ✅ `camera.stream_url()` |
| **Doors** | | | | | | | |
| Open a door | ● | | ● | ● | ● | | ✅ `door.open_door()` |
| Keep it open | | | ● | | | | ✅ `door.hold_door_open(door, held=)` |
| Switch a relay | | | ● | | | | ✅ `hik.set_output(port, on=)` |
| The name of each door | | | | | | ● | ✅ `door.info.door_names` |
| Whether each door is open, and locked | | | | ● | | ● | ✅ `door.access_log.door_states()` to start from, then `door.read_access_events()` |
| The door events of firmware that names door 1 for every door | | | | | | ● | ✅ each event takes its door from the access log, on a DS-KV6124 with V3.9.0 or where you say so (`door_number`) |
| **Events and the device** | | | | | | | |
| Events by subscription (`subscribeEvent`) | | | | | | ● | ✅ `device.events.subscribe()` (L2), every event or some; a DS-KV6124 with V3.9.0 is read so by itself. Tested against a double, not on a device yet |
| Events posted to an address (`httpHosts`) | | | ● | | | | ✅ `device.events.set_alarm_server()` (L2), `hik.events.push()` |
| Motion and tampering | | | | ● | | | ✅ `hik.events`, over HTTP or through port 8000 |
| A firmware whose alert stream is empty | | | ● | | ● | | ✅ known by model and firmware: DS-KB8113-IME1(B), DS-KV6113-WPE1(B), DS-KV8113-WME1(B) |
| What the model can do, asked of it | | | ● | | ● | | ✅ `door.info`, `hik.supports` |
| Volumes | | | | | ● | | ✅ settings `output_volume`, `talk_volume`, `input_volume` |
| Who takes its few video sessions | | | | | ● | | ✅ how many, `door.read_health()`; the address of each, `door.read_video_clients()`; who is logged in, `device.accounts.logged_in()` (L2) |
| Reboot | ● | | ● | ● | ● | | ✅ `hik.reboot()` |
| A kit without ISAPI over HTTP | | | | ● | | | ✅ `connect(sdk=True)`, through port 8000, without Hikvision's SDK; without it, `SdkPortOnly` says to use it. Not tried on a 2-wire kit |

## What only aiohikvision does

None of the seven projects of [the first table](#the-table) does what follows, so no percentage counts it. All of it is on level 2
(`hik.device`), tested against the documents devices answer with. A door station's part was read
on a DS-KD8003; the rest was not tried on a device yet. A write neither we nor another project is
known to have tried says so in the log the first time it is used, and is sent all the same.

| Part | What it does |
|---|---|
| `ptz`, `relayed_ptz` | Patrols, positions, focus, iris, wiper and light, presets stored, the cameras of a recorder too |
| `areas`, `schedules` | The regions and lines of the detections, privacy masks, regions of interest; the week each detection is armed in |
| `image.settings()`, `overlays` | 85 more picture settings; the date and the name written over the picture |
| `recorder`, `storage`, `recorder_cameras` | What is recorded and when, recording by hand, locks; disk health and quotas; the cameras a recorder reaches |
| `plans`, `biometrics`, `readers` | The weekly plans of doors, people and readers, anti-passback, interlock; fingerprints and faces; card readers |
| `system`, `accounts`, `logs`, `network` | Clock, time servers, restart, language; who is logged in or locked out; the device's log; how it is connected |
| `counting`, `queues`, `heat_map` | People counted, queues and waits, heat maps |
| `thermal` | Temperatures, measuring rules, fire, smoke and ship detection, people screening |
| `faces`, `plates` | Face libraries and recognised faces; number plates and barrier gates |
| `alarm_panel_config` | The configuration of an alarm panel, its everyday settings and its log |
| a camera with CGI and no ISAPI (`[cgi]`) | Its pictures and video, the settings of its picture and what is written over it, where it looks for motion and when each detection is armed, when it records, its disks, log, PTZ, speaker, inputs, outputs and network: the same methods, on documents it names its own way. No such camera was at hand |

## What aiohikvision still lacks

Nothing those projects do is missing, but three things they do were never tried on the device they are
for, and a report of how it goes is welcome:

1. **The events of an access controller as they happen, through port 8000** (`AccessRecord`, of
   `hik.events` or the alarm channel) and the events a device sends there as ISAPI describes them
   (`DocumentAlarm`). They are read where Hikvision's SDK reads them, measured on loopback; a door
   station sends neither.
2. **Being an extension of an indoor station's SIP server** (`calls.register(indoor_extension(…))`):
   its REGISTER says what Hikvision-Addons' Asterisk guide says, and was accepted by a double only.
3. **What the intercom projects do that a DS-KD8003 was not asked yet**: the password of its line
   (`Registrar(passwords=)`), what its microphone hears over ISAPI (`door.talk(on_sound=)`), and
   `BrowserSound` in a browser, for which aiortc stood in.

A door station is covered beyond what those projects do: every documented resource of its video
intercom (`/ISAPI/VideoIntercom/`) has its reads and writes here, and those a DS-KD8003 answers
besides.
The writes of the buttons, of their plans and of the phone book were tried on it; the others were
never tried on a real device, and the log says so.

| What | Where (L2 `device.intercom`) |
|---|---|
| Its place in the building's numbering; the stations it is linked to; how it registers with them (Hikvision's private SIP); its protocol, its security version, its mode | `station.number()`, `links()`, `private_sip()`, `protocol()`, `security_version()`, `work_mode()`, each with its `set_…()` |
| Whether each lock is online; whether it passes its settings on; which Hik-Connect service it calls; its voice; the camera a call shows; its ring sounds | `station.locks()`, `auto_sync()`, `cloud_calls()`, `voice()`, `show_camera()`, `remove_ring()` |
| Its call buttons and those its touch screen draws: the room each calls, its text | `buttons.all()`, `on_screen()`, `change()` |
| The buttons of a nametag module | `buttons.nametags()`, `set_nametags()` |
| When a button calls a room, calls the center or opens the door | `buttons.plans` (weeks, holidays, templates), `holiday_plans()`, `clear_holiday_plans()` |
| The phones it calls for each room | `phone_book.entries()`, `add()`, `change()`, `remove()` |
| The lifts | `lifts.control()`, `set_control()`, `call()` |
| The account of each SIP line, password included, and whether its server took it | `voip.lines()`, `limits()`, `register()`, `wait_registered()`, `turn_off()` |
| P2P, and the numbers it calls so; the sound codecs of a call | `voip.set_p2p()`, `p2p_numbers()`, `add_p2p_number()`, `change_p2p_number()`, `remove_p2p_numbers()`, `codecs()`, `set_codecs()` |
| What any of its settings takes: ranges, lengths, options | `read_limits(IntercomSetting.…)` |

Beyond those projects, Hikvision documents 846 writes that no service here implements. They are
listed in `aiohikvision.uncovered`, each with what it does; asking for one raises
`NotImplementedYet`, and the report of a device says which of them it offers. The 45 most likely to
be asked for have their method already, in the service they belong to, which raises the same:

| Service | Methods not implemented yet |
|---|---|
| `alarm_panel` | `switch_siren()`, `raise_alarm()`, `take_picture()`, `acknowledge_faults()`, `switch_outputs()` |
| `alarm_panel_config` | `add_user()`, `change_user()`, `remove_user()` |
| `recorder_cameras` | `add()`, `change()`, `remove()`, `power_port()` |
| `plates` | `import_lists()`, `import_entrance_lists()`, `switch_entrance_light()`, `show_text()`, `set_announcement()` |
| `detections` | `switch_sound()` |
| `areas` | `add_intrusion_area()`, `remove_intrusion_area()`, `add_line()`, `remove_line()`, `add_privacy_mask()`, `remove_privacy_mask()` |
| `events` | `test_alarm_server()`, `remove_alarm_server()`, `add_alarm_sound()` |
| `io` | `change_output()` |
| `image` | `restore()`, `rename()` |
| `ptz` | `return_after_power_cut()` |
| `streaming` | `set_encryption()` |
| `plans` | `link_event()`, `set_remote_password()`, `set_attendance_mode()`, `forget_passages()` |
| `readers` | `set_spoken_result()` |
| `network` | `switch_cloud()`, `change_mail()`, `test_mail()`, `change_ftp()`, `test_ftp()` |
| `system` | `test_time_server()`, `shut_down()` |
| `thermal` | `correct()` |

These stay out on purpose:

- **What an integration does on unload.** hikvision_next resets the notification host when it
  is removed. That belongs to the integration: aiohikvision gives it `set_alarm_server()`.
- **What loses something, by Hikvision's CGI.** On a camera of before ISAPI, restoring the factory
  settings, updating the firmware, formatting a disk, and changing its accounts, network or mail
  have no method of their own: `device.link` sends them by the path of ISAPI, under its name in CGI.
  Hikvision ended CGI in its IP cameras in June 2022
  ([official notice](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf)).
- **PSIA** (`/PSIA/…`), the API CGI came from. None of the seven projects calls it. If your device
  has nothing newer, [open an issue](https://github.com/webysther/aio-hikvision/issues).
- **Hikvision's SDK**, which the add-on bundles: aiohikvision reaches the same over ISAPI and
  SIP, in Python, under MIT. For a device that answers on the SDK's port only (8000), the same
  ISAPI requests travel through it (`aiohikvision[sdk]`), without any file of the SDK.
- **The video, the messages and the alarm areas of Hik-Connect for Teams.** Through that product,
  the official one, ISAPI requests are relayed and nothing else; the cloud of the app has them.

Some features are only on level 2: the snapshot size, the notification host, holidays and
arming an input. If integrations need them often, each could get a level-3 verb.
