# Migrating from the Hikvision Doorbell add-on to aiohikvision

For people who run or extend the Hikvision Doorbell add-on of
[Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) 3.0.37 and want to
write their own integration or script in Python instead. The add-on's code is
MIT-licensed; the Hikvision SDK it bundles is proprietary.

The two reach a device differently:

| | The add-on | aiohikvision |
|---|---|---|
| Protocol | Hikvision's SDK, port 8000, with ISAPI tunnelled through it | ISAPI over HTTP, port 80 or 443; or through port 8000, without the SDK (`[sdk]`) |
| A visitor's ring | The SDK's alarm channel, or a poll of the call status | The door station calls your machine over SIP; or the same alarm channel, with `[sdk]` |
| Talking | The SDK's voice channel | ISAPI two-way audio, the SIP call, or the same voice channel, with `[sdk]` |
| Runs on | amd64 and aarch64, with the SDK's libraries | Wherever Python runs |
| Gives you | Entities over MQTT, for Home Assistant or anything else that speaks MQTT | Python objects: entities are yours to make |
| Depends on Home Assistant | No: it runs by itself, next to an MQTT broker | No: it imports nothing of it |

**Keep the add-on if you want it to stand on its own.** That is what its MQTT is for: it works
without Home Assistant, keeps running while Home Assistant restarts, and any program that speaks
MQTT can use it. aiohikvision is the part underneath: it has no MQTT, and a program as
independent as the add-on can be written with it, without the SDK's libraries.

Moving is worth it for a door station and for an indoor station. Ringing an indoor station,
sending it a notice, and hearing the SOS and smart lock alarms as they happen go through port
8000, as with the add-on: see [through port 8000](#through-port-8000). Little
[has no equivalent](#what-has-no-equivalent).

> [!TIP]
> aiohikvision is a library, not an add-on. If you only want your door station to ring
> in Home Assistant, the integration
> [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station)
> is made with it, without MQTT.

The indoor station (`hik.indoor_station`) is newer than aiohikvision 0.2.11: it comes
with the next release.

## Install and connect

```sh
pip install "aiohikvision[isapi,sip]"
```

`[isapi]` is the device itself; `[sip]` adds the calls.

**Before.** The add-on's options:

```yaml
doorbells:
  - name: Front door
    ip: <door-ip>
    port: 8000
    username: <username>
    password: <password>
```

**After.** The same account, on the port of the web page: leave `port` out when it is 80.
If the device's web page opens in a browser, the library can most likely reach it.

```python
import asyncio
import os

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        print(hik.name, hik.model, hik.firmware, hik.kind)
        if door := hik.door_station:
            print("Doors:", door.info.doors)
        if indoor := hik.indoor_station:
            print("Relays:", indoor.info.relays, "Scenes:", indoor.info.scenes)


asyncio.run(main())
```

The kind of device is found, not configured: `hik.door_station` and `hik.indoor_station`
are None on the other kind. Connect to several devices with one `connect()` each.

## The door: open it, see it, change it

**Before.** Entities and buttons over MQTT, or lines of `hassio.addon_stdin`:

```yaml
action: hassio.addon_stdin
data:
  addon: aff2db71_hikvision_doorbell
  input: unlock front_door 1
```

**After.**

```python
async def visit(hik) -> None:
    door = hik.door_station
    await door.open_door(1)
    picture = await hik.camera.snapshot()
    print(len(picture), "bytes;", await door.call_status())
```

Volumes, the button's light and the rest are settings. Read the ones the device offers,
then write one:

```python
async def mute(hik) -> None:
    door = hik.door_station
    settings = {setting.key: setting for setting in await door.read_settings()}
    if speaker := settings.get("output_volume"):
        await door.write_setting(speaker, 0)
    if light := settings.get("button_backlight"):
        await door.write_setting(light, "auto")
```

The library keeps no state for "unmute": read the volume before you change it, with
`door.read_setting_values()`.

## A visitor rings

The add-on listens on the SDK's alarm channel, and polls the call status on firmware that
no longer rings there (3.7.x, by its documentation). With aiohikvision the door station
*calls* you: your machine is the SIP server of its VoIP line, and can answer the call.

Set it up once, in the door station's web page or with the library. It is a write, and
replaces the SIP server the line had, such as an Asterisk:

```python
async def ring_here(hik, my_address: str) -> None:
    door = hik.door_station
    print("Now:", await door.read_voip_line())
    await door.point_voip_line(my_address, 5060)
    await door.ring_voip_first()
```

In the door station's web page, leave only G.711 among its SIP audio codecs.

Then run the server. This script answers the first ring, hangs up after ten seconds, and
refuses the others:

```python
import asyncio
import os

from aiohikvision import Call, CallServer, CallState, PacketTime, Registrar, SipPeerProfile, Transport


async def main() -> None:
    door_ip = os.environ["DOOR_IP"]
    rings: asyncio.Queue[Call] = asyncio.Queue()

    def changed(call: Call) -> None:
        print(call.state, call.end_reason or "")
        if call.state is CallState.RINGING:
            rings.put_nowait(call)

    calls = CallServer(
        Transport(local_addr=("0.0.0.0", 5060), allowed_hosts={door_ip}),
        advertise=os.environ["MY_IP"],  # this machine, as the door station reaches it
        on_change=changed,
        registrar=Registrar(),
        # What a DS-KD8003 wants; SipPeerProfile.of(hik.device.behaviours) for any model
        profiles={door_ip: SipPeerProfile(PacketTime.MS_40)},
    )
    await calls.start()
    try:
        first = await rings.get()
        await calls.answer(first.id)
        await asyncio.sleep(10)
        if first.state is CallState.ANSWERED:
            await calls.hangup(first.id)
        while True:
            call = await rings.get()
            await calls.reject(call.id)  # the door station says "busy"
    finally:
        await calls.stop()


asyncio.run(main())
```

Without SIP, `await door.call_status()` every few seconds is the add-on's
`call_state_poll`: it tells `CallStatus.RINGING`, and cannot answer. The command that the
add-on's answer, reject and hang up buttons send first (`callSignal`) is one a door station
accepts and ignores, at least a DS-KD8003: the library has it for indoor stations only.

| The add-on's call state | aiohikvision |
|---|---|
| `ringing` | `CallState.RINGING` |
| `onCall`, when polled | `CallState.ANSWERED` |
| `dismissed` | `CallState.ENDED`, with why in `call.end_reason` |
| `idle` | no call: `calls.current(door_ip)` is None |

## Talk, and play a sound

**Before.** The broadcast button plays a file or an address, whatever its format.

**After.** The speaker takes G.711 at 8 kHz; `aiohikvision.media.g711` (which `[sip]`
installs) encodes it from 16-bit mono sound.

```python
from aiohikvision import TalkEnd
from aiohikvision.media import g711


async def chime(hik) -> None:
    talk = await hik.door_station.talk(lambda reason: print("ended:", reason))
    law = g711.PCMU if talk.codec == "G.711ulaw" else g711.PCMA
    await talk.play(g711.encode(g711.tone(880, 0.5), law))
    await talk.close(TalkEnd.STOPPED)
```

Decode an MP3 with a library of your choice, such as PyAV. In an answered SIP call the
speaker belongs to the call: send 20 ms frames with `call.push(frame)`, and hear the
visitor with `CallServer(on_audio=…)`.

## Who opened the door, and its alarms

**Before.** The `acs_alarm` triggers, as the SDK sends them.

**After.** The access log, read every few seconds. The first read only marks where it
stands.

```python
import asyncio


async def watch_door(hik) -> None:
    while True:
        for event in await hik.door_station.read_access_events():
            print(event.kind, event.door, event.time)
        await asyncio.sleep(10)
```

With `sdk=True` they come as they happen, as with the add-on: see [through port 8000](#through-port-8000).

| The add-on's trigger | `event.kind` |
|---|---|
| `minor_legal_card_pass` | `AccessKind.CARD` |
| `minor_face_verify_pass`, `minor_fingerprint_compare_pass` | `AccessKind.FACE`, `FINGERPRINT` |
| `minor_door_button_press` | `AccessKind.EXIT_BUTTON` |
| `minor_remote_open_door` | `AccessKind.REMOTE` |
| `minor_door_open_abnormal`, `minor_door_open_timeout` | `AccessKind.FORCED_OPEN`, `OPEN_TOO_LONG` |
| `minor_host_desmantle_alarm` | `AccessKind.TAMPER` |
| `minor_stress_alarm` | `AccessKind.DURESS` |

An event does not say who passed: names and card numbers are personal data. Motion comes
from the alert stream, which also says when it ends:

```python
async def motion(hik) -> None:
    if hik.events is None:
        return
    async for source, state in hik.events.watch():
        if source.kind == "motion":
            print("motion" if state.active else "still")
```

## Persons, cards and door passwords

```python
async def let_in(hik) -> None:
    door = hik.door_station
    for person in await door.people.persons():
        print(person.employee_no, person.doors, person.validity)
    await door.people.set_person("3", "Visitor", doors=(1,))
    await door.people.add_card("3", "<card-number>")
    await door.people.remove_person("3")  # and their cards
    print([password.name for password in await door.read_door_passwords() if password.configured])
    await door.set_door_password("public4", "<4 to 6 digits>", lock=1, alias="Gate")
    await door.remove_door_passwords("public4")
```

Check the first three door passwords (`public1` to `public3`) the add-on saved: it numbers
them one place further than a DS-KD8003 does.

## An indoor station

**Before.** The scene, alarm, relay and call buttons.

**After.**

```python
from aiohikvision import Scene


async def leave(hik) -> None:
    indoor = hik.indoor_station
    await indoor.set_scene(Scene.OUT)
    await indoor.set_alarm(armed=True)
    await indoor.set_relay(0, on=True)
    print(await indoor.read_scene(), await indoor.read_alarm(), await indoor.read_relays())


async def pick_up(hik) -> None:
    indoor = hik.indoor_station
    await indoor.answer_call()
    await indoor.open_door(1)
    await indoor.hang_up()
```

## Errors

The add-on raises `SDKError` with the SDK's number, and mostly logs it. Every error of the
device is an `aiohikvision.HikvisionError`: `BadCredentials` and `LockedOut` for the
account, `Forbidden` for a privilege it lacks, `Unreachable` for a device that is down,
`Unsupported` for what it does not have, `DeviceRejected` for what it refuses. The calls
raise `CallError`, and the speaker `TalkError`.

`await hik.check()` raises when the device does not answer: it replaces the online sensor.

## Advanced: any other request

The text of the ISAPI request entity (`GET /ISAPI/System/deviceInfo`) is a call of the
link, without the SDK:

```python
async def request(hik) -> str:
    reply = await hik.device.link.call("GET", "/ISAPI/System/deviceInfo")
    return reply.text
```

## Through port 8000

What the add-on does with the SDK alone, the library does in Python with `aiohikvision[sdk]` and
`sdk=True`. Reads, snapshots, changes, talking and `hik.events` work on the same connection.

```python
from aiohikvision.sdk.alarms import IntercomNotice, IntercomRecord, NoticeCode


async def ring_and_tell(hik, picture: bytes) -> None:
    indoor = hik.indoor_station
    await indoor.notify("Front door", "A parcel", picture=picture)
    async with indoor.ring(floor=2, room=3) as ring:
        print(await ring.wait(60))  # what the household did


async def listen(hik) -> None:
    async with hik.door_station.alarms() as alarms:
        async for alarm in alarms:
            match alarm:
                case IntercomNotice(code=NoticeCode.SOS):
                    print("SOS at", alarm.time)
                case IntercomRecord(door=door) if door is not None:
                    print("door", door, "opened:", alarm.access)
```

Connect with `aiohikvision.connect(host, username, password, sdk=True)`. Three things to know:

- Ringing, notices and talking this way were compared with what the SDK sends, and not tried on a
  real device yet: the log says so the first time, and we would like to hear how it went.
- An access controller's events (`AccessRecord`: `alarm.access`, `alarm.door`, `alarm.card`,
  `alarm.employee`, `alarm.picture`) and the add-on's `isapi_alarm` (`DocumentAlarm`: `alarm.event`) are
  read as the SDK reads them, and no device sent us one yet. `AlarmChannel(hik.device.link)`, of
  `aiohikvision.sdk.alarms`, listens to a device that is no door station.
- A door station may send alarms and door openings of hours ago, even of the day before, among the
  new ones: look at `alarm.time` before acting on one. `hik.events` drops a ring of before it
  connected.

Prefer HTTP for a device that has it, and update its firmware first: Hikvision no longer
recommends its SDK for new projects.

## As one more extension of an indoor station

**Before.** Asterisk, as the add-on's guide says, with `hikvision_register.py`.

**After.** The call server itself. Add the extension on the indoor station first, as that guide does in
iVMS-4200: number 5, serial number `Q12345678`.

```python
from aiohikvision import CallServer, Transport, indoor_extension


async def join(indoor_ip: str, password: str, my_ip: str, changed) -> CallServer:
    calls = CallServer(Transport(local_addr=("0.0.0.0", 5060)), advertise=my_ip, on_change=changed)
    await calls.start()
    calls.register(indoor_extension(indoor_ip, password))
    return calls  # changed(call) hears each ring: calls.answer(call.id), calls.send_digit(call.id, "#")
```

Keep port 5060: an old indoor station sends its calls there whatever the extension says. With an
Asterisk of your own, register with it instead: `ExtensionAccount(server, "200", password)`. This was
tested against a double, not on an indoor station yet: we would like to hear how it goes.

## What has no equivalent

These are the integration's to make, not the library's: the MQTT entities and their
discovery, the device triggers, the `stdin` commands, the snapshot files, and replaying
the last event after a restart.

<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->

## Reference: every feature, before and after

The rows come from tests that run the project's own client and aiohikvision against the same fake
device, and compare what they read and write. Those without such a test are [listed at the end](#not-compared-by-a-test).
They describe the library in the same commit as this page: what the
[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.

### Connection

| Feature | Before | After |
|---|---|---|
| Raw ISAPI request | the text `GET /ISAPI/System/deviceInfo` written in its ISAPI entity | `await hik.device.link.call("GET", "/ISAPI/System/deviceInfo")` (`.text`) |

### The device

| Feature | Before | After |
|---|---|---|
| Name, model, serial, firmware | `doorbell.get_device_info()`, the parsed document | `hik.name`, `hik.model`, `hik.serial`, `hik.firmware` |
| Reboot | the reboot button (`doorbell.reboot_device()`) | `await hik.reboot()` |

### Cameras and streams

| Feature | Before | After |
|---|---|---|
| Snapshot | the snapshot button (`doorbell.take_snapshot()`, saved as a file) | `await hik.camera.snapshot()`, the JPEG's bytes |
| Snapshot at a given size | `doorbell.take_snapshot()`, always 1280x720 | `await hik.device.streaming.snapshot(width=1280, height=720)` |

### Door and indoor stations

| Feature | Before | After |
|---|---|---|
| A visitor rings | the call state sensor turns `ringing`, and the ring event | `CallServer(transport, advertise=..., on_change=changed)`: `changed(call)` with `call.state` `CallState.RINGING` |
| Call status | the call status button, or its poll (`CallStatus.status`) | `await hik.door_station.call_status()` (`CallStatus.IDLE`, `RINGING`, `ON_CALL`) |
| The device of the call | the caller info button (`CallerInfo`, as the device writes it) | `await hik.door_station.read_caller()` (`building`, `unit`, `floor`, `zone`, `device_number`, `device_type`, `locks`, `status`) |
| Answer, reject, hang up | the answer, reject and hang up buttons of an indoor station | `await hik.indoor_station.answer_call()`, `await hik.indoor_station.reject_call()`, `await hik.indoor_station.hang_up()` |
|  | the same buttons of a door station | `await calls.answer(call.id)`, `await calls.reject(call.id)`, `await calls.hangup(call.id)`, `calls` being the `CallServer` the door station calls |
| Open a door; how many doors | the door's switch (`doorbell.unlock_door(0)`) | `await hik.door_station.open_door(1)` |
|  | the door's switch of the indoor station | `await hik.indoor_station.open_door(1)` |
|  | `doorbell.get_num_outputs()` | `hik.door_station.info.doors`, their numbers |
| A door station's motion alerts | the motion detection event and device trigger | `async for source, state in hik.events.watch()`, with `source.kind` "motion", over HTTP or through port 8000 |
| Speaker and talk volumes | the mute and unmute buttons (volume 0, then the one before) | `await door.write_setting(setting, 0)`, of the `output_volume` of `await door.read_settings()` |
| Call button backlight | the backlight mode of its select entity | `await door.write_setting(setting, "on")`, of the `button_backlight` of `await door.read_settings()` |
| Talk through the door's speaker, and play a sound on it | the broadcast button (`doorbell.start_voice_forwarding(path)`) | `talk = await door.talk(on_end)`, then `await talk.play(sound)` or `talk.send(frame)`; in an answered call, `call.push(frame)`. It goes over HTTP, or over the port's own voice with `connect(..., sdk=True)` |
| Access events: card, password, exit button, remote, held or forced open, tamper | the trigger's name (`major_event minor_legal_card_pass`) | `acs_code(major, minor).name`, of `aiohikvision.parsers.acs_codes` |
|  | an `acs_alarm` trigger | `await door.read_access_events()` (`event.kind`: `AccessKind.CARD`, `EXIT_BUTTON`, `FORCED_OPEN`…) |
|  | an `acs_alarm` trigger, with its `employee_id` and `card_no` | `async for alarm in alarms` of `AlarmChannel(hik.device.link)` (`alarm.access`, `alarm.door`, `alarm.card`, `alarm.employee`, `alarm.picture`), or `hik.events` without who it was, through port 8000 (`connect(..., sdk=True)`) |
| Face and fingerprint passes; intercom alarms (hijacking, SOS, smart lock, fire input…) | an `acs_alarm` trigger (`minor_face_verify_pass`) | `await door.read_access_events()` (`event.kind`: `AccessKind.FACE`, `FINGERPRINT`, `DURESS`, `FIRE_INPUT`, `MODULE_TAMPER`…) |
|  | a `video_intercom_alarm` trigger (`sos`, `smart_lock_door_prying_alarm`, `smart_lock_low_battery_alarm`…) | `async with door.alarms() as alarms`, then `async for alarm in alarms` (`alarm.code`: `NoticeCode.SOS`, `LOCK_FORCED`, `LOCK_LOW_BATTERY`…), through port 8000 (`connect(..., sdk=True)`) |
| Persons and their cards: read, add, change, remove | the users sensor | `await door.people.persons()`, `await door.people.cards()` |
|  | the form of its entities, and the save button | `await door.people.set_person("3", "Visitor", doors=(2,))`, `await door.people.add_card("3", "…")` |
|  | the form of its entities, loaded with a person, and the save button | `await door.people.set_person("2", "Renamed", doors=(2,), validity=Validity(begin, end))` |
|  | the delete button | `await door.people.remove_person("2")` |
| Door passwords: which are set, set one, remove | the door password sensor | `await door.read_door_passwords()` |
|  | the save button of the passwords | `await door.set_door_password("public4", "246810", lock=1, alias="Gate")` |
|  | the delete button of the passwords | `await door.remove_door_passwords("public4")` |
| Whether the device answers | the online state sensor (option `online_sensor`) | `await hik.check()`, which raises `Unreachable`; `hik.events.connected` while the alert stream runs |
| Ring an indoor station | `doorbell.send_call_to_device(floor, room, building, unit)` | `async with hik.indoor_station.ring(floor=2, room=3) as ring`, then `await ring.wait(60)`, through port 8000 (`connect(..., sdk=True)`) |
| A notice, with text and a picture, on an indoor station | the send notice button (`doorbell.send_notice(text, image)`) | `await hik.indoor_station.notify("Front door", "A parcel", picture=jpeg)`, through port 8000 (`connect(..., sdk=True)`) |
| An indoor station's scene (at home, out, asleep, custom) | the at home, go out, go to bed and custom buttons | `await hik.indoor_station.set_scene(Scene.OUT)` (`AT_HOME`, `ASLEEP`, `CUSTOM`); `await hik.indoor_station.read_scene()` reads it |
| An indoor station's alarm on and off, and its state | the set up and close alarm buttons | `await hik.indoor_station.set_alarm(armed=True)`; `await hik.indoor_station.read_alarm()` reads it |
| An indoor station's relays | the relay's switch (`doorbell.unlock_com(0)`, `doorbell.lock_com(0)`) | `await hik.indoor_station.set_relay(0, on=True)`; `hik.indoor_station.info.relays` has their numbers, from 0 |
| Register as an extension of an indoor station's SIP server (its Asterisk guide) | `hikvision_register.py` with an Asterisk behind it, as its guide says | `extension = calls.register(indoor_extension(address, password))`, `calls` being a `CallServer`: the calls of the indoor station ring there, and `calls.send_digit(call.id, "#")` presses the key that opens the door |

### What changes when you move

Where the same call does not give the same thing:

- **A visitor rings**: the door station must call the library: its VoIP line points at this machine (`await door.point_voip_line(server, port)`), where the SDK's alarm channel only listens. Through port 8000 (`connect(..., sdk=True)`) the library listens too: `hik.events` has the `doorbell` event, which tells of the ring and cannot answer it.
- **Answer, reject, hang up**: a door station ignores callSignal, its calls are answered over SIP. This is by design.
- **Open a door; how many doors**: doors are numbered from 1, the add-on's from 0; and a door whose output drives no lock raises `NotALock`.
- **A door station's motion alerts**: the library also says when the motion ends.
- **Talk through the door's speaker, and play a sound on it**: the library takes G.711 sound only; decoding a file is the caller's, where the add-on reads any file or address.
- **Access events: card, password, exit button, remote, held or forced open, tamper**: the custom types, which mean what an installer chose, have no name.
- **Access events: card, password, exit button, remote, held or forced open, tamper**: the library reads the access log, so the caller asks for it every few seconds; the first read only marks where the log stands.
- **Access events: card, password, exit button, remote, held or forced open, tamper**: the number and the card stay out of the log.
- **Face and fingerprint passes; intercom alarms (hijacking, SOS, smart lock, fire input…)**: `alarm.time` says when, as a door station may send some of hours ago; over HTTP the device's log has them, read when asked (`hik.device.logs.entries(start, end)`).
- **Door passwords: which are set, set one, remove**: the add-on writes the locks as `[1]`, the library a flag per lock (`[1, 0]`), as the door station's web page does; and a password already set raises `ValueError`: remove it first.
- **Door passwords: which are set, set one, remove**: the add-on writes the first public passwords one place further, so one it saved as `public1` may be `public2` for the door station, and for the library.
- **Door passwords: which are set, set one, remove**: a DS-KD8003 numbers public1 to public3 from 5 (its capabilities have no 8); the add-on from 6.
- **Door passwords: which are set, set one, remove**: a DS-KD8003 refuses an empty password, the add-on's removal; it has a request to remove one.
- **Ring an indoor station**: the library says what the household does (`ANSWER`, `REJECT`…), and opens no voice by itself.
- **A notice, with text and a picture, on an indoor station**: the picture is bytes; reading a file or an address is the caller's.
- **Register as an extension of an indoor station's SIP server (its Asterisk guide)**: the library registers again by itself when the indoor station was away, and needs no Asterisk.

### Not compared by a test

These were matched by reading both sides, without running them together:

- **A visitor rings**: the add-on hears the ring on the SDK's alarm channel; the library is called over SIP.
- **A door station's motion alerts**: the add-on's motion sensor is fed by the SDK's alarm channel.
- **Talk through the door's speaker, and play a sound on it**: the add-on talks through the SDK's voice channel (NET_DVR_StartVoiceCom).
- **Whether the device answers**: the add-on's online sensor is the SDK's exception callback.

<!-- reference: end -->
