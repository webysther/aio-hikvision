<div align="center">

# aiohikvision

**English** · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![tests: 4400+](https://img.shields.io/badge/tests-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision#quality)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

The library for Hikvision: all devices and protocols, no compromise.

```sh
pip install "aiohikvision[all]"
```

| Built on it                                                                                          | In Home Assistant                                      |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | Cameras, recorders and door stations                   |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | Virtual indoor station of a door station |

It also covers [every feature of more than 10 projects](https://github.com/webysther/aio-hikvision#why-another-project).

## Contents

- [What it reaches](https://github.com/webysther/aio-hikvision#what-it-reaches)
- [First steps](https://github.com/webysther/aio-hikvision#first-steps)
  - [A picture and a stream](https://github.com/webysther/aio-hikvision#a-picture-and-a-stream)
  - [What it supports](https://github.com/webysther/aio-hikvision#what-it-supports)
  - [Its events](https://github.com/webysther/aio-hikvision#its-events)
  - [What it switches](https://github.com/webysther/aio-hikvision#what-it-switches)
  - [Live video](https://github.com/webysther/aio-hikvision#live-video)
- [Door stations](https://github.com/webysther/aio-hikvision#door-stations)
  - [Doors and speaker](https://github.com/webysther/aio-hikvision#doors-and-speaker)
  - [Its calls, over SIP](https://github.com/webysther/aio-hikvision#its-calls-over-sip)
- [Help us cover your device](https://github.com/webysther/aio-hikvision#help-us-cover-your-device)
- [When something does not work](https://github.com/webysther/aio-hikvision#when-something-does-not-work)
- [Going further](https://github.com/webysther/aio-hikvision#going-further)
  - [Three levels](https://github.com/webysther/aio-hikvision#three-levels)
  - [How devices differ](https://github.com/webysther/aio-hikvision#how-devices-differ)
- [Everything it does](https://github.com/webysther/aio-hikvision#everything-it-does)
  - [The device: `hik`](https://github.com/webysther/aio-hikvision#the-device-hik)
  - [A camera: `hik.camera`](https://github.com/webysther/aio-hikvision#a-camera-hikcamera)
  - [Events: `hik.events`](https://github.com/webysther/aio-hikvision#events-hikevents)
  - [A door station: `hik.door_station`](https://github.com/webysther/aio-hikvision#a-door-station-hikdoor_station)
  - [An indoor station: `hik.indoor_station`](https://github.com/webysther/aio-hikvision#an-indoor-station-hikindoor_station)
  - [An alarm panel: `hik.alarm_panel`](https://github.com/webysther/aio-hikvision#an-alarm-panel-hikalarm_panel)
  - [Through the cloud: `[cloud]`](https://github.com/webysther/aio-hikvision#through-the-cloud-cloud)
  - [Calls over SIP: `[sip]`](https://github.com/webysther/aio-hikvision#calls-over-sip-sip)
  - [Live video: `[rtsp]`](https://github.com/webysther/aio-hikvision#live-video-rtsp)
  - [Level 2: `hik.device`](https://github.com/webysther/aio-hikvision#level-2-hikdevice)
  - [Errors](https://github.com/webysther/aio-hikvision#errors)
- [Extras](https://github.com/webysther/aio-hikvision#extras)
  - [The `cgi` extra](https://github.com/webysther/aio-hikvision#the-cgi-extra)
  - [The `sdk` extra](https://github.com/webysther/aio-hikvision#the-sdk-extra)
  - [The `cloud` extra](https://github.com/webysther/aio-hikvision#the-cloud-extra)
- [Other projects](https://github.com/webysther/aio-hikvision#other-projects)
  - [Why another project?](https://github.com/webysther/aio-hikvision#why-another-project)
  - [Migrating to it](https://github.com/webysther/aio-hikvision#migrating-to-it)
- [Quality](https://github.com/webysther/aio-hikvision#quality)
- [Development](https://github.com/webysther/aio-hikvision#development)

## What it reaches

| Device | | What you get |
|---|---|---|
| [Cameras](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | pictures, live video, recordings, detections, PTZ; people counted, faces, number plates, temperatures |
| [Recorders](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | the same for each camera it records, its disks and the cameras it reaches |
| [Door stations](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | doors, calls, talking, people, cards and passwords, the touch screen, the whole video intercom |
| [Indoor stations](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | its scene, alarm, relays and calls; ringing it and showing a notice on its screen |
| [Access control](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | fingerprints, faces, card readers, the weekly plans of doors and people |
| [AX PRO alarm panels](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | its partitions and zones, arming, disarming, bypassing |

Each kind in detail, how the library recognises it, the reports received and what is still unknown: [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>Tested devices (82)</summary>

| Device | Model | Firmware | Tested |
|---|---|---|---|
| Cameras | DS-2CD1047G3H-LIU | V5.11.0 | Partial |
| Cameras | DS-2CD1343G2-LIU | V5.8.10 | Partial |
| Cameras | DS-2CD1643G2-LIZSU | V5.8.10 | Partial |
| Cameras | DS-2CD20126G3-IUY | V5.8.3 | Yes |
| Cameras | DS-2CD2023G2-IU | V5.7.0 | Yes |
| Cameras | DS-2CD2046G2-IU | V5.7.17 | Partial |
| Cameras | DS-2CD2132F-IS | V5.2.5 | Partial |
| Cameras | DS-2CD2146G2-ISU | V5.7.17 | Partial |
| Cameras | DS-2CD2187G3-LIS2UY | V5.8.40 | Yes |
| Cameras | DS-2CD2346G2-ISU/SL | V5.7.23 | Yes |
| Cameras | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | Partial |
| Cameras | DS-2CD2347G3-LIY | V5.8.13 | Partial |
| Cameras | DS-2CD2366G2-ISU/SL | V5.7.13 | Partial |
| Cameras | DS-2CD2386G2-ISU/SL | V5.7.18 | Partial |
| Cameras | DS-2CD2387G2P-LSU/SL | V5.7.20 | Yes |
| Cameras | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Yes |
| Cameras | DS-2CD2425FWD-IW | V5.5.5 | Partial |
| Cameras | DS-2CD2443G0-IW | V5.6.5 | Partial |
| Cameras | DS-2CD2532F-IWS | V5.2.0 | Partial |
| Cameras | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Yes |
| Cameras | DS-2CD2T47G1-L | V5.6.820 | Partial |
| Cameras | DS-2CD2T87G2-L | V5.7.23 | Yes |
| Cameras | DS-2CD4A26FWD-IZS/P | V5.4.7 | Partial |
| Cameras | DS-I253M(C) | V5.7.3 | Yes |
| Cameras | DS-2DE3A400BW-DE | V5.8.0 | Partial |
| Cameras | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | Yes |
| Cameras | DS-2SC3Q140MY-TE | V5.7.12 | Partial |
| Cameras | DS-2SE4C425MWG-E/26 | V5.8.1 | Partial |
| Cameras | PTZ-N4MP-P | V5.8.1 | Partial |
| Cameras | DS-2TD1228-2/QA | V5.5.98 | Partial |
| Recorders | DS-7104HQHI-K1 | V3.5.37 | Yes |
| Recorders | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | Partial |
| Recorders | DS-7108N-SN/P | V3.0.13 | Partial |
| Recorders | DS-7208HQHI-K1 | V4.20.000 | Partial |
| Recorders | DS-7208HQHI-K1/E | V4.30.210 | Partial |
| Recorders | DS-7608NI-E2/A | V3.4.92 | Partial |
| Recorders | DS-7608NI-I2 | V4.31.108 | Partial |
| Recorders | DS-7608NI-I2/8P | V4.50.015 | Partial |
| Recorders | DS-7608NI-K1/8P | V4.75.206 | Partial |
| Recorders | DS-7608NI-K2 | V4.32.115 | Partial |
| Recorders | DS-7608NI-Q2/8P | V4.75.200 | Partial |
| Recorders | DS-7608NXI-I2/8P/4S | V4.1.18 | Yes |
| Recorders | DS-7608NXI-I2/8P/S | V5.04.066 | Yes |
| Recorders | DS-7608NXI-K2/8P | V4.76.015 | Partial |
| Recorders | DS-7616NI-E2/16P | V3.4.96 | Partial |
| Recorders | DS-7616NI-K2 | V4.74.210 | Partial |
| Recorders | DS-7616NI-M2/16P | V4.61.430 | Partial |
| Recorders | DS-7616NI-Q2/16P | V4.30.097 | Partial |
| Recorders | DS-7616NXI-K2 | V4.76.005 | Partial |
| Recorders | DS-7616NXI-K2(D) | V4.84.100 | Partial |
| Recorders | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | Partial |
| Recorders | DS-7932N-Z4/X(B) | V4.84.000 | Partial |
| Recorders | ERI-K104-P4 | V3.4.100 | Partial |
| Recorders | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | Partial |
| Recorders | HWN-4108MH | V4.32.110 | Partial |
| Recorders | iDS-7204HUHI-M1/E | V4.75.011 | Partial |
| Recorders | iDS-7204HUHI-M1/FA/A | V4.26.120 | Partial |
| Recorders | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | Partial |
| Recorders | iDS-7208HUHI-M1/S | V4.26.131 | Partial |
| Recorders | N46PCK | V4.30.216 | Partial |
| Recorders | NVR-104MH-C/4P | V4.83.006 | Partial |
| Door stations | DS-KD-TDM | V1.0.3 | Yes |
| Door stations | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | Yes |
| Door stations | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | Yes |
| Door stations | DS-KV6113-WPE1(C) | V2.2.65 | Yes |
| Door stations | DS-KV8213-WME1(C) | V2.2.77 | Partial |
| Door stations | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | Partial |
| Door stations | VDM10-VM-POE-2.0 | V3.7.1 | Partial |
| Indoor stations | DS-KH6320-WTE1 | V2.2.20 | Partial |
| Indoor stations | DS-KH8301-WT | V1.5.1 | Partial |
| AX PRO alarm panels | DS-PHA20-P | V1.3.2 | Partial |
| AX PRO alarm panels | DS-PWA32-HG | V1.0.8 | Partial |
| AX PRO alarm panels | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Partial |
| AX PRO alarm panels | DS-PWA48-M-WB | V1.2.51 | Partial |
| AX PRO alarm panels | DS-PWA64-L-WE | V1.2.9 | Partial |
| AX PRO alarm panels | DS-PWA96-M-WB/12V | V1.2.8 | Partial |
| AX PRO alarm panels | DS-PWA96-M-WE | V1.2.9 | Partial |
| AX PRO alarm panels | DS-PWA96-M2H-WE | V1.2.88 | Partial |
| Access control | DS-K1T341AM | V3.2.30 | Partial |
| Access control | DS-K1T341M | V3.2.30 | Partial |
| Access control | DS-K1T342MFWX | V3.16.1 | Partial |
| Access control | DS-K1T343MWX | V3.14.0 | Partial |

Where each one comes from: [Tested devices](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| Way in | Extra | For |
|---|---|---|
| HTTP and HTTPS (ISAPI) | `isapi` | everything but the calls and live video |
| HTTP, before ISAPI (CGI) | `cgi` | older cameras without ISAPI: their video, picture, PTZ, motion detection and events |
| RTSP | `rtsp` | live video for browsers |
| SIP and RTP | `sip` | the calls of door stations |
| SDK | `sdk` | devices ISAPI does not reach over HTTP, ringing and notices |
| Hik-Connect | `cloud` | devices out of your network |

It does not speak ONVIF, ISUP (EHome) nor [PSIA](#the-cgi-extra), and does not search the network for devices (SADP). Part of it was never tried on a real device: [help us cover yours](#help-us-cover-your-device).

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
follows starts from `hik`; every function is listed in
[Everything it does](https://github.com/webysther/aio-hikvision#everything-it-does).

### A picture and a stream

<details>
<summary>Example</summary>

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

</details>

### What it supports

<details>
<summary>Example</summary>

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

</details>

### Its events

<details>
<summary>Example</summary>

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

</details>

### What it switches

<details>
<summary>Example</summary>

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

</details>

### Live video

<details>
<summary>Example</summary>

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

</details>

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

`door.people` holds the persons it lets in and their cards: read them, add or change a person
(their doors, and when they may open them), give or take a card. Names, card numbers and
passwords are personal data: the library never logs them, and gives no password back.
`set_door_password()` sets one of its 16 public door passwords, which open a lock from its
keypad; one already set is removed first with `remove_door_passwords()`, which the door
station accepts only with the account's password, as its web page asks for it.

### Its calls, over SIP

A door station calls over SIP (`pip install "aiohikvision[sip]"`): the library is the
server of its VoIP line and answers, refuses or hangs up its calls
([why SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)):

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
sound ([why](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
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

`CallServer(rtp_ports=range(40000, 40100))` keeps the calls on those UDP ports, for a container
without the host's network. `Registrar(passwords={"100": "…"})` asks the door station for the
password of its line. And `CallHistory` keeps the calls of the past days in a file:

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # the latest first; those older than 30 days are deleted
    print(past.started_at, past.caller, past.outcome)  # answered, rejected or missed
```

For a page to hear the door and talk to it over WebRTC, `BrowserSound` (the `webrtc` extra) answers
its offer. The sound stays the door's G.711; no server outside your network is asked anything:

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # the SDP of the page's RTCPeerConnection, and what to send back
browser.play(sound)  # each piece of on_audio
```

The other way round, the call server can be an extension of another SIP server, whose calls to it
then ring the same way. The door station stays as it is, and a Hikvision indoor station keeps ringing too:

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # extension 5 of an indoor station
extension = calls.register(ExtensionAccount(server, "200", password))  # of Asterisk, FreePBX, VoIP Stack
```

`extension.state` says whether the server took it. Indoor stations ask that you add the extension on
them first; this was tested against a double, not on a real one yet.

`scripts/door_server.py` runs the library as the server of a real door station, from
a terminal. What the door station does, measured, is in
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured):
point its VoIP line at your server, and set its SIP audio to G.711 only.

## Help us cover your device

Make the report of your device, and send it to us:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

It asks for the password, prints what the library makes of the device, and writes a
file. The file holds the device's answers, **anonymized** (no account, address, serial
or names), and the lines marked `!` are what the library is missing for it. Read it,
then [open a device report](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
and attach it: it becomes a test, and support for your model.

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
says what is known of each kind of device, and what came of each report.

For the debug log, turn on the `aiohikvision` logger:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

It says once how the device was recognised, its streams, and each request that fails,
and nothing for the requests that work.

## When something does not work

Hikvision makes many more devices than we have. Some of what aiohikvision writes follows
Hikvision's documents and was never tried on a real device: the log says so the first time you
use it. The rest is not written yet and raises `NotImplementedYet`, which says what is missing.
You can change that, from the easiest:

- **[Send the report of your device](https://github.com/webysther/aio-hikvision#help-us-cover-your-device).** Its lines marked `+` are what your device offers
  and aiohikvision cannot do yet: say which ones you need.
- **Tell us whether it worked** when the log says that something was never tried: it takes a
  minute, and the notice goes away for everyone.
- **Test a beta.** We write it, you tell us whether it worked.
- **Lend or donate a device**, even an old one or one with a broken part. Say so in the issue,
  without your address: we agree in private on how to send it.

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
set by rules of model and firmware (`KNOWN_RULES`, each with where it was seen).

![What most Hikvision devices do, as lines, and where each firmware breaks them: 7 devices, no two alike, three of them on the same V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.svg)

Where each one was seen, without a device or an extra: this library measured one of
the devices, and other projects reported the rest:

```python
from aiohikvision import KNOWN_RULES

for rule in KNOWN_RULES:
    devices = rule.match.model or f"deviceType {rule.match.device_type}"
    print(devices, *(f"{name}={value}" for name, value in rule.sets.changes().items()), sep="  ")
    if seen := rule.measured:
        print(f"    {seen.model} {seen.firmware}: {seen.source}")
```

```text
DS-KD8003*  talk_packet=40ms
    DS-KD8003-IME1(B) V3.7.3: aiohikvision DEVICES.md, door stations: 20 ms packets play at about 0.65 speed
deviceType VIS  talk_packet=40ms
    DS-KD8003-IME1(B) V3.7.3: aiohikvision DEVICES.md, door stations, and 0.1.x sending 40 ms to every door station
SF-VI111  call_status=always
    SF-VI111 V2.2.53: Hikvision Bridge: answers callStatus without isSupportCallStatus
DS-KV8113-WME1(B)  alert_stream=none
    DS-KV8113-WME1(B) V2.2.53: pyHik reports: the alert stream sends 40 bytes, then closes
DS-2CD3366WDV3-I  triggers=triggers_cap
    DS-2CD3366WDV3-I V5.8.22: pyHik reports: /ISAPI/Event/triggers answers 5xx without storage
DS-KB8113-IME1(B)  alert_stream=none  talk_channel=switch_on
    DS-KB8113-IME1(B) V2.2.60: hikvision-intercom-hass-integration (MIT), docs/protocol.md: the alert stream sends 40 bytes, then closes; its two-way audio channel is off from the factory, and silent so
DS-KV6113-WPE1(B)  alert_stream=none  talk_path=none
    DS-KV6113-WPE1(B) V2.2.53: intercom-homekit (MIT), DOCS.md: the alert stream answers an empty document, and opening the two-way audio answers invalidOperation
DS-KV6124*  alert_stream=subscription  door_number=access_log
    DS-KV6124-WBE1 V3.9.0: Hikvision-Addons issue #402: over HTTP its door contacts come by subscribeEvent, not the alert stream, and say door 1 for either input; through port 8000 its alarm channel brings them without the input
```

For a device the library does not know yet, give your own rules:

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

## Everything it does

Every function, by what it belongs to. Those marked *write* change the device, and read
back what they wrote.

### The device: `hik`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | Connects and reads the device once, GET only; leaving the block closes it. Options: `session=` (an aiohttp session), `port=`, `https=`, `ssl_context=`, `trusted=`, `session_login=`, `allow_basic_over_http=`, `rtsp_port=`, `rules=`, `overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | Who it is; `id` is stable, for unique IDs |
| `hik.kind` | `Kind.CAMERA`, `RECORDER`, `DOOR_STATION`, `INDOOR_STATION` or `OTHER` |
| `hik.supports` | What it can do: snapshot, streaming, events, smart, PTZ, two-way audio, intercom, doors, holidays, inputs, outputs (None where it does not say) |
| `hik.cameras`, `hik.camera` | Its cameras, one per channel; `camera` is the first |
| `await hik.channels()` | Where each camera comes from: a recorder's (`name`, `online` now) or its own (`local`) |
| `hik.events` | Its events (below); None when it has none |
| `hik.ports` | Its alarm inputs and relay outputs, a recorder's cameras' too |
| `await hik.io_states()` | Whether each input is alarmed and each output on |
| `await hik.set_output(port, on=)` | Turns a relay output on or off (*write*) |
| `await hik.disks()` | The disks or NAS it records on: status, capacity, free space |
| `await hik.reboot()` | Restarts it (*write*): unreachable for a minute or two |
| `hik.door_station` | Its doors, settings and speaker (below), when it is a door station |
| `hik.indoor_station` | Its scene, alarm, relays and calls (below), when it is an indoor station |
| `hik.alarm_panel` | Its partitions and zones (below), when it is an AX PRO alarm panel |
| `await hik.report()` | What it is and answers, anonymized, for a device report |
| `await hik.check()` | Asks who it is: raises the fault of a device that is down or refuses the account |
| `hik.device` | Level 2 (below) |

</details>

### A camera: `hik.camera`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `await camera.snapshot(stream)` | A JPEG now, of the main stream unless `StreamKind.SUB` or a stream id |
| `await camera.stream_url(stream, credentials=)` | Its RTSP address, on the port the device reports; `credentials=False` to log it |
| `camera.main`, `camera.sub` | Its streams, when the device lists them |
| `camera.live(stream, audio=)` | A viewer of the live stream for WebCodecs (`[rtsp]`), shared with the other viewers |
| `await camera.detections()` | Each detection it runs (`Detection.MOTION`, `LINE_CROSSING`, `INTRUSION`, `FACE`, `PIR`…), and whether it is on |
| `await camera.switch(detection, on=)` | Turns a detection on or off, keeping its settings (*write*) |
| `await camera.recorded_days(year, month)` | The days of a month with recordings |
| `await camera.recordings(start, end)` | The recordings that overlap a period, oldest first |
| `camera.download(recording)` | A recorded file, a piece at a time (`async for`) |
| `await camera.image()` | Each setting of its picture, with its range or choices and its value |
| `await camera.set_image(setting, value)` | Changes one setting of the picture (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | Whether its privacy mask is on; turns it on or off (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | The texts it writes over its picture; changes one, writing only what changes (*write*) |
| `await camera.presets()`, `goto(preset)` | Its PTZ presets; turns to one |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | Moves on until `stop()`, each speed from -100 to 100 |
| `await camera.step(direction)` | Nudges it one step: `pan_left`, `tilt_up`, `zoom_in`… |

</details>

### Events: `hik.events`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `events.sources` | The events it notifies: `EventSource(type, channel)`, and `source.kind` (`motion` for `vmd`) |
| `async for source, state in events.watch()` | Each event that turns on or off, running the alert stream meanwhile |
| `await events.run()` | Keeps the alert stream open until cancelled, for subscribers |
| `events.subscribe(callback, source)` | Calls back when a source (any, if None) changes; returns the unsubscribe |
| `events.state(source)` | How it stands: `active`, `changed`, `count`; an event it stops posting turns off after 5 s |
| `events.push(body, content_type)` | Takes a notification the device posted to a notification host, as the stream would |

</details>

### A door station: `hik.door_station`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `door.info` | What it has: `doors`, `locks`, `door_name(door)`, `inputs`, `outputs`, `call_buttons`, `sub_modules`, `talk` |
| `await door.open_door(door)` | Opens a door: pulses its lock (*write*); `NotALock` when its output drives none |
| `await door.hold_door_open(door, held=)` | Holds a door open, or brings it back to normal (*write*) |
| `await door.read_door_modes()` | Whether each door follows its lock or is held |
| `await door.call_status()` | Idle, ringing or in a call |
| `async for ring in door.rings()` | Each ring as it starts, then answered or missed, from the call status alone: for a door station that calls another indoor station |
| `await door.talk(on_end, on_sound=)` | Opens its speaker outside a call (ISAPI two-way audio): `send()`, `play()`, `close()`; with `on_sound=`, gives what its microphone hears meanwhile |
| `await door.read_settings()`, `read_setting_values(settings)` | The settings it offers (volumes, door open time and name, image, voice prompt, streams, screen…) and their values |
| `await door.write_setting(setting, value)` | Changes one (*write*) |
| `await door.read_inputs()`, `read_outputs()` | What its inputs read and its outputs drive |
| `await door.read_access_events()` | What its access log tells since the last read: how doors opened, its alarms |
| `await door.read_overview()` | Its web page's home: persons, cards, fingerprints, log entries (`Capacity`), network, linked devices |
| `door.people` | The persons it lets in and their cards: `persons()`, `person(no)`, `cards()`, `card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | Adds or changes a person, removes one and their cards (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | A person's cards (*write*) |
| `await door.read_door_passwords()` | Which of its door passwords are set (never what they are) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | Sets a public door password not set yet, removes some (*write*) |
| `await door.read_caller()` | The device of the call: building, unit, floor, zone, number, type |
| `await door.read_clock()` | The time it keeps |
| `await door.read_health()` | Its CPU, and how many clients stream from it |
| `await door.read_video_clients()` | Who takes its video sessions: the address of each |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | The SIP server its VoIP line registers with; points it at yours (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | Whether the VoIP line rings first; makes it so (*write*) |
| `await door.read_p2p()` | Whether its VoIP lines call by P2P instead of registering |
| `door.voip` | The account of each of its SIP lines, with any server or PBX: `register(VoipAccount(server=…, number=…, password=…))`, `wait_registered()`, `lines()`, `limits()`; the numbers it calls by P2P; its codecs (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | The tone a visitor hears while it rings, and what it may be |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | Imports a WAV as that tone, or removes it (*write*) |
| `door.screen` | Its touch screen: `pictures()`, `add_picture()`, `remove_picture()`, `program()`, `show()`, `text()`, `set_text()`, `limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | The rest of the video intercom: its place and links, its call buttons, the numbers it calls, the lifts |
| `async with door.alarms() as alarms` | Every alarm as it happens, through port 8000 only (`[sdk]`) |

</details>

### An indoor station: `hik.indoor_station`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `indoor.info` | What it has: its scenes, relays and call commands |
| `await indoor.read_scene()`, `set_scene(scene)` | The scene of the household (`Scene.HOME`, `OUT`…); changes it (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | Whether its alarm is armed; arms or disarms it (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | Its relays; switches one (*write*) |
| `await indoor.call_status()` | Idle, ringing or in a call |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | Answers, refuses or ends its call (*write*) |
| `await indoor.open_door(door)` | Opens a door of its door station (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | Rings it, and says what the household does, through port 8000 only (`[sdk]`, *write*) |
| `await indoor.notify(title, text, picture=)` | Shows a notice on its screen, through port 8000 only (`[sdk]`, *write*) |

</details>

### An alarm panel: `hik.alarm_panel`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `await panel.status()` | Its whole state, peripherals and batteries included |
| `await panel.partitions()` | Each partition: armed or not, and how, and whether it is in alarm |
| `await panel.zones()` | Each zone: its detector, whether it is armed, bypassed or in alarm |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | Arms a partition, or all of them, with nobody or with people inside (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | Disarms it; clears its alarms (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | Leaves a zone out of arming; watches it again (*write*) |

</details>

### Through the cloud: `[cloud]`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | An account of the Hik-Connect app; `route=` takes another way |
| `await account.devices()` | Its devices: name, model, serial, whether each is online |
| `async with aiohikvision.connect_cloud(account, device) as hik` | The device, with the same object as `connect()` |
| `account.at(device)` | What the cloud does with a device: `open_door()`, `snapshot()`, `live()`, `talk()`, `read_call()`, `answer_call()`, `reject_call()`, `hang_up()`, `cameras()`, `areas` |
| `async for message in account.messages()` | The rings, the alarms and the devices gone, as they happen |

</details>

### Calls over SIP: `[sip]`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | The UDP port, hearing only the door stations it knows; `on_dropped` gets the address of every other datagram (a door behind a router's NAT) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | The server of the door station's VoIP line: rings, and answers, rejects and hangs up on command, on the ports you say (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | Listens; hangs up and refuses everything, and stops |
| `await calls.answer(call_id, video=)` | Answers a ringing call (200 OK) |
| `await calls.reject(call_id, code)` | Refuses it; with 486 the door shows "busy" |
| `await calls.hangup(call_id)` | Hangs up an answered call (BYE) |
| `calls.current(door)` | The call of a door station that has not ended |
| `calls.register(account, on_change=)` | Makes it an extension of another SIP server, an indoor station included: its calls ring here; `unregister(extension)` leaves it |
| `calls.send_digit(call_id, "#")` | Presses a key of the phone during an answered call: `#` asks an indoor station to open the door |
| `call.state`, `end_reason` | `CallState.RINGING`, `ANSWERED`, `ENDED`; why it ended (`EndReason`) |
| `call.push(frame)` | Sends a 20 ms G.711 frame of the microphone to the door (`[rtp]`) |
| `call.watch()` | A viewer of the door's video over the call, as `camera.live()`'s |
| `Registrar(passwords=)` | Accepts the door stations' REGISTER: `registration(host)`; with `passwords=`, asks each line for its own |
| `CallHistory(path, keep=, picture=)` | The calls of the past days in a SQLite file, with a picture of each: `calls()`, `picture(id)`, `remove(id)`, `clear()`; its `take` is the `on_change` of `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | The door's sound in a browser over WebRTC, both ways: `answer(offer)`, `play(sound)`, `close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | How a door station wants its audio (40 ms packets on a DS-KD8003) |

</details>

### Live video: `[rtsp]`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `async with camera.live() as view` | Joins the stream's session; `async for` gives `DecoderConfig`, then `VideoChunk`s from the last key picture |
| `live(audio=True)` | Adds `AudioConfig` and `AudioChunk`s (G.711, AAC, Opus) |
| `hik.hub`, `LiveHub` | The sessions of a device, one RTSP session per stream, ended 10 s after their last viewer |

</details>

### Level 2: `hik.device`

<details>
<summary>Functions</summary>

| | What it does |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | Who it is in full; what it says it can do (`support(Domain.PTZ)`); how it behaves where devices differ |
| `device.system` | `clock()`, `holidays()`, `set_holiday()`, `protocols()`, `proxy_channels()`, `reboot()` |
| `device.streaming` | `streams()`, `snapshot(stream, width=, height=)`, `rtsp_url()`, `sessions()` |
| `device.events` | `sources()`, `alarm_servers()`, `set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()`, `states()`, `switch()`, `armed()`, `arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | One service per domain; None where the device has none |
| `device.areas`, `schedules`, `overlays` | Where a camera's detections look, the week they are armed in, and the date and name over its picture |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | What a camera counts, recognises and measures: people, queues, faces, number plates (and gates), temperatures |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | What is recorded and when, the cameras a recorder reaches, the device's log, its network and its accounts |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | The weekly plans of doors and people, fingerprints and faces, card readers; how an alarm panel is configured |
| `device.link` | Level 1: `read_xml()`, `read_json()`, `read_text()`, `read_bytes()`, `write_xml()`, `call()` |
| `device.report()`, `summary()` | The anonymized report; how it was recognised, for a log |

</details>

### Errors

<details>
<summary>Every error</summary>

Every error is a `HikvisionError`:

| | When |
|---|---|
| `BadCredentials` | The device refused the account, after a fresh challenge |
| `LockedOut` | It locked the account or our address; the library stops before it gets there |
| `Forbidden` | The account lacks a privilege |
| `Unreachable` | No connection, or no answer in time |
| `SdkPortOnly` | It does not answer over HTTP, but port 8000 does: connect with `sdk=True`. It is an `Unreachable` |
| `Unsupported` | Not on this device or firmware |
| `DeviceRejected` | It understood and refused (bad value, busy); `VerifyMismatch` when it reads back another value, `PictureRefused` for a screen picture, `NoCall` when it says it has no call to answer, refuse or end |
| `InsecureAuth` | It asks for an authentication that would expose the password (Basic over plain HTTP) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | Not an ISAPI device; not a door station; a door whose output drives no lock |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | The stream could not be opened; the account was refused; no video session left; no codec a browser decodes |
| `MissingExtra` | A part used without its extra (also an `ImportError`) |
| `NotImplementedYet` | aiohikvision does not do it yet; nothing was sent |
| `CaptchaNeeded`, `VerificationCodeNeeded` | The cloud asks for a captcha (a `BadCredentials`); the verification code of an encrypted device is missing or wrong |

`CallError` (a command for a call that is not there, or not in that state) and
`TalkError` (the speaker could not open) come from the calls and the talk.

`python -m aiohikvision report <address>` and `live <address>` do the same from a terminal.

</details>

## Extras

Each part is an extra; the default install has no dependency, and a part used without
its extra raises `MissingExtra`, which says what to install.

| Extra | Installs | For |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | the devices over ISAPI: everything above but the calls |
| `rtsp` | av (PyAV) | live video (`camera.live()`, `LiveHub`); the video of a call read with PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | the calls of door stations |
| `rtp` | audioop-lts | RTP and G.711: the sound of calls |
| `crypto` | cryptography | encrypted program streams of recordings |
| `cgi` | `[isapi]` | older cameras that have Hikvision's CGI and no ISAPI ([read this first](#the-cgi-extra)) |
| `sdk` | cryptography | ISAPI and snapshots through port 8000, the one of Hikvision's SDK: only for what ISAPI over HTTP does not reach ([read this first](#the-sdk-extra)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | a device your network does not reach, through Hikvision's cloud, with the user and password of the Hik-Connect app ([read this first](#the-cloud-extra)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | the video of a call, received with aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` needs PyAV only); aiortc's RTP parser (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | the sound of a door in a browser, both ways, over WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | stand-ins for hikvision and hikconnect ([how to use them](#migrating-to-it)) |
| `all` | everything | |

### The `cgi` extra

> [!WARNING]
> - Use `cgi` only for a camera that does not support ISAPI.
> - First update the firmware of the camera, and check whether it supports ISAPI now.
> - Hikvision [ended CGI in its IP cameras in June
>   2022](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf):
>   new projects should use ISAPI.
> - A camera this old may log in with Basic only, and over HTTP anyone on the network can read the
>   password. `connect()` refuses it unless you pass `allow_basic_over_http=True`.

CGI is what ISAPI was before it had its prefix: the same resources, without `/ISAPI` in front.
There is nothing to choose: when a camera has no ISAPI, `connect()` looks for its CGI and uses it, and
`hik.device.link.cgi` is then `True`. It was tested against doubles only: [tell us](https://github.com/webysther/aio-hikvision/issues)
if it works on your camera.

| CGI path | What you get |
|---|---|
| `/System` | who the camera is, its clock, its log and its disks: `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | its pictures and its video: `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | the settings of the picture, and what is written over it: `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | its motion detection, and where it looks: `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | the events as they happen, and when each is armed: `hik.events`, `hik.device.schedules` |
| `/Record` | when it records: `hik.device.recorder` |
| `/PTZCtrl` | moving it, and its presets: `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | its alarm inputs and outputs: `hik.ports`, `hik.set_output()` |
| `/Network` | its network: `hik.device.network` |

It has no more than that: what ISAPI added later, such as the smart detections and the search of
the recordings, is missing. Apart from the switch of the motion detection, changing a camera this way was
never tried on a real one: the log says so the first time.

![From PSIA, through the SDK and CGI, to ISAPI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.svg)

Why support something this old? A camera that still works should not become waste because its API did.
It is the reason Home Assistant gives for controlling devices by
[infrared](https://www.home-assistant.io/blog/2026/04/01/release-20264/) and by
[radio](https://www.home-assistant.io/blog/2026/05/06/release-20265/): to "extend the life of
existing devices and reduce electronic waste".

> [!NOTE]
> PSIA, older still, is not supported: none of the projects aiohikvision follows uses it. If your
> camera has nothing newer, [open an issue](https://github.com/webysther/aio-hikvision/issues) and ask for it.

### The `sdk` extra

> [!WARNING]
> - Use `sdk` only for a device that does not support ISAPI over HTTP, or for something that
>   exists only through the SDK (listed below).
> - First update the firmware of the device, and check whether it supports ISAPI now.
> - Hikvision still releases its SDK, but no longer recommends it for new projects: it
>   [recommends integrating through its
>   API](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

`connect(host, username, password, sdk=True)` sends the same ISAPI requests through port 8000:
reads, changes and snapshots work as over HTTP. The firmware must have ISAPI, even if it does
not serve it over HTTP. Events and talking take the port's own channels; downloads and files
need HTTP. It is Python only, with no file of the SDK: the traffic of the SDK was read, and
tests were written until the library sent the same and got the same answers. Reads, snapshots,
motion and the alarms of an intercom were checked on a real DS-KD8003 (V3.7.3); the rest was
not tried on a real device yet, and the log says so.

What exists only through the SDK, and whether `sdk` does it:

| Only through the SDK | With `sdk` |
|---|---|
| A device that answers on port 8000 only | Yes |
| Ringing an indoor station | Yes, not tried on a real device yet: `hik.indoor_station.ring()` |
| A notice, with text and a picture, on an indoor station | Yes, not tried on a real device yet: `hik.indoor_station.notify()` |
| The alarms of an intercom as they happen: SOS, smart lock… | Yes: `hik.door_station.alarms()` |
| The motion of a door station without an event stream | Yes: `hik.events` |
| Talking through a door station without two-way audio over ISAPI | Yes, not tried on a real device yet: `hik.door_station.talk()` |

### The `cloud` extra

> [!WARNING]
> Nobody is known to have used it with a real account: it was tested against doubles of the cloud
> only. Hikvision does not document the API of the Hik-Connect app and may change it at any time, and
> we have not read what its terms say about other programs. Use an account made for this, with the
> devices shared with it, and [tell us](https://github.com/webysther/aio-hikvision/issues) whether it worked.

It reaches a device your network does not, with the user and password of the Hik-Connect app.
`connect_cloud()` gives the same object as `connect()`:

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

Reads, changes and snapshots work this way. What the cloud does by itself is on the account: doors,
calls, snapshots, live video, talking and alarm areas with `account.at(device)`, and the rings and
alarms with `account.messages()`:

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- Keep one `CloudAccount` for each account: it logs in at its first request and renews its session.
  The cloud refuses an account that logs in too often.
- When the login asks for a captcha, `CaptchaNeeded` is raised: show the picture of
  `await account.captcha()` to a person, and give what they read to `await account.answer_captcha(code)`.
- A device with "Image and Video Encryption" on needs the verification code of its label:
  `connect_cloud(account, device, verification_code=...)`, and the same with `account.at()`.
- An account sends five requests a second at most, shared by its devices: connecting to one takes
  several seconds.
- Events (`hik.events`), downloads and files need the network of the device.

The third argument of `CloudAccount` takes another route. Hik-Connect for Teams has an official API,
which takes the keys of its account and relays XML and JSON only: no snapshots, video, sound or messages.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

For a route of your own, write a class that implements `aiohikvision.CloudRoute`.

The report of such a device: `python -m aiohikvision report <serial> --cloud --username <user>`,
or, with a Teams account, `--cloud europe --username <appKey>`.

## Other projects

### Why another project?

| Library | What it is | Covered |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | The library of Home Assistant core's [hikvision](https://www.home-assistant.io/integrations/hikvision/) | 100% |
| [hikvision](https://github.com/fbradyirl/hikvision) | The legacy camera's motion detection of Home Assistant core's [hikvisioncam](https://www.home-assistant.io/integrations/hikvisioncam/) | 100% |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | The AX PRO alarm panel | 100% |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | Devices through the cloud of the Hik-Connect app | 100% |

| Project | What it is | Covered |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | Door and indoor stations: the Hikvision Doorbell add-on | 100% |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Cameras and recorders in Home Assistant; not maintained, migrate to [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | The alert stream in Home Assistant; not maintained, migrate to [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | A SIP server for door stations, joined to the browser by WebRTC | 100% |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | Talks through a door station and plays files on it; unchanged since November 2025, to talk from Home Assistant use [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100% |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Doorbell and doors in Home Assistant, over ISAPI | 100% |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | 2-wire intercoms in Home Assistant, through Hikvision's SDK | 100% |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | A door station as an Apple HomeKit video doorbell | 100% |

None of them is enough on its own:

![Twelve projects for Hikvision as circles that overlap in part: the largest has 41 of the 103 features, and it takes 10 projects to have them all](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.svg)

So what always happens happened:

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="Comic: there are 14 competing standards; somebody makes one that covers everyone's use cases; soon there are 15 competing standards"></a>

With one difference: this one does [what each of the others does](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md):

![What aiohikvision covers of each project, as sets: each is a circle as large as its features, whole inside aiohikvision's](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.svg)

[Migrating to it](https://github.com/webysther/aio-hikvision#migrating-to-it) from hikvision
or hikconnect is a change of import.

### Migrating to it

aiohikvision aims to be the one library the Hikvision projects need.
To move from another library, install the `shim` extra and change the import; your code stays:

```bash
pip install "aiohikvision[shim]"
```

| Library | Before | After |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

Each stand-in has every method of the original, with the same names, arguments, answers and errors;
aiohikvision does the work. The docstring of each module says where it differs.
New code is better off with aiohikvision's own API.

## Quality

More than 4,400 tests hold the library in place, and nothing is released while one of these fails:

- **100% coverage.** It is the minimum, not a goal: at 99.99% CI fails.
- **mypy strict**, over the library and its tests.
- **Warnings are errors**: a deprecation in a dependency fails the tests before it reaches you.

## Development

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

The tests never reach a device: they run against doubles of the measured ones
(`tests/fakes`), with anonymized answers. To try a real one, copy `.env.example` to `.env`
(git ignores it), fill in its address and account, and run `uv run pytest -m device -s`:
those tests only read (any request that could change the device fails before it leaves), and
print what they measured. The examples above read the same variables: `set -a; . ./.env; set +a`
exports them to your shell.
