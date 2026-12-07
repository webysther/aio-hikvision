# aiohikvision

**English** · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

Talk to Hikvision cameras, recorders and door stations from asyncio. Typed and only the parts you install.

```sh
pip install "aiohikvision[isapi]"
```

Python 3.13 or newer.

## First steps

Connect, and ask the device what it is:

```python
import asyncio
import os

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        print(hik.name, "·", hik.model, hik.firmware)


asyncio.run(main())
```

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915
```

`connect` reads the device once, with GET only: nothing on it changes. Everything that
follows starts from `hik`.

## A picture and a stream

Every camera of the device takes a picture and gives its RTSP address:

```python
import asyncio
import os
from pathlib import Path

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        camera = hik.camera
        Path("picture.jpg").write_bytes(await camera.snapshot())
        print(await camera.stream_url(credentials=False))


asyncio.run(main())
```

```text
rtsp://192.0.2.10:554/Streaming/Channels/101
```

Both take the main stream; `camera.snapshot(StreamKind.SUB)` takes the sub stream, a
smaller picture. A camera or a door station has one camera, `hik.camera`; a recorder
has one per channel, `hik.cameras`. `await hik.channels()` says where each comes from:
the camera a recorder reaches (`channel.name`, and `channel.online` now), or the
device's own (`channel.local`).

## What it supports

`hik.kind` says what the device is, and `hik.supports` what it can do:

```python
import asyncio
import os

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        print(hik.kind, hik.supports)
        for camera in hik.cameras:
            print(camera)


asyncio.run(main())
```

```text
door_station Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102>
```

`None` in `Supports` means the device did not say.

## Its events

`hik.events` says which events the device notifies, and follows them as they turn on and
off:

```python
import asyncio
import os

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        print(", ".join(map(str, hik.events.sources)))
        async for source, state in hik.events.watch():
            print(source, "on" if state.active else "off")


asyncio.run(main())
```

```text
io 1, vmd 1, tamperdetection 1, diskfull 1, diskerror 1, nicbroken 1, ipconflict 1, …
vmd 1 on
vmd 1 off
```

An event the device stops posting turns off after 5 seconds: many never say when they
end. An integration runs `hik.events.run()` as a task of its own and subscribes each
entity, `hik.events.subscribe(entity.update, source)`, which then reads
`hik.events.state(source)`. A device without events has `hik.events` None.

The alert stream serves one client at a time on some devices (a door station whose stream a
recorder holds refuses the rest). Such a device can also post its events to a notification
host: `hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))` points one of
its slots at a server and reads it back, and the server hands each post to
`hik.events.push(body, content_type)`, which changes the same states and tells the same
subscribers, with or without the stream.

## What it switches

A camera says which detections it runs, and switches them; the device lists its alarm
inputs and relay outputs:

```python
import asyncio
import os

import aiohikvision
from aiohikvision import Detection


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        detections = await hik.camera.detections()
        print(", ".join(f"{detection} {'on' if on else 'off'}" for detection, on in detections.items()))
        print(", ".join(map(str, hik.ports)))
        # await hik.camera.switch(Detection.MOTION, on=False)
        # await hik.set_output(hik.ports[-1], on=True)


asyncio.run(main())
```

```text
motion on, line_crossing off, intrusion off, region_entrance on, region_exiting off
input 1, output 1
```

`await hik.io_states()` says which inputs are alarmed and which outputs on,
`await hik.disks()` what the device records on, and `await hik.reboot()` restarts it.
A camera also has its recordings (`recorded_days()`, `recordings(start, end)`,
`download()`), the settings of its picture as its capabilities describe them
(`image()`, `set_image()`), its privacy mask, and PTZ (`presets()`, `goto()`, `move()`,
`stop()`, and `step()` to nudge it).

## Live video

`camera.live()` plays a stream over RTSP (with [PyAV](https://pyav.basswood-io.com/), the
FFmpeg that Home Assistant already ships) and hands it on, not decoded, as a browser's
[WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) decoders take it:

```python
import asyncio
import os

import aiohikvision
from aiohikvision import DecoderConfig, VideoChunk


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik, hik.camera.live() as view:
        async for item in view:
            match item:
                case DecoderConfig():
                    print("decode", item.codec)
                case VideoChunk(keyframe=True):
                    print("key picture,", len(item.data), "bytes")
                    break


asyncio.run(main())
```

```text
decode avc1.42c00a
key picture, 639 bytes
```

Hand them to the browser as they come: a `DecoderConfig` is `decoder.configure({codec})`,
and each `VideoChunk` an `EncodedVideoChunk` (`type` key or delta, `timestamp` in
microseconds, `data` in Annex B). Every codec a camera offers that a browser decodes plays:
H.264, H.265 (where the browser decodes it: ask `VideoDecoder.isConfigSupported`), and MJPEG,
whose chunks are JPEG pictures (codec `jpeg`). `live(audio=True)` adds the sound: an
`AudioConfig`, then `AudioChunk`s for an `AudioDecoder` (G.711, AAC or Opus).

The viewers of a stream share one RTSP session, which ends 10 seconds after the last
one leaves: a device serves only a few. A new viewer starts at once, from the last key
picture.
`python -m aiohikvision live <address>` plays a stream for 10 seconds from a terminal, and
says how it came: its codec, how long the first picture took, the pictures a second.

## When something does not work

Make the report of your device, and send it to us:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

It asks for the password, prints what the library makes of the device, and writes a
file. The file holds the device's answers, **anonymized** (no account, address, serial
or names), and the lines marked `!` are what the library is missing for it. Read it,
then [open a device report](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
and attach it: it becomes a test, and support for your model.

For the debug log, turn on the `aiohikvision` logger:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

It says once how the device was recognised, its streams, and each request that fails,
and nothing for the requests that work.

## Going further

### Three levels

The library is built in three levels, like the constructs of the
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). Each level is made of
the one below, answers more with less code, and is less flexible; when one is not
enough, go down:

| Level | What | Way down |
|---|---|---|
| 3 | `aiohikvision.connect()` → `Hikvision`, `Camera`, `Supports`: the questions an integration asks | `hik.device` |
| 2 | `Device`: identity, capabilities, the rules of each model and firmware, one service per domain (`device.streaming`) | `device.link` |
| 1 | `IsapiLink` and the parsers: one ISAPI document at a time, in full | |

```python
import asyncio
import os

import aiohikvision
from aiohikvision import Domain


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        print(hik.supports.ptz)  # level 3: the answer
        print(hik.device.capabilities.support(Domain.PTZ))  # level 2: present, absent or unknown
        print(await hik.device.link.read_text("/ISAPI/System/time"))  # level 1: the document


asyncio.run(main())
```

### How devices differ

Devices differ by model, and by firmware of the same model: a DS-KD8003 plays the sound
of a call slowly unless each RTP packet carries 40 ms. Each difference is a behaviour,
set by rules of model and firmware (`KNOWN_RULES`, each with where it was seen). For a
device the library does not know yet, give your own rules:

```python
import asyncio
import os

import aiohikvision
from aiohikvision import BehaviourPatch, Match, PacketTime, Rule, VersionRange

RULES = [
    Rule(
        Match(model="DS-KD9403*", firmware=VersionRange.parse(">=2.2,<2.3")),
        BehaviourPatch(talk_packet=PacketTime.MS_40),
    )
]


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"], rules=RULES
    ) as hik:
        decision = hik.device.resolved.decisions["talk_packet"]
        print(hik.device.behaviours.talk_packet, "decided by", decision.source)


asyncio.run(main())
```

```text
40ms decided by rule
```

`overrides=BehaviourPatch(...)` wins over every rule.

## Door stations

### Doors and speaker

A door station has `hik.door_station`: it opens the doors, says what the door station
has, and plays sound through its speaker outside a call:

```python
import asyncio
import os

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"], os.environ["DEVICE_USERNAME"], os.environ["DEVICE_PASSWORD"]
    ) as hik:
        door = hik.door_station
        print("Doors:", door.info.doors, "Speaker:", door.info.talk)
        print("VoIP line:", await door.read_voip_line())  # the server it registers with
        # await door.open_door(1)  # opens the lock of door 1


asyncio.run(main())
```

`await door.read_overview()` reads what the home page of its web page shows: its persons,
cards, fingerprints and access log entries, each `Capacity(used, total)`; whether its wired
network is connected and it is online on Hik-Connect; and the door stations and indoor
stations linked to it, `LinkedDevices(online, offline)`. What it does not answer is None.

### Its calls, over SIP

A door station calls over SIP (`pip install "aiohikvision[sip]"`): the library is the
server of its VoIP line and answers, refuses or hangs up its calls
([why SIP](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md)):

```python
import asyncio
import os

from aiohikvision import Call, CallServer, CallState, PacketTime, Registrar, SipPeerProfile, Transport


async def main() -> None:
    door_ip = os.environ["DOOR_IP"]  # the address its SIP packets come from
    transport = Transport(local_addr=("0.0.0.0", 5060), allowed_hosts={door_ip})
    tasks: set[asyncio.Task[object]] = set()

    def changed(call: Call) -> None:
        print(call.state.value, call.callee, call.end_reason)
        if call.state is CallState.RINGING:
            # Refuse it: the door shows "busy". calls.answer(call.id) would answer
            task = asyncio.get_running_loop().create_task(calls.reject(call.id))
            tasks.add(task)
            task.add_done_callback(tasks.discard)

    calls = CallServer(
        transport,
        advertise=os.environ["MY_IP"],  # this machine's address, as the door reaches it
        on_change=changed,
        registrar=Registrar(),
        # A DS-KD8003 plays 20 ms packets slowly: SipPeerProfile.of(hik.device.behaviours) says so
        profiles={door_ip: SipPeerProfile(PacketTime.MS_40)},
    )
    await calls.start()
    try:
        await asyncio.sleep(600)
    finally:
        await calls.stop()


asyncio.run(main())
```

During an answered call, `call.push(frame)` sends your microphone to the door (G.711,
in the packets of its profile), and `CallServer(on_audio=...)` hands on the door's
sound ([why](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md)).
`rtp_parser` chooses what reads its RTP: `RtpParser.STDLIB` (the default, the standard
library) or `RtpParser.AIORTC` (aiortc's parser, with the `video` extra). Their values are
strings, so an application can offer the choice as an option.
To receive the door's H.264 picture over that call instead of RTSP, set
`video=VideoAnswer.RECEIVE` (every call) or answer with `answer(call_id,
video=VideoAnswer.RECEIVE)` (that call), and choose what receives it:
`video_source=VideoSource.AIORTC` (the default, the `video` extra) or `VideoSource.PYAV`
(PyAV only, the `rtsp` extra). Read it with `async with call.watch() as view`, as a viewer of
a `LiveHub` (`DecoderConfig`, then `VideoChunk`s from the last key picture, ending with the
call), or take every item with `on_video(call, item)`. A video that cannot start leaves the
call answered without it (`call.receives_video`).
`scripts/door_server.py` runs the library as the server of a real door station, from
a terminal. What the door station does, measured, is in
[docs/DEVICE_FINDINGS.md](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md):
point its VoIP line at your server, and set its SIP audio to G.711 only.

## What it covers, and migrating to it

| Part | Today |
|---|---|
| Who a device is, what it supports, its cameras, pictures and streams | Available |
| Rules of model and firmware, the device report, the debug log | Available |
| Door stations: doors, inputs and outputs, settings, speaker, calls over SIP | Available |
| Events: which a device notifies, their state, the alert stream | Available |
| Recorders: a camera per channel, its name, the relayed picture of a channel | Available |
| Detections and their switches, alarm inputs and relay outputs, disks, reboot; holidays, alarm servers and protocols (level 2) | Available |
| Recordings (days, search, download), picture settings, privacy mask, PTZ | Available |
| Live video for the browser (H.264, H.265, MJPEG for WebCodecs; shared RTSP sessions) | Available |

aiohikvision aims to be the one library the Hikvision projects of Home Assistant need.
These guides map what each one uses to aiohikvision, with the code before and after:

- [from pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md), the `hikvision` integration of Home Assistant core;
- [from the ISAPI client of hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md);
- [for the intercom projects](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md) of Home Assistant.

## Extras

Each part is an extra; the default install has no dependency, and a part used without
its extra raises `MissingExtra`, which says what to install.

| Extra | Installs | For |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | the devices over ISAPI: everything above but the calls |
| `rtsp` | av (PyAV) | live video (`camera.live()`, `LiveHub`); the video of a call read with PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | the calls of door stations |
| `rtp` | audioop-lts | RTP and G.711: the sound of calls |
| `scrambling` | cryptography | encrypted program streams of recordings |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | the video of a call, received with aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` needs PyAV only); aiortc's RTP parser (`RtpParser.AIORTC`) |
| `all` | everything | |

## Development

```sh
uv sync
uv run pytest --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

The tests never reach a device: they run against doubles of the measured ones
(`tests/fakes`), with anonymized answers. To try a real one, copy `.env.example` to `.env`
(git ignores it), fill in its address and account, and run `uv run pytest -m device -s`:
those tests only read (any request that could change the device fails before it leaves), and
print what they measured. The examples above read the same variables: `set -a; . ./.env; set +a`
exports them to your shell.

## License

MIT, except the parts derived from
[Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge), by yannik2480 and its
contributors, which keep its
[Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE)
and were changed for this library: the ISAPI layer (`aiohikvision.isapi.wire`), the
digest authentication (`aiohikvision.auth.digest`), what came from its device model
(`aiohikvision.services.settings` with `aiohikvision.models.settings`, the parts of
`aiohikvision.services.intercom` that read capabilities and the access log,
`aiohikvision.services` `.write`, `.health`, `.linkage`, `.scrambling`, `.privacy`, the
motion regions of `.detections` and the recordings' clock of `.media`, the PTZ moves of
`aiohikvision.models.media`, `aiohikvision.parsers.ids` and `.vocabulary`,
`aiohikvision.media.program_stream`), and, in the tests, the fake ISAPI device
with its answers (`tests/fakes/isapi.py`, `tests/fakes/fixtures`) and the tests of
`aiohikvision.isapi` and of those services. Hikvision is a trademark of its owner; this project is not
affiliated with it.
