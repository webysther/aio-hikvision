<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · **Deutsch** · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![Tests: 4400+](https://img.shields.io/badge/Tests-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#qualität)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

Die Bibliothek für Hikvision: alle Geräte und Protokolle, ohne Kompromisse.

```sh
pip install "aiohikvision[all]"
```

| Darauf aufgebaut                                                                                     | In Home Assistant                                           |
| ---------------------------------------------------------------------------------------------------- | ----------------------------------------------------------- |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | Kameras, Rekorder und Türstationen                          |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | Virtuelle Innenstation einer Türstation                     |

Es deckt auch [jede Funktion von mehr als 10 Projekten](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#warum-noch-ein-projekt) ab.

## Inhalt

- [Was es erreicht](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#was-es-erreicht)
- [Erste Schritte](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#erste-schritte)
  - [Ein Bild und ein Stream](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#ein-bild-und-ein-stream)
  - [Was es unterstützt](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#was-es-unterstützt)
  - [Seine Ereignisse](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#seine-ereignisse)
  - [Was es schaltet](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#was-es-schaltet)
  - [Live-Video](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#live-video)
- [Türstationen](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#türstationen)
  - [Türen und Lautsprecher](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#türen-und-lautsprecher)
  - [Ihre Anrufe, über SIP](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#ihre-anrufe-über-sip)
- [Hilf uns, dein Gerät zu unterstützen](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#hilf-uns-dein-gerät-zu-unterstützen)
- [Wenn etwas nicht funktioniert](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#wenn-etwas-nicht-funktioniert)
- [Weiter gehen](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#weiter-gehen)
  - [Drei Ebenen](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#drei-ebenen)
  - [Wie sich Geräte unterscheiden](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#wie-sich-geräte-unterscheiden)
- [Was alles möglich ist](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#was-alles-möglich-ist)
  - [Das Gerät: `hik`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#das-gerät-hik)
  - [Eine Kamera: `hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#eine-kamera-hikcamera)
  - [Ereignisse: `hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#ereignisse-hikevents)
  - [Eine Türstation: `hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#eine-türstation-hikdoor_station)
  - [Eine Innenstation: `hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#eine-innenstation-hikindoor_station)
  - [Eine Alarmzentrale: `hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#eine-alarmzentrale-hikalarm_panel)
  - [Über die Cloud: `[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#über-die-cloud-cloud)
  - [Anrufe über SIP: `[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#anrufe-über-sip-sip)
  - [Live-Video: `[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#live-video-rtsp)
  - [Ebene 2: `hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#ebene-2-hikdevice)
  - [Fehler](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#fehler)
- [Extras](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#extras)
  - [Das Extra `cgi`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#das-extra-cgi)
  - [Das Extra `sdk`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#das-extra-sdk)
  - [Das Extra `cloud`](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#das-extra-cloud)
- [Andere Projekte](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#andere-projekte)
  - [Warum noch ein Projekt?](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#warum-noch-ein-projekt)
  - [Der Umstieg](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#der-umstieg)
- [Qualität](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#qualität)
- [Entwicklung](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#entwicklung)

## Was es erreicht

| Gerät | | Was du bekommst |
|---|---|---|
| [Kameras](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | Bilder, Live-Video, Aufnahmen, Erkennungen, PTZ; Personenzählung, Gesichter, Kennzeichen, Temperaturen |
| [Rekorder](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | dasselbe für jede Kamera, die er aufnimmt, seine Festplatten und die Kameras, die er erreicht |
| [Türstationen](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | Türen, Anrufe, Sprechen, Personen, Karten und Passwörter, der Touchscreen, die ganze Videosprechanlage |
| [Innenstationen](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | ihre Szene, Alarm, Relais und Anrufe; sie klingeln lassen und eine Mitteilung auf ihrem Bildschirm zeigen |
| [Zutrittskontrolle](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | Fingerabdrücke, Gesichter, Kartenleser, die Wochenpläne von Türen und Personen |
| [AX-PRO-Alarmzentralen](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | ihre Bereiche und Zonen, scharf und unscharf schalten, Zonen umgehen |

Jede Art im Detail, wie die Bibliothek sie erkennt, die eingegangenen Berichte und was noch unbekannt ist: [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>Getestete Geräte (82)</summary>

| Gerät | Modell | Firmware | Getestet |
|---|---|---|---|
| Kameras | DS-2CD1047G3H-LIU | V5.11.0 | Teilweise |
| Kameras | DS-2CD1343G2-LIU | V5.8.10 | Teilweise |
| Kameras | DS-2CD1643G2-LIZSU | V5.8.10 | Teilweise |
| Kameras | DS-2CD20126G3-IUY | V5.8.3 | Ja |
| Kameras | DS-2CD2023G2-IU | V5.7.0 | Ja |
| Kameras | DS-2CD2046G2-IU | V5.7.17 | Teilweise |
| Kameras | DS-2CD2132F-IS | V5.2.5 | Teilweise |
| Kameras | DS-2CD2146G2-ISU | V5.7.17 | Teilweise |
| Kameras | DS-2CD2187G3-LIS2UY | V5.8.40 | Ja |
| Kameras | DS-2CD2346G2-ISU/SL | V5.7.23 | Ja |
| Kameras | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | Teilweise |
| Kameras | DS-2CD2347G3-LIY | V5.8.13 | Teilweise |
| Kameras | DS-2CD2366G2-ISU/SL | V5.7.13 | Teilweise |
| Kameras | DS-2CD2386G2-ISU/SL | V5.7.18 | Teilweise |
| Kameras | DS-2CD2387G2P-LSU/SL | V5.7.20 | Ja |
| Kameras | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Ja |
| Kameras | DS-2CD2425FWD-IW | V5.5.5 | Teilweise |
| Kameras | DS-2CD2443G0-IW | V5.6.5 | Teilweise |
| Kameras | DS-2CD2532F-IWS | V5.2.0 | Teilweise |
| Kameras | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Ja |
| Kameras | DS-2CD2T47G1-L | V5.6.820 | Teilweise |
| Kameras | DS-2CD2T87G2-L | V5.7.23 | Ja |
| Kameras | DS-2CD4A26FWD-IZS/P | V5.4.7 | Teilweise |
| Kameras | DS-I253M(C) | V5.7.3 | Ja |
| Kameras | DS-2DE3A400BW-DE | V5.8.0 | Teilweise |
| Kameras | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | Ja |
| Kameras | DS-2SC3Q140MY-TE | V5.7.12 | Teilweise |
| Kameras | DS-2SE4C425MWG-E/26 | V5.8.1 | Teilweise |
| Kameras | PTZ-N4MP-P | V5.8.1 | Teilweise |
| Kameras | DS-2TD1228-2/QA | V5.5.98 | Teilweise |
| Rekorder | DS-7104HQHI-K1 | V3.5.37 | Ja |
| Rekorder | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | Teilweise |
| Rekorder | DS-7108N-SN/P | V3.0.13 | Teilweise |
| Rekorder | DS-7208HQHI-K1 | V4.20.000 | Teilweise |
| Rekorder | DS-7208HQHI-K1/E | V4.30.210 | Teilweise |
| Rekorder | DS-7608NI-E2/A | V3.4.92 | Teilweise |
| Rekorder | DS-7608NI-I2 | V4.31.108 | Teilweise |
| Rekorder | DS-7608NI-I2/8P | V4.50.015 | Teilweise |
| Rekorder | DS-7608NI-K1/8P | V4.75.206 | Teilweise |
| Rekorder | DS-7608NI-K2 | V4.32.115 | Teilweise |
| Rekorder | DS-7608NI-Q2/8P | V4.75.200 | Teilweise |
| Rekorder | DS-7608NXI-I2/8P/4S | V4.1.18 | Ja |
| Rekorder | DS-7608NXI-I2/8P/S | V5.04.066 | Ja |
| Rekorder | DS-7608NXI-K2/8P | V4.76.015 | Teilweise |
| Rekorder | DS-7616NI-E2/16P | V3.4.96 | Teilweise |
| Rekorder | DS-7616NI-K2 | V4.74.210 | Teilweise |
| Rekorder | DS-7616NI-M2/16P | V4.61.430 | Teilweise |
| Rekorder | DS-7616NI-Q2/16P | V4.30.097 | Teilweise |
| Rekorder | DS-7616NXI-K2 | V4.76.005 | Teilweise |
| Rekorder | DS-7616NXI-K2(D) | V4.84.100 | Teilweise |
| Rekorder | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | Teilweise |
| Rekorder | DS-7932N-Z4/X(B) | V4.84.000 | Teilweise |
| Rekorder | ERI-K104-P4 | V3.4.100 | Teilweise |
| Rekorder | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | Teilweise |
| Rekorder | HWN-4108MH | V4.32.110 | Teilweise |
| Rekorder | iDS-7204HUHI-M1/E | V4.75.011 | Teilweise |
| Rekorder | iDS-7204HUHI-M1/FA/A | V4.26.120 | Teilweise |
| Rekorder | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | Teilweise |
| Rekorder | iDS-7208HUHI-M1/S | V4.26.131 | Teilweise |
| Rekorder | N46PCK | V4.30.216 | Teilweise |
| Rekorder | NVR-104MH-C/4P | V4.83.006 | Teilweise |
| Türstationen | DS-KD-TDM | V1.0.3 | Ja |
| Türstationen | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | Ja |
| Türstationen | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | Ja |
| Türstationen | DS-KV6113-WPE1(C) | V2.2.65 | Ja |
| Türstationen | DS-KV8213-WME1(C) | V2.2.77 | Teilweise |
| Türstationen | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | Teilweise |
| Türstationen | VDM10-VM-POE-2.0 | V3.7.1 | Teilweise |
| Innenstationen | DS-KH6320-WTE1 | V2.2.20 | Teilweise |
| Innenstationen | DS-KH8301-WT | V1.5.1 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PHA20-P | V1.3.2 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PWA32-HG | V1.0.8 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PWA48-M-WB | V1.2.51 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PWA64-L-WE | V1.2.9 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PWA96-M-WB/12V | V1.2.8 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PWA96-M-WE | V1.2.9 | Teilweise |
| AX-PRO-Alarmzentralen | DS-PWA96-M2H-WE | V1.2.88 | Teilweise |
| Zutrittskontrolle | DS-K1T341AM | V3.2.30 | Teilweise |
| Zutrittskontrolle | DS-K1T341M | V3.2.30 | Teilweise |
| Zutrittskontrolle | DS-K1T342MFWX | V3.16.1 | Teilweise |
| Zutrittskontrolle | DS-K1T343MWX | V3.14.0 | Teilweise |

Woher jedes stammt: [Getestete Geräte](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| Weg | Extra | Für |
|---|---|---|
| HTTP und HTTPS (ISAPI) | `isapi` | alles außer den Anrufen und Live-Video |
| HTTP, mit den Pfaden aus der Zeit vor ISAPI (CGI) | `cgi` | ältere Kameras ohne ISAPI: ihr Video, Bild, PTZ, ihre Bewegungserkennung und ihre Ereignisse |
| RTSP | `rtsp` | Live-Video für Browser |
| SIP und RTP | `sip` | die Anrufe der Türstationen |
| Port 8000, der des SDK von Hikvision, ohne das SDK | `sdk` | Geräte, die ISAPI über HTTP nicht erreicht, Klingeln und Mitteilungen |
| Die Cloud von Hikvision, mit dem Konto der Hik-Connect-App | `cloud` | Geräte außerhalb deines Netzwerks |

Es spricht weder ONVIF noch ISUP (EHome) noch [PSIA](#das-extra-cgi) und sucht keine Geräte im Netzwerk (SADP). Ein Teil wurde nie an einem echten Gerät ausprobiert: [hilf uns, deines zu unterstützen](#hilf-uns-dein-gerät-zu-unterstützen).

## Erste Schritte

Verbinde dich und frage das Gerät, was es ist:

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

`connect` liest das Gerät einmal, nur mit GET: Nichts daran ändert sich. Alles Weitere
beginnt bei `hik`; jede Funktion ist unter
[Was alles möglich ist](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#was-alles-möglich-ist) aufgeführt.

### Ein Bild und ein Stream

<details>
<summary>Beispiel</summary>

Jede Kamera des Geräts nimmt ein Bild auf und gibt ihre RTSP-Adresse an:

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

Beide nehmen den Hauptstream; `camera.snapshot(StreamKind.SUB)` nimmt den Substream, ein
kleineres Bild. Eine Kamera oder eine Türstation hat eine Kamera, `hik.camera`; ein Rekorder
hat eine pro Kanal, `hik.cameras`. `await hik.channels()` sagt, woher jede kommt:
die Kamera, die ein Rekorder erreicht (`channel.name`, und `channel.online` jetzt), oder die
eigene des Geräts (`channel.local`).

</details>

### Was es unterstützt

<details>
<summary>Beispiel</summary>

`hik.kind` sagt, was das Gerät ist, und `hik.supports`, was es kann:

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

`None` in `Supports` bedeutet, dass das Gerät es nicht gesagt hat.

</details>

### Seine Ereignisse

<details>
<summary>Beispiel</summary>

`hik.events` sagt, welche Ereignisse das Gerät meldet, und verfolgt sie, wenn sie ein- und
ausgeschaltet werden:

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

Ein Ereignis, das das Gerät nicht mehr sendet, schaltet sich nach 5 Sekunden aus: Viele
sagen nie, wann sie enden. Eine Integration führt `hik.events.run()` als eigenen Task aus
und abonniert jede Entität, `hik.events.subscribe(entity.update, source)`, die dann
`hik.events.state(source)` liest. Ein Gerät ohne Ereignisse hat `hik.events` None.

Der Alert-Stream bedient auf manchen Geräten nur einen Client gleichzeitig (eine Türstation,
deren Stream ein Rekorder hält, weist die übrigen ab). Ein solches Gerät kann seine Ereignisse
auch an einen Benachrichtigungs-Host senden: `hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))`
richtet einen seiner Slots auf einen Server und liest ihn zurück, und der Server gibt jeden
Post an `hik.events.push(body, content_type)` weiter, das dieselben Zustände ändert und
dieselben Abonnenten benachrichtigt, mit oder ohne den Stream.

</details>

### Was es schaltet

<details>
<summary>Beispiel</summary>

Eine Kamera sagt, welche Erkennungen sie ausführt, und schaltet sie; das Gerät listet seine
Alarmeingänge und Relaisausgänge auf:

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

`await hik.io_states()` sagt, welche Eingänge Alarm haben und welche Ausgänge an sind,
`await hik.disks()`, worauf das Gerät aufzeichnet, und `await hik.reboot()` startet es neu.
Eine Kamera hat außerdem ihre Aufzeichnungen (`recorded_days()`, `recordings(start, end)`,
`download()`), die Einstellungen ihres Bildes, wie ihre Capabilities sie beschreiben
(`image()`, `set_image()`), ihre Privatsphärenmaske und PTZ (`presets()`, `goto()`, `move()`,
`stop()` und `step()`, um sie anzustupsen).

</details>

### Live-Video

<details>
<summary>Beispiel</summary>

`camera.live()` spielt einen Stream über RTSP ab (mit [PyAV](https://pyav.basswood-io.com/), dem
FFmpeg, das Home Assistant bereits mitbringt) und gibt ihn nicht dekodiert weiter, so wie die
[WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API)-Decoder eines Browsers ihn nehmen:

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

Gib sie so an den Browser weiter, wie sie kommen: Eine `DecoderConfig` ist `decoder.configure({codec})`,
und jeder `VideoChunk` ein `EncodedVideoChunk` (`type` Key oder Delta, `timestamp` in
Mikrosekunden, `data` in Annex B). Jeder Codec, den eine Kamera anbietet und den ein Browser dekodiert, wird abgespielt:
H.264, H.265 (wo der Browser ihn dekodiert: frage `VideoDecoder.isConfigSupported`) und MJPEG,
dessen Chunks JPEG-Bilder sind (Codec `jpeg`). `live(audio=True)` fügt den Ton hinzu: eine
`AudioConfig`, dann `AudioChunk`s für einen `AudioDecoder` (G.711, AAC oder Opus).

Die Betrachter eines Streams teilen sich eine RTSP-Sitzung, die 10 Sekunden nach dem Weggang
des letzten endet: Ein Gerät bedient nur wenige. Ein neuer Betrachter startet sofort, ab dem letzten
Schlüsselbild.
`python -m aiohikvision live <address>` spielt einen Stream 10 Sekunden lang im Terminal ab und
sagt, wie er zustande kam: sein Codec, wie lange das erste Bild dauerte, die Bilder pro Sekunde.

</details>

## Türstationen

### Türen und Lautsprecher

Eine Türstation hat `hik.door_station`: Sie öffnet die Türen, sagt, was die Türstation
hat, und spielt außerhalb eines Anrufs Ton über ihren Lautsprecher ab:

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

`await door.read_overview()` liest, was die Startseite ihrer Webseite zeigt: ihre Personen,
Karten, Fingerabdrücke und Zutrittsprotokolleinträge, jeweils `Capacity(used, total)`; ob ihr
kabelgebundenes Netzwerk verbunden und sie bei Hik-Connect online ist; und die mit ihr
verbundenen Türstationen und Innenstationen, `LinkedDevices(online, offline)`. Was sie nicht beantwortet, ist None.

`door.people` hält die Personen, die sie einlässt, und ihre Karten: lies sie, füge eine Person hinzu oder ändere sie
(ihre Türen und wann sie diese öffnen dürfen), gib eine Karte aus oder nimm sie zurück. Namen, Kartennummern und
Passwörter sind personenbezogene Daten: Die Bibliothek protokolliert sie nie und gibt kein Passwort zurück.
`set_door_password()` setzt eines ihrer 16 öffentlichen Türpasswörter, die ein Schloss über ihre
Tastatur öffnen; ein bereits gesetztes wird zuvor mit `remove_door_passwords()` entfernt, was die Türstation
nur mit dem Passwort des Kontos akzeptiert, wie es ihre Webseite verlangt.

### Ihre Anrufe, über SIP

Eine Türstation ruft über SIP an (`pip install "aiohikvision[sip]"`): Die Bibliothek ist der
Server ihrer VoIP-Leitung und beantwortet, weist ab oder beendet ihre Anrufe
([warum SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)):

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

Während eines beantworteten Anrufs sendet `call.push(frame)` dein Mikrofon an die Tür (G.711,
in den Paketen ihres Profils), und `CallServer(on_audio=...)` gibt den Ton der Tür weiter
([warum](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
`rtp_parser` wählt, was ihr RTP liest: `RtpParser.STDLIB` (der Standard, die Standardbibliothek)
oder `RtpParser.AIORTC` (der Parser von aiortc, mit dem Extra `video`). Ihre Werte sind
Strings, sodass eine Anwendung die Wahl als Option anbieten kann.
Um das H.264-Bild der Tür über diesen Anruf statt über RTSP zu empfangen, setze
`video=VideoAnswer.RECEIVE` (jeder Anruf) oder antworte mit `answer(call_id,
video=VideoAnswer.RECEIVE)` (dieser Anruf) und wähle, was es empfängt:
`video_source=VideoSource.AIORTC` (der Standard, das Extra `video`) oder `VideoSource.PYAV`
(nur PyAV, das Extra `rtsp`). Lies es mit `async with call.watch() as view`, als Betrachter eines
`LiveHub` (`DecoderConfig`, dann `VideoChunk`s ab dem letzten Schlüsselbild, endend mit dem
Anruf), oder nimm jedes Element mit `on_video(call, item)`. Ein Video, das nicht starten kann, lässt den
Anruf ohne es beantwortet (`call.receives_video`).

`CallServer(rtp_ports=range(40000, 40100))` hält die Anrufe auf diesen UDP-Ports, für einen Container
ohne das Netzwerk des Hosts. `Registrar(passwords={"100": "…"})` fragt die Türstation nach dem Passwort
ihrer Leitung. Und `CallHistory` bewahrt die Anrufe der letzten Tage in einer Datei auf:

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # der neueste zuerst; die von mehr als 30 Tagen werden gelöscht
    print(past.started_at, past.caller, past.outcome)  # angenommen, abgewiesen oder verpasst
```

Damit eine Seite die Tür über WebRTC hört und mit ihr spricht, beantwortet `BrowserSound` (das Extra
`webrtc`) ihr Angebot. Der Ton bleibt das G.711 der Tür; kein Server außerhalb Ihres Netzwerks wird
gefragt:

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # das SDP der RTCPeerConnection der Seite, und was sie zurückbekommt
browser.play(sound)  # jedes Stück von on_audio
```

Umgekehrt kann der Anrufserver auch eine Nebenstelle eines anderen SIP-Servers sein, dessen Anrufe dann
genauso klingeln. Die Türstation bleibt, wie sie ist, und eine Innenstation von Hikvision klingelt weiter mit:

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # Nebenstelle 5 einer Innenstation
extension = calls.register(ExtensionAccount(server, "200", password))  # von Asterisk, FreePBX, VoIP Stack
```

`extension.state` sagt, ob der Server sie angenommen hat. Innenstationen verlangen, dass du die
Nebenstelle zuerst auf ihnen anlegst; getestet wurde das an einem Nachbau, noch nicht an einer echten.

`scripts/door_server.py` führt die Bibliothek als Server einer echten Türstation aus, von
einem Terminal. Was die Türstation tut, gemessen, steht in
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured):
richte ihre VoIP-Leitung auf deinen Server und setze ihr SIP-Audio nur auf G.711.

## Hilf uns, dein Gerät zu unterstützen

Erstelle den Bericht deines Geräts und schicke ihn uns:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

Er fragt nach dem Passwort, gibt aus, was die Bibliothek aus dem Gerät macht, und schreibt eine
Datei. Die Datei enthält die Antworten des Geräts, **anonymisiert** (ohne Konto, Adresse, Seriennummer
oder Namen), und die mit `!` markierten Zeilen sind das, was der Bibliothek dafür fehlt. Lies sie,
[eröffne dann einen Geräte-Bericht](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
und hänge sie an: Sie wird zu einem Test und zur Unterstützung deines Modells.

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
sagt, was über jede Geräteart bekannt ist und was aus jedem Bericht geworden ist.

Für das Debug-Log schalte den `aiohikvision`-Logger ein:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

Es sagt einmal, wie das Gerät erkannt wurde, seine Streams und jede Anfrage, die fehlschlägt,
und nichts für die Anfragen, die funktionieren.

## Wenn etwas nicht funktioniert

Hikvision baut viel mehr Geräte, als wir haben. Manches, was aiohikvision schreibt, folgt der
Dokumentation von Hikvision und wurde nie an einem echten Gerät ausprobiert: Das Log sagt es beim
ersten Gebrauch. Der Rest ist noch nicht geschrieben und löst `NotImplementedYet` aus, das sagt, was
fehlt. Das kannst du ändern, angefangen beim Einfachsten:

- **[Schick den Bericht deines Geräts](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#hilf-uns-dein-gerät-zu-unterstützen).** Die mit `+` markierten Zeilen sind das, was
  dein Gerät bietet und aiohikvision noch nicht kann: Sag, welche du brauchst.
- **Sag uns, ob es funktioniert hat**, wenn das Log meldet, dass etwas nie ausprobiert wurde: Es
  dauert eine Minute, und der Hinweis verschwindet für alle.
- **Teste eine Beta.** Wir schreiben sie, du sagst uns, ob sie funktioniert hat.
- **Verleihe oder spende ein Gerät**, auch ein altes oder eines mit einem defekten Teil. Schreib es
  in das Issue, ohne deine Adresse: Wie es verschickt wird, klären wir privat.

## Weiter gehen

### Drei Ebenen

Die Bibliothek ist in drei Ebenen aufgebaut, wie die Constructs des
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). Jede Ebene besteht aus
der darunterliegenden, beantwortet mehr mit weniger Code und ist weniger flexibel; reicht eine
nicht aus, geh nach unten:

| Ebene | Was                                                                                                              | Weg nach unten |
| ----- | ---------------------------------------------------------------------------------------------------------------- | -------------- |
| 3     | `aiohikvision.connect()` → `Hikvision`, `Camera`, `Supports`: die Fragen, die eine Integration stellt            | `hik.device`   |
| 2     | `Device`: Identität, Capabilities, die Regeln jedes Modells und jeder Firmware, ein Service pro Domäne (`device.streaming`) | `device.link`  |
| 1     | `IsapiLink` und die Parser: ein ISAPI-Dokument nach dem anderen, vollständig                                     |                |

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

### Wie sich Geräte unterscheiden

Geräte unterscheiden sich nach Modell und nach Firmware desselben Modells: Eine DS-KD8003 spielt den Ton
eines Anrufs langsam ab, wenn nicht jedes RTP-Paket 40 ms trägt. Jeder Unterschied ist ein Verhalten (Behaviour),
festgelegt durch Regeln für Modell und Firmware (`KNOWN_RULES`, jede mit dem Ort, an dem sie beobachtet wurde).

![Was die meisten Hikvision-Geräte tun, als Linien, und wo jede Firmware sie bricht: 7 Geräte, keine zwei gleich, drei davon mit derselben V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.de.svg)

Wo jede beobachtet wurde, ohne Gerät und ohne Extra: Eines der Geräte hat diese
Bibliothek gemessen, die übrigen haben andere Projekte gemeldet:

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

Für ein Gerät, das die Bibliothek noch nicht kennt, gib eigene Regeln an:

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

`overrides=BehaviourPatch(...)` hat Vorrang vor jeder Regel.

## Was alles möglich ist

Jede Funktion, nach dem, wozu sie gehört. Die mit *write* markierten ändern das Gerät und lesen
zurück, was sie geschrieben haben.

### Das Gerät: `hik`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | Verbindet und liest das Gerät einmal, nur GET; das Verlassen des Blocks schließt es. Optionen: `session=` (eine aiohttp-Session), `port=`, `https=`, `ssl_context=`, `trusted=`, `session_login=`, `allow_basic_over_http=`, `rtsp_port=`, `rules=`, `overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | Wer es ist; `id` ist stabil, für eindeutige IDs |
| `hik.kind` | `Kind.CAMERA`, `RECORDER`, `DOOR_STATION`, `INDOOR_STATION` oder `OTHER` |
| `hik.supports` | Was es kann: Snapshot, Streaming, Ereignisse, Smart, PTZ, Zwei-Wege-Audio, Intercom, Türen, Feiertage, Eingänge, Ausgänge (None, wo es nichts sagt) |
| `hik.cameras`, `hik.camera` | Seine Kameras, eine pro Kanal; `camera` ist die erste |
| `await hik.channels()` | Woher jede Kamera kommt: die eines Rekorders (`name`, `online` jetzt) oder seine eigene (`local`) |
| `hik.events` | Seine Ereignisse (unten); None, wenn es keine hat |
| `hik.ports` | Seine Alarmeingänge und Relaisausgänge, auch die der Kameras eines Rekorders |
| `await hik.io_states()` | Ob jeder Eingang Alarm hat und jeder Ausgang an ist |
| `await hik.set_output(port, on=)` | Schaltet einen Relaisausgang ein oder aus (*write*) |
| `await hik.disks()` | Die Festplatten oder das NAS, worauf es aufzeichnet: Status, Kapazität, freier Speicher |
| `await hik.reboot()` | Startet es neu (*write*): ein bis zwei Minuten nicht erreichbar |
| `hik.door_station` | Seine Türen, Einstellungen und Lautsprecher (unten), wenn es eine Türstation ist |
| `hik.indoor_station` | Ihre Szene, Alarm, Relais und Anrufe (unten), wenn es eine Innenstation ist |
| `hik.alarm_panel` | Ihre Bereiche und Zonen (unten), wenn es eine AX-PRO-Alarmzentrale ist |
| `await hik.report()` | Was es ist und antwortet, anonymisiert, für einen Geräte-Bericht |
| `await hik.check()` | Fragt, wer es ist: löst den Fehler eines Geräts aus, das ausgefallen ist oder das Konto abweist |
| `hik.device` | Ebene 2 (unten) |

</details>

### Eine Kamera: `hik.camera`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `await camera.snapshot(stream)` | Ein JPEG jetzt, vom Hauptstream, außer bei `StreamKind.SUB` oder einer Stream-ID |
| `await camera.stream_url(stream, credentials=)` | Ihre RTSP-Adresse, auf dem Port, den das Gerät meldet; `credentials=False`, um sie zu protokollieren |
| `camera.main`, `camera.sub` | Ihre Streams, wenn das Gerät sie auflistet |
| `camera.live(stream, audio=)` | Ein Betrachter des Live-Streams für WebCodecs (`[rtsp]`), geteilt mit den anderen Betrachtern |
| `await camera.detections()` | Jede Erkennung, die sie ausführt (`Detection.MOTION`, `LINE_CROSSING`, `INTRUSION`, `FACE`, `PIR`…), und ob sie an ist |
| `await camera.switch(detection, on=)` | Schaltet eine Erkennung ein oder aus und behält ihre Einstellungen (*write*) |
| `await camera.recorded_days(year, month)` | Die Tage eines Monats mit Aufzeichnungen |
| `await camera.recordings(start, end)` | Die Aufzeichnungen, die einen Zeitraum überlappen, älteste zuerst |
| `camera.download(recording)` | Eine aufgezeichnete Datei, Stück für Stück (`async for`) |
| `await camera.image()` | Jede Einstellung ihres Bildes, mit Bereich oder Auswahl und ihrem Wert |
| `await camera.set_image(setting, value)` | Ändert eine Einstellung des Bildes (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | Ob ihre Privatsphärenmaske an ist; schaltet sie ein oder aus (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | Die Texte, die sie über ihr Bild schreibt; ändert einen und schreibt nur, was sich ändert (*write*) |
| `await camera.presets()`, `goto(preset)` | Ihre PTZ-Presets; fährt zu einem |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | Bewegt weiter bis `stop()`, jede Geschwindigkeit von -100 bis 100 |
| `await camera.step(direction)` | Stupst sie einen Schritt an: `pan_left`, `tilt_up`, `zoom_in`… |

</details>

### Ereignisse: `hik.events`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `events.sources` | Die Ereignisse, die es meldet: `EventSource(type, channel)`, und `source.kind` (`motion` für `vmd`) |
| `async for source, state in events.watch()` | Jedes Ereignis, das ein- oder ausgeschaltet wird, und hält währenddessen den Alert-Stream offen |
| `await events.run()` | Hält den Alert-Stream bis zum Abbruch offen, für Abonnenten |
| `events.subscribe(callback, source)` | Ruft zurück, wenn sich eine Quelle (jede, wenn None) ändert; gibt das Abbestellen zurück |
| `events.state(source)` | Wie es steht: `active`, `changed`, `count`; ein Ereignis, das es nicht mehr sendet, schaltet sich nach 5 s aus |
| `events.push(body, content_type)` | Nimmt eine Benachrichtigung entgegen, die das Gerät an einen Benachrichtigungs-Host gesendet hat, wie es der Stream täte |

</details>

### Eine Türstation: `hik.door_station`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `door.info` | Was sie hat: `doors`, `locks`, `door_name(door)`, `inputs`, `outputs`, `call_buttons`, `sub_modules`, `talk` |
| `await door.open_door(door)` | Öffnet eine Tür: pulst ihr Schloss (*write*); `NotALock`, wenn ihr Ausgang keines steuert |
| `await door.hold_door_open(door, held=)` | Hält eine Tür offen oder bringt sie zurück in den Normalzustand (*write*) |
| `await door.read_door_modes()` | Ob jede Tür ihrem Schloss folgt oder offen gehalten wird |
| `await door.call_status()` | Frei, klingelnd oder im Anruf |
| `async for ring in door.rings()` | Jedes Klingeln, wenn es beginnt, dann angenommen oder verpasst, allein aus dem Anrufstatus: für eine Türstation, die eine andere Innenstation anruft |
| `await door.talk(on_end, on_sound=)` | Öffnet ihren Lautsprecher außerhalb eines Anrufs (ISAPI-Zwei-Wege-Audio): `send()`, `play()`, `close()`; mit `on_sound=` liefert es, was ihr Mikrofon währenddessen hört |
| `await door.read_settings()`, `read_setting_values(settings)` | Die Einstellungen, die sie anbietet (Lautstärken, Türöffnungszeit und -name, Bild, Sprachansage, Streams, Bildschirm…) und ihre Werte |
| `await door.write_setting(setting, value)` | Ändert eine (*write*) |
| `await door.read_inputs()`, `read_outputs()` | Was ihre Eingänge lesen und ihre Ausgänge steuern |
| `await door.read_access_events()` | Was ihr Zutrittsprotokoll seit dem letzten Lesen sagt: wie Türen geöffnet wurden, ihre Alarme |
| `await door.read_overview()` | Die Startseite ihrer Webseite: Personen, Karten, Fingerabdrücke, Protokolleinträge (`Capacity`), Netzwerk, verbundene Geräte |
| `door.people` | Die Personen, die sie einlässt, und ihre Karten: `persons()`, `person(no)`, `cards()`, `card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | Fügt eine Person hinzu oder ändert sie, entfernt eine und ihre Karten (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | Die Karten einer Person (*write*) |
| `await door.read_door_passwords()` | Welche ihrer Türpasswörter gesetzt sind (nie, wie sie lauten) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | Setzt ein noch nicht gesetztes öffentliches Türpasswort, entfernt einige (*write*) |
| `await door.read_caller()` | Das Gerät des Anrufs: Gebäude, Einheit, Etage, Zone, Nummer, Typ |
| `await door.read_clock()` | Die Zeit, die sie führt |
| `await door.read_health()` | Ihre CPU und wie viele Clients von ihr streamen |
| `await door.read_video_clients()` | Wer ihre Videositzungen belegt: die Adresse jeder einzelnen |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | Der SIP-Server, bei dem sich ihre VoIP-Leitung registriert; richtet sie auf deinen (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | Ob die VoIP-Leitung zuerst klingelt; sorgt dafür (*write*) |
| `await door.read_p2p()` | Ob ihre VoIP-Leitungen per P2P anrufen, statt sich zu registrieren |
| `door.voip` | Das Konto jeder SIP-Leitung, bei jedem Server oder jeder Telefonanlage: `register(VoipAccount(server=…, number=…, password=…))`, `wait_registered()`, `lines()`, `limits()`; die Nummern, die sie per P2P anruft; ihre Codecs (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | Der Ton, den ein Besucher hört, während es klingelt, und was er sein darf |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | Importiert eine WAV als diesen Ton oder entfernt ihn (*write*) |
| `door.screen` | Ihr Touchscreen: `pictures()`, `add_picture()`, `remove_picture()`, `program()`, `show()`, `text()`, `set_text()`, `limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | Der Rest der Videosprechanlage: ihr Platz und ihre Verknüpfungen, ihre Ruftasten, die Nummern, die sie anruft, die Aufzüge |
| `async with door.alarms() as alarms` | Jeder Alarm, sobald er geschieht, nur über Port 8000 (`[sdk]`) |

</details>

### Eine Innenstation: `hik.indoor_station`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `indoor.info` | Was sie hat: ihre Szenen, Relais und Anrufbefehle |
| `await indoor.read_scene()`, `set_scene(scene)` | Die Szene des Haushalts (`Scene.HOME`, `OUT`…); ändert sie (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | Ob ihr Alarm scharf ist; schaltet ihn scharf oder unscharf (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | Ihre Relais; schaltet eines (*write*) |
| `await indoor.call_status()` | Frei, klingelnd oder im Gespräch |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | Nimmt ihren Anruf an, lehnt ihn ab oder beendet ihn (*write*) |
| `await indoor.open_door(door)` | Öffnet eine Tür ihrer Türstation (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | Lässt sie klingeln und sagt, was der Haushalt tut, nur über Port 8000 (`[sdk]`, *write*) |
| `await indoor.notify(title, text, picture=)` | Zeigt eine Mitteilung auf ihrem Bildschirm, nur über Port 8000 (`[sdk]`, *write*) |

</details>

### Eine Alarmzentrale: `hik.alarm_panel`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `await panel.status()` | Ihr ganzer Zustand, mit Peripherie und Batterien |
| `await panel.partitions()` | Jeder Bereich: ob und wie er scharf ist und ob er Alarm hat |
| `await panel.zones()` | Jede Zone: ihr Melder, ob sie scharf, umgangen oder im Alarm ist |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | Schaltet einen Bereich oder alle scharf, ohne oder mit Personen im Haus (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | Schaltet ihn unscharf; löscht seine Alarme (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | Nimmt eine Zone von der Scharfschaltung aus; überwacht sie wieder (*write*) |

</details>

### Über die Cloud: `[cloud]`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | Ein Konto der Hik-Connect-App; `route=` wählt einen anderen Weg |
| `await account.devices()` | Seine Geräte: Name, Modell, Seriennummer, ob jedes online ist |
| `async with aiohikvision.connect_cloud(account, device) as hik` | Das Gerät, mit demselben Objekt wie `connect()` |
| `account.at(device)` | Was die Cloud mit einem Gerät macht: `open_door()`, `snapshot()`, `live()`, `talk()`, `read_call()`, `answer_call()`, `reject_call()`, `hang_up()`, `cameras()`, `areas` |
| `async for message in account.messages()` | Das Klingeln, die Alarme und die Geräte, die offline gehen, sobald es geschieht |

</details>

### Anrufe über SIP: `[sip]`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | Der UDP-Port, der nur die Türstationen hört, die er kennt; `on_dropped` erhält die Adresse jedes anderen Datagramms (eine Tür hinter dem NAT eines Routers) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | Der Server der VoIP-Leitung der Türstation: klingelt und beantwortet, weist ab und beendet auf Befehl, auf den Ports, die Sie angeben (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | Hört zu; beendet und weist alles ab und hält an |
| `await calls.answer(call_id, video=)` | Beantwortet einen klingelnden Anruf (200 OK) |
| `await calls.reject(call_id, code)` | Weist ihn ab; mit 486 zeigt die Tür „besetzt“ |
| `await calls.hangup(call_id)` | Beendet einen beantworteten Anruf (BYE) |
| `calls.current(door)` | Der Anruf einer Türstation, der nicht beendet ist |
| `calls.register(account, on_change=)` | Macht ihn zur Nebenstelle eines anderen SIP-Servers, auch einer Innenstation: dessen Anrufe klingeln hier; `unregister(extension)` meldet sie ab |
| `calls.send_digit(call_id, "#")` | Drückt während eines beantworteten Anrufs eine Telefontaste: `#` bittet eine Innenstation, die Tür zu öffnen |
| `call.state`, `end_reason` | `CallState.RINGING`, `ANSWERED`, `ENDED`; warum er endete (`EndReason`) |
| `call.push(frame)` | Sendet einen 20-ms-G.711-Frame des Mikrofons an die Tür (`[rtp]`) |
| `call.watch()` | Ein Betrachter des Videos der Tür über den Anruf, wie der von `camera.live()` |
| `Registrar(passwords=)` | Akzeptiert das REGISTER der Türstationen: `registration(host)`; mit `passwords=` fragt er jede Leitung nach ihrem Passwort |
| `CallHistory(path, keep=, picture=)` | Die Anrufe der letzten Tage in einer SQLite-Datei, mit einem Bild von jedem: `calls()`, `picture(id)`, `remove(id)`, `clear()`; ihr `take` ist das `on_change` von `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | Der Ton der Tür in einem Browser über WebRTC, in beide Richtungen: `answer(offer)`, `play(sound)`, `close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | Wie eine Türstation ihr Audio will (40-ms-Pakete bei einer DS-KD8003) |

</details>

### Live-Video: `[rtsp]`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `async with camera.live() as view` | Tritt der Sitzung des Streams bei; `async for` liefert `DecoderConfig`, dann `VideoChunk`s ab dem letzten Schlüsselbild |
| `live(audio=True)` | Fügt `AudioConfig` und `AudioChunk`s hinzu (G.711, AAC, Opus) |
| `hik.hub`, `LiveHub` | Die Sitzungen eines Geräts, eine RTSP-Sitzung pro Stream, 10 s nach ihrem letzten Betrachter beendet |

</details>

### Ebene 2: `hik.device`

<details>
<summary>Funktionen</summary>

| | Was es tut |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | Wer es im Detail ist; was es sagt, dass es kann (`support(Domain.PTZ)`); wie es sich verhält, wo sich Geräte unterscheiden |
| `device.system` | `clock()`, `holidays()`, `set_holiday()`, `protocols()`, `proxy_channels()`, `reboot()` |
| `device.streaming` | `streams()`, `snapshot(stream, width=, height=)`, `rtsp_url()`, `sessions()` |
| `device.events` | `sources()`, `alarm_servers()`, `set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()`, `states()`, `switch()`, `armed()`, `arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | Ein Service pro Domäne; None, wo das Gerät keinen hat |
| `device.areas`, `schedules`, `overlays` | Wohin die Erkennungen einer Kamera schauen, in welcher Woche sie scharf sind, und Datum und Name über dem Bild |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | Was eine Kamera zählt, erkennt und misst: Personen, Warteschlangen, Gesichter, Kennzeichen (und Schranken), Temperaturen |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | Was wann aufgezeichnet wird, die Kameras, die ein Rekorder erreicht, das Protokoll des Geräts, sein Netzwerk und seine Konten |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | Die Wochenpläne von Türen und Personen, Fingerabdrücke und Gesichter, Kartenleser; wie eine Alarmzentrale konfiguriert ist |
| `device.link` | Ebene 1: `read_xml()`, `read_json()`, `read_text()`, `read_bytes()`, `write_xml()`, `call()` |
| `device.report()`, `summary()` | Der anonymisierte Bericht; wie es erkannt wurde, für ein Log |

</details>

### Fehler

<details>
<summary>Alle Fehler</summary>

Jeder Fehler ist ein `HikvisionError`:

| | Wann |
|---|---|
| `BadCredentials` | Das Gerät hat das Konto abgewiesen, nach einer frischen Challenge |
| `LockedOut` | Es hat das Konto oder unsere Adresse gesperrt; die Bibliothek hält an, bevor es so weit kommt |
| `Forbidden` | Dem Konto fehlt ein Recht |
| `Unreachable` | Keine Verbindung oder keine Antwort rechtzeitig |
| `SdkPortOnly` | Antwortet nicht über HTTP, aber Port 8000 antwortet: mit `sdk=True` verbinden. Es ist ein `Unreachable` |
| `Unsupported` | Nicht auf diesem Gerät oder dieser Firmware |
| `DeviceRejected` | Es hat verstanden und abgelehnt (ungültiger Wert, beschäftigt); `VerifyMismatch`, wenn es einen anderen Wert zurückliest, `PictureRefused` für ein Bildschirmbild, `NoCall`, wenn es meldet, keinen Anruf zum Annehmen, Ablehnen oder Beenden zu haben |
| `InsecureAuth` | Es verlangt eine Authentifizierung, die das Passwort preisgeben würde (Basic über unverschlüsseltes HTTP) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | Kein ISAPI-Gerät; keine Türstation; eine Tür, deren Ausgang kein Schloss steuert |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | Der Stream konnte nicht geöffnet werden; das Konto wurde abgewiesen; keine Videositzung mehr frei; kein Codec, den ein Browser dekodiert |
| `MissingExtra` | Ein Teil ohne sein Extra verwendet (auch ein `ImportError`) |
| `NotImplementedYet` | aiohikvision kann das noch nicht; nichts wurde gesendet |
| `CaptchaNeeded`, `VerificationCodeNeeded` | Die Cloud verlangt ein Captcha (ein `BadCredentials`); der Verifizierungscode eines verschlüsselten Geräts fehlt oder ist falsch |

`CallError` (ein Befehl für einen Anruf, der nicht da ist oder sich nicht in diesem Zustand befindet) und
`TalkError` (der Lautsprecher konnte nicht geöffnet werden) kommen von den Anrufen und vom Talk.

`python -m aiohikvision report <address>` und `live <address>` tun dasselbe aus einem Terminal.

</details>

## Extras

Jeder Teil ist ein Extra; die Standardinstallation hat keine Abhängigkeit, und ein Teil, der ohne
sein Extra verwendet wird, löst `MissingExtra` aus, das sagt, was zu installieren ist.

| Extra | Installiert | Wofür |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | die Geräte über ISAPI: alles oben außer den Anrufen |
| `rtsp` | av (PyAV) | Live-Video (`camera.live()`, `LiveHub`); das Video eines Anrufs, mit PyAV gelesen (`VideoSource.PYAV`) |
| `sip` | aiosipua | die Anrufe von Türstationen |
| `rtp` | audioop-lts | RTP und G.711: der Ton von Anrufen |
| `crypto` | cryptography | verschlüsselte Program Streams von Aufzeichnungen |
| `cgi` | `[isapi]` | ältere Kameras, die CGI von Hikvision und kein ISAPI haben ([zuerst lesen](#das-extra-cgi)) |
| `sdk` | cryptography | ISAPI und Schnappschüsse über Port 8000, den des SDK von Hikvision: nur für das, was ISAPI über HTTP nicht erreicht ([zuerst lesen](#das-extra-sdk)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | ein Gerät, das dein Netzwerk nicht erreicht, über die Cloud von Hikvision, mit Benutzer und Passwort der Hik-Connect-App ([zuerst lesen](#das-extra-cloud)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | das Video eines Anrufs, mit aiortc empfangen (`VideoSource.AIORTC`; `VideoSource.PYAV` braucht nur PyAV); der RTP-Parser von aiortc (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | der Ton einer Türstation in einem Browser, in beide Richtungen, über WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | Ersatz für hikvision und hikconnect ([so nutzt du ihn](#der-umstieg)) |
| `all` | alles | |

### Das Extra `cgi`

> [!WARNING]
> - Nutze `cgi` nur für eine Kamera, die ISAPI nicht unterstützt.
> - Aktualisiere zuerst die Firmware der Kamera und prüfe, ob sie ISAPI jetzt unterstützt.
> - Hikvision hat [CGI in seinen IP-Kameras im Juni 2022
>   eingestellt](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf):
>   neue Projekte sollten ISAPI nutzen.
> - Eine so alte Kamera nimmt vielleicht nur die Anmeldung mit Basic an, und über HTTP kann jeder im
>   Netzwerk das Passwort lesen. `connect()` lehnt sie ab, außer mit `allow_basic_over_http=True`.

CGI ist das, was ISAPI war, bevor es sein Präfix bekam: dieselben Ressourcen, ohne `/ISAPI` davor. Es
gibt nichts auszuwählen: Hat eine Kamera kein ISAPI, sucht `connect()` ihr CGI und nutzt es, und
`hik.device.link.cgi` ist dann `True`. Es wurde nur mit simulierten Geräten getestet:
[sag uns](https://github.com/webysther/aio-hikvision/issues), ob es mit deiner Kamera funktioniert.

| CGI-Pfad | Was du bekommst |
|---|---|
| `/System` | wer die Kamera ist, ihre Uhr, ihr Protokoll und ihre Festplatten: `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | ihre Bilder und ihr Video: `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | die Einstellungen des Bildes und was darüber geschrieben wird: `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | ihre Bewegungserkennung und wo sie hinschaut: `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | die Ereignisse, sobald sie passieren, und wann jedes scharf ist: `hik.events`, `hik.device.schedules` |
| `/Record` | wann sie aufzeichnet: `hik.device.recorder` |
| `/PTZCtrl` | sie bewegen, und ihre Voreinstellungen: `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | ihre Alarmeingänge und -ausgänge: `hik.ports`, `hik.set_output()` |
| `/Network` | ihr Netzwerk: `hik.device.network` |

Mehr gibt es dort nicht: Was ISAPI später hinzufügte, etwa die intelligenten Erkennungen und die Suche
in den Aufzeichnungen, fehlt. Außer dem Schalter der Bewegungserkennung wurde das Ändern einer Kamera auf
diesem Weg nie an einer echten ausprobiert: Das Log sagt es beim ersten Mal.

![Von PSIA über das SDK und CGI zu ISAPI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.de.svg)

Warum etwas so Altes unterstützen? Eine Kamera, die noch funktioniert, sollte nicht zu Müll werden, weil
ihre API veraltet ist. Diesen Grund nennt auch Home Assistant dafür, Geräte über
[Infrarot](https://www.home-assistant.io/blog/2026/04/01/release-20264/) und
[Funk](https://www.home-assistant.io/blog/2026/05/06/release-20265/) zu steuern: die Lebensdauer
vorhandener Geräte zu verlängern und Elektroschrott zu verringern.

> [!NOTE]
> PSIA, noch älter, wird nicht unterstützt: Keines der Projekte, denen aiohikvision folgt, nutzt es. Wenn
> deine Kamera nichts Neueres hat, [öffne ein Issue](https://github.com/webysther/aio-hikvision/issues) und frag danach.

### Das Extra `sdk`

> [!WARNING]
> - Nutze `sdk` nur für ein Gerät, das ISAPI über HTTP nicht unterstützt, oder für etwas, das
>   es nur über das SDK gibt (unten aufgelistet).
> - Aktualisiere zuerst die Firmware des Geräts und prüfe, ob es ISAPI jetzt unterstützt.
> - Hikvision veröffentlicht sein SDK noch, empfiehlt es für neue Projekte aber nicht mehr: es
>   [empfiehlt die Integration über seine
>   API](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

`connect(host, username, password, sdk=True)` sendet dieselben ISAPI-Anfragen über Port 8000:
Lesen, Ändern und Schnappschüsse funktionieren wie über HTTP. Die Firmware muss ISAPI haben,
auch wenn sie es nicht über HTTP anbietet. Ereignisse und Sprache laufen über die eigenen
Kanäle des Ports; Downloads und Dateien brauchen HTTP. Es ist reines Python, ohne eine Datei
des SDK: der Datenverkehr des SDK wurde gelesen, und es wurden Tests geschrieben, bis die
Bibliothek dasselbe sendete und dieselben Antworten bekam. Lesen, Schnappschüsse, Bewegung und
die Alarme einer Sprechanlage wurden an einem echten DS-KD8003 (V3.7.3) geprüft; der Rest wurde
noch an keinem echten Gerät ausprobiert, und das Log sagt es.

Was es nur über das SDK gibt, und ob `sdk` es schon kann:

| Nur über das SDK | Mit `sdk` |
|---|---|
| Ein Gerät, das nur auf Port 8000 antwortet | Ja |
| Eine Innenstation klingeln lassen | Ja, noch an keinem echten Gerät ausprobiert: `hik.indoor_station.ring()` |
| Ein Hinweis mit Text und Bild auf einer Innenstation | Ja, noch an keinem echten Gerät ausprobiert: `hik.indoor_station.notify()` |
| Die Alarme einer Sprechanlage, sobald sie auftreten: SOS, Smart Lock… | Ja: `hik.door_station.alarms()` |
| Die Bewegung einer Türstation ohne Ereignisstrom | Ja: `hik.events` |
| Über eine Türstation ohne Zwei-Wege-Audio per ISAPI sprechen | Ja, noch an keinem echten Gerät ausprobiert: `hik.door_station.talk()` |

### Das Extra `cloud`

> [!WARNING]
> Uns ist niemand bekannt, der es mit einem echten Konto verwendet hat: Es wurde nur mit simulierten
> Clouds getestet. Hikvision dokumentiert die API der Hik-Connect-App nicht und kann sie jederzeit
> ändern, und wir haben nicht gelesen, was die Bedingungen zu anderen Programmen sagen. Nimm ein eigens
> dafür angelegtes Konto, für das die Geräte freigegeben sind, und [sag uns](https://github.com/webysther/aio-hikvision/issues), ob es
> funktioniert hat.

Es erreicht ein Gerät, das dein Netzwerk nicht erreicht, mit Benutzer und Passwort der
Hik-Connect-App. `connect_cloud()` liefert dasselbe Objekt wie `connect()`:

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

Lesen, Ändern und Schnappschüsse funktionieren so. Was die Cloud selbst kann, liegt am Konto: Türen,
Anrufe, Schnappschüsse, Live-Video, Sprechen und Alarmbereiche mit `account.at(device)`, das Klingeln
und die Alarme mit `account.messages()`:

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- Behalte ein `CloudAccount` pro Konto: Es meldet sich bei der ersten Anfrage an und erneuert seine
  Sitzung. Die Cloud weist ein Konto ab, das sich zu oft anmeldet.
- Verlangt die Anmeldung ein Captcha, wird `CaptchaNeeded` ausgelöst: Zeig das Bild von
  `await account.captcha()` einer Person und gib das Gelesene an `await account.answer_captcha(code)`.
- Ein Gerät mit aktivierter Bild- und Videoverschlüsselung braucht den Verifizierungscode auf seinem
  Etikett: `connect_cloud(account, device, verification_code=...)`, ebenso bei `account.at()`.
- Ein Konto sendet höchstens fünf Anfragen pro Sekunde, geteilt unter seinen Geräten: Die Verbindung
  zu einem dauert mehrere Sekunden.
- Ereignisse (`hik.events`), Downloads und Dateien brauchen das Netzwerk des Geräts.

Das dritte Argument von `CloudAccount` wählt einen anderen Weg. Hik-Connect for Teams hat eine
offizielle API, die die Schlüssel des Kontos nimmt und nur XML und JSON weiterleitet: keine
Schnappschüsse, kein Video, kein Ton, keine Nachrichten.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

Für einen eigenen Weg schreib eine Klasse, die `aiohikvision.CloudRoute` implementiert.

Der Bericht eines solchen Geräts: `python -m aiohikvision report <serial> --cloud --username <user>`,
oder, mit einem Teams-Konto, `--cloud europe --username <appKey>`.

## Andere Projekte

### Warum noch ein Projekt?

| Bibliothek | Was es ist | Abgedeckt |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | Die Bibliothek von [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) im Kern von Home Assistant | 100 % |
| [hikvision](https://github.com/fbradyirl/hikvision) | Die Bewegungserkennung älterer Kameras von [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) im Kern von Home Assistant | 100 % |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | Die Alarmzentrale AX PRO | 100 % |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | Geräte über die Cloud der Hik-Connect-App | 100 % |

| Projekt | Was es ist | Abgedeckt |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | Tür- und Innenstationen: das Add-on Hikvision Doorbell | 100 % |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Kameras und Rekorder in Home Assistant; nicht mehr gepflegt, steig auf [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) um | 100 % |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | Der Alarmstream in Home Assistant; nicht mehr gepflegt, steig auf [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) um | 100 % |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | Ein SIP-Server für Türstationen, per WebRTC mit dem Browser verbunden | 100 % |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | Spricht über eine Türstation und spielt Dateien darauf ab; seit November 2025 unverändert, zum Sprechen aus Home Assistant nimm [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100 % |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Klingel und Türen in Home Assistant, über ISAPI | 100 % |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | 2-Draht-Sprechanlagen in Home Assistant, über das SDK von Hikvision | 100 % |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | Eine Türstation als Apple-HomeKit-Videotürklingel | 100 % |

Keines davon reicht allein:

![Zwölf Projekte für Hikvision als Kreise, die sich teilweise überschneiden: Das größte hat 41 der 103 Funktionen, und für alle braucht es 10 Projekte](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.de.svg)

Also geschah, was immer geschieht:

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="Comic: Es gibt 14 konkurrierende Standards; jemand schafft einen, der alle Anwendungsfälle abdeckt; bald gibt es 15 konkurrierende Standards"></a>

Mit einem Unterschied: Diese hier kann, [was jedes der anderen kann](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md):

![Was aiohikvision von jedem Projekt abdeckt, als Mengen: jedes ein Kreis, so groß wie seine Funktionen, ganz in dem von aiohikvision](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.de.svg)

[Der Umstieg](https://github.com/webysther/aio-hikvision/blob/main/README.de.md#der-umstieg) von hikvision
oder hikconnect heißt: den Import ändern.

### Der Umstieg

aiohikvision will die eine Bibliothek sein, die die Hikvision-Projekte brauchen.
Um von einer anderen Bibliothek umzusteigen, installiere das Extra `shim` und ändere den Import; dein Code bleibt:

```bash
pip install "aiohikvision[shim]"
```

| Bibliothek | Davor | Danach |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

Jeder Ersatz hat alle Methoden des Originals, mit denselben Namen, Argumenten, Antworten und Fehlern;
die Arbeit macht aiohikvision. Wo er abweicht, steht im Docstring des jeweiligen Moduls.
Für neuen Code ist die eigene API von aiohikvision die bessere Wahl.

## Qualität

Mehr als 4400 Tests halten die Bibliothek zusammen, und nichts wird veröffentlicht, solange eines davon scheitert:

- **100 % Abdeckung.** Das ist das Minimum, kein Ziel: Bei 99,99 % scheitert die CI.
- **mypy strict**, für die Bibliothek und ihre Tests.
- **Warnungen sind Fehler**: Etwas Veraltetes in einer Abhängigkeit lässt die Tests scheitern, bevor es dich erreicht.

## Entwicklung

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

Die Tests erreichen nie ein Gerät: Sie laufen gegen Doubles der gemessenen
(`tests/fakes`), mit anonymisierten Antworten. Um ein echtes auszuprobieren, kopiere `.env.example` nach `.env`
(Git ignoriert sie), trage Adresse und Konto ein und führe `uv run pytest -m device -s` aus:
Diese Tests lesen nur (jede Anfrage, die das Gerät ändern könnte, scheitert, bevor sie es verlässt) und
geben aus, was sie gemessen haben. Die Beispiele oben lesen dieselben Variablen: `set -a; . ./.env; set +a`
exportiert sie in deine Shell.
