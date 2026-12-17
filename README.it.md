<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · **Italiano**

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![test: 4400+](https://img.shields.io/badge/test-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#qualità)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

La libreria per Hikvision: tutti i dispositivi e i protocolli, senza compromessi.

```sh
pip install "aiohikvision[all]"
```

| Costruiti su di essa                                                                                 | In Home Assistant                                      |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | Telecamere, videoregistratori e citofoni               |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | Postazione interna virtuale di un citofono             |

Copre anche [tutte le funzioni di più di 10 progetti](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#perché-un-altro-progetto).

## Indice

- [Che cosa raggiunge](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#che-cosa-raggiunge)
- [Primi passi](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#primi-passi)
  - [Un'immagine e un flusso](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#unimmagine-e-un-flusso)
  - [Cosa supporta](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#cosa-supporta)
  - [I suoi eventi](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#i-suoi-eventi)
  - [Cosa commuta](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#cosa-commuta)
  - [Video live](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#video-live)
- [Citofoni](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#citofoni)
  - [Porte e altoparlante](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#porte-e-altoparlante)
  - [Le sue chiamate, via SIP](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#le-sue-chiamate-via-sip)
- [Aiutaci a supportare il tuo dispositivo](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#aiutaci-a-supportare-il-tuo-dispositivo)
- [Quando qualcosa non funziona](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#quando-qualcosa-non-funziona)
- [Per andare oltre](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#per-andare-oltre)
  - [Tre livelli](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#tre-livelli)
  - [Come differiscono i dispositivi](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#come-differiscono-i-dispositivi)
- [Tutto ciò che fa](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#tutto-ciò-che-fa)
  - [Il dispositivo: `hik`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#il-dispositivo-hik)
  - [Una telecamera: `hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#una-telecamera-hikcamera)
  - [Eventi: `hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#eventi-hikevents)
  - [Un citofono: `hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#un-citofono-hikdoor_station)
  - [Una postazione interna: `hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#una-postazione-interna-hikindoor_station)
  - [Una centrale d'allarme: `hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#una-centrale-dallarme-hikalarm_panel)
  - [Attraverso il cloud: `[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#attraverso-il-cloud-cloud)
  - [Chiamate via SIP: `[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#chiamate-via-sip-sip)
  - [Video live: `[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#video-live-rtsp)
  - [Livello 2: `hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#livello-2-hikdevice)
  - [Errori](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#errori)
- [Extra](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#extra)
  - [L'extra `cgi`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#lextra-cgi)
  - [L'extra `sdk`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#lextra-sdk)
  - [L'extra `cloud`](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#lextra-cloud)
- [Altri progetti](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#altri-progetti)
  - [Perché un altro progetto?](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#perché-un-altro-progetto)
  - [Migrare ad aiohikvision](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#migrare-ad-aiohikvision)
- [Qualità](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#qualità)
- [Sviluppo](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#sviluppo)

## Che cosa raggiunge

| Dispositivo | | Che cosa ottieni |
|---|---|---|
| [Telecamere](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | immagini, video live, registrazioni, rilevamenti, PTZ; conteggio persone, volti, targhe, temperature |
| [Registratori](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | lo stesso per ogni telecamera che registra, i suoi dischi e le telecamere che raggiunge |
| [Citofoni](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | porte, chiamate, conversazione, persone, tessere e password, il touch screen, l'intero videocitofono |
| [Postazioni interne](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | la sua scena, allarme, relè e chiamate; farla squillare e mostrare un avviso sul suo schermo |
| [Controllo accessi](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | impronte, volti, lettori di tessere, i piani settimanali di porte e persone |
| [Centrali d'allarme AX PRO](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | le sue partizioni e zone, inserire, disinserire, escludere zone |

Ogni tipo nel dettaglio, come la libreria lo riconosce, i rapporti ricevuti e ciò che è ancora sconosciuto: [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>Dispositivi testati (82)</summary>

| Dispositivo | Modello | Firmware | Testato |
|---|---|---|---|
| Telecamere | DS-2CD1047G3H-LIU | V5.11.0 | Parziale |
| Telecamere | DS-2CD1343G2-LIU | V5.8.10 | Parziale |
| Telecamere | DS-2CD1643G2-LIZSU | V5.8.10 | Parziale |
| Telecamere | DS-2CD20126G3-IUY | V5.8.3 | Sì |
| Telecamere | DS-2CD2023G2-IU | V5.7.0 | Sì |
| Telecamere | DS-2CD2046G2-IU | V5.7.17 | Parziale |
| Telecamere | DS-2CD2132F-IS | V5.2.5 | Parziale |
| Telecamere | DS-2CD2146G2-ISU | V5.7.17 | Parziale |
| Telecamere | DS-2CD2187G3-LIS2UY | V5.8.40 | Sì |
| Telecamere | DS-2CD2346G2-ISU/SL | V5.7.23 | Sì |
| Telecamere | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | Parziale |
| Telecamere | DS-2CD2347G3-LIY | V5.8.13 | Parziale |
| Telecamere | DS-2CD2366G2-ISU/SL | V5.7.13 | Parziale |
| Telecamere | DS-2CD2386G2-ISU/SL | V5.7.18 | Parziale |
| Telecamere | DS-2CD2387G2P-LSU/SL | V5.7.20 | Sì |
| Telecamere | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Sì |
| Telecamere | DS-2CD2425FWD-IW | V5.5.5 | Parziale |
| Telecamere | DS-2CD2443G0-IW | V5.6.5 | Parziale |
| Telecamere | DS-2CD2532F-IWS | V5.2.0 | Parziale |
| Telecamere | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Sì |
| Telecamere | DS-2CD2T47G1-L | V5.6.820 | Parziale |
| Telecamere | DS-2CD2T87G2-L | V5.7.23 | Sì |
| Telecamere | DS-2CD4A26FWD-IZS/P | V5.4.7 | Parziale |
| Telecamere | DS-I253M(C) | V5.7.3 | Sì |
| Telecamere | DS-2DE3A400BW-DE | V5.8.0 | Parziale |
| Telecamere | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | Sì |
| Telecamere | DS-2SC3Q140MY-TE | V5.7.12 | Parziale |
| Telecamere | DS-2SE4C425MWG-E/26 | V5.8.1 | Parziale |
| Telecamere | PTZ-N4MP-P | V5.8.1 | Parziale |
| Telecamere | DS-2TD1228-2/QA | V5.5.98 | Parziale |
| Registratori | DS-7104HQHI-K1 | V3.5.37 | Sì |
| Registratori | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | Parziale |
| Registratori | DS-7108N-SN/P | V3.0.13 | Parziale |
| Registratori | DS-7208HQHI-K1 | V4.20.000 | Parziale |
| Registratori | DS-7208HQHI-K1/E | V4.30.210 | Parziale |
| Registratori | DS-7608NI-E2/A | V3.4.92 | Parziale |
| Registratori | DS-7608NI-I2 | V4.31.108 | Parziale |
| Registratori | DS-7608NI-I2/8P | V4.50.015 | Parziale |
| Registratori | DS-7608NI-K1/8P | V4.75.206 | Parziale |
| Registratori | DS-7608NI-K2 | V4.32.115 | Parziale |
| Registratori | DS-7608NI-Q2/8P | V4.75.200 | Parziale |
| Registratori | DS-7608NXI-I2/8P/4S | V4.1.18 | Sì |
| Registratori | DS-7608NXI-I2/8P/S | V5.04.066 | Sì |
| Registratori | DS-7608NXI-K2/8P | V4.76.015 | Parziale |
| Registratori | DS-7616NI-E2/16P | V3.4.96 | Parziale |
| Registratori | DS-7616NI-K2 | V4.74.210 | Parziale |
| Registratori | DS-7616NI-M2/16P | V4.61.430 | Parziale |
| Registratori | DS-7616NI-Q2/16P | V4.30.097 | Parziale |
| Registratori | DS-7616NXI-K2 | V4.76.005 | Parziale |
| Registratori | DS-7616NXI-K2(D) | V4.84.100 | Parziale |
| Registratori | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | Parziale |
| Registratori | DS-7932N-Z4/X(B) | V4.84.000 | Parziale |
| Registratori | ERI-K104-P4 | V3.4.100 | Parziale |
| Registratori | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | Parziale |
| Registratori | HWN-4108MH | V4.32.110 | Parziale |
| Registratori | iDS-7204HUHI-M1/E | V4.75.011 | Parziale |
| Registratori | iDS-7204HUHI-M1/FA/A | V4.26.120 | Parziale |
| Registratori | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | Parziale |
| Registratori | iDS-7208HUHI-M1/S | V4.26.131 | Parziale |
| Registratori | N46PCK | V4.30.216 | Parziale |
| Registratori | NVR-104MH-C/4P | V4.83.006 | Parziale |
| Citofoni | DS-KD-TDM | V1.0.3 | Sì |
| Citofoni | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | Sì |
| Citofoni | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | Sì |
| Citofoni | DS-KV6113-WPE1(C) | V2.2.65 | Sì |
| Citofoni | DS-KV8213-WME1(C) | V2.2.77 | Parziale |
| Citofoni | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | Parziale |
| Citofoni | VDM10-VM-POE-2.0 | V3.7.1 | Parziale |
| Postazioni interne | DS-KH6320-WTE1 | V2.2.20 | Parziale |
| Postazioni interne | DS-KH8301-WT | V1.5.1 | Parziale |
| Centrali d'allarme AX PRO | DS-PHA20-P | V1.3.2 | Parziale |
| Centrali d'allarme AX PRO | DS-PWA32-HG | V1.0.8 | Parziale |
| Centrali d'allarme AX PRO | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Parziale |
| Centrali d'allarme AX PRO | DS-PWA48-M-WB | V1.2.51 | Parziale |
| Centrali d'allarme AX PRO | DS-PWA64-L-WE | V1.2.9 | Parziale |
| Centrali d'allarme AX PRO | DS-PWA96-M-WB/12V | V1.2.8 | Parziale |
| Centrali d'allarme AX PRO | DS-PWA96-M-WE | V1.2.9 | Parziale |
| Centrali d'allarme AX PRO | DS-PWA96-M2H-WE | V1.2.88 | Parziale |
| Controllo accessi | DS-K1T341AM | V3.2.30 | Parziale |
| Controllo accessi | DS-K1T341M | V3.2.30 | Parziale |
| Controllo accessi | DS-K1T342MFWX | V3.16.1 | Parziale |
| Controllo accessi | DS-K1T343MWX | V3.14.0 | Parziale |

Da dove viene ciascuno: [Dispositivi testati](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| Via | Extra | Per |
|---|---|---|
| HTTP e HTTPS (ISAPI) | `isapi` | tutto tranne le chiamate e il video live |
| HTTP, con i percorsi di prima di ISAPI (CGI) | `cgi` | vecchie telecamere senza ISAPI: il loro video, l'immagine, il PTZ, il rilevamento del movimento e gli eventi |
| RTSP | `rtsp` | video live per i browser |
| SIP e RTP | `sip` | le chiamate dei citofoni |
| Porta 8000, quella dell'SDK di Hikvision, senza l'SDK | `sdk` | dispositivi che ISAPI non raggiunge via HTTP, squilli e avvisi |
| Il cloud di Hikvision, con l'account dell'app Hik-Connect | `cloud` | dispositivi fuori dalla tua rete |

Non parla ONVIF, ISUP (EHome) né [PSIA](#lextra-cgi), e non cerca i dispositivi nella rete (SADP). Una parte non è mai stata provata su un dispositivo reale: [aiutaci a coprire il tuo](#aiutaci-a-supportare-il-tuo-dispositivo).

## Primi passi

Connettiti e chiedi al dispositivo cos'è:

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

`connect` legge il dispositivo una sola volta, solo con GET: non cambia nulla. Tutto ciò
che segue parte da `hik`; ogni funzione è elencata in
[Tutto ciò che fa](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#tutto-ciò-che-fa).

### Un'immagine e un flusso

<details>
<summary>Esempio</summary>

Ogni telecamera del dispositivo scatta un'immagine e fornisce il proprio indirizzo RTSP:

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

Entrambi usano il flusso principale; `camera.snapshot(StreamKind.SUB)` usa il flusso
secondario, un'immagine più piccola. Una telecamera o un citofono ha una sola telecamera,
`hik.camera`; un videoregistratore ne ha una per canale, `hik.cameras`. `await hik.channels()`
dice da dove viene ciascuna: la telecamera che un videoregistratore raggiunge (`channel.name`,
e `channel.online` adesso), oppure quella propria del dispositivo (`channel.local`).

</details>

### Cosa supporta

<details>
<summary>Esempio</summary>

`hik.kind` dice cos'è il dispositivo, e `hik.supports` cosa sa fare:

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

`None` in `Supports` significa che il dispositivo non l'ha detto.

</details>

### I suoi eventi

<details>
<summary>Esempio</summary>

`hik.events` dice quali eventi il dispositivo notifica, e li segue mentre si attivano e si
disattivano:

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

Un evento che il dispositivo smette di inviare si disattiva dopo 5 secondi: molti non dicono
mai quando finiscono. Un'integrazione esegue `hik.events.run()` come task a sé e sottoscrive
ogni entità, `hik.events.subscribe(entity.update, source)`, che poi legge
`hik.events.state(source)`. Un dispositivo senza eventi ha `hik.events` None.

Su alcuni dispositivi il flusso degli allarmi serve un solo client alla volta (un citofono il
cui flusso è occupato da un videoregistratore rifiuta gli altri). Un tale dispositivo può anche
inviare i suoi eventi a un host di notifica: `hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))`
punta uno dei suoi slot a un server e lo rilegge, e il server passa ogni invio a
`hik.events.push(body, content_type)`, che cambia gli stessi stati e avvisa gli stessi
sottoscrittori, con o senza il flusso.

</details>

### Cosa commuta

<details>
<summary>Esempio</summary>

Una telecamera dice quali rilevamenti esegue, e li commuta; il dispositivo elenca i suoi
ingressi di allarme e le sue uscite a relè:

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

`await hik.io_states()` dice quali ingressi sono in allarme e quali uscite attive,
`await hik.disks()` su cosa registra il dispositivo, e `await hik.reboot()` lo riavvia.
Una telecamera ha anche le sue registrazioni (`recorded_days()`, `recordings(start, end)`,
`download()`), le impostazioni della sua immagine come le descrivono le sue capacità
(`image()`, `set_image()`), la maschera di privacy, e il PTZ (`presets()`, `goto()`, `move()`,
`stop()`, e `step()` per spostarla di poco).

</details>

### Video live

<details>
<summary>Esempio</summary>

`camera.live()` riproduce un flusso via RTSP (con [PyAV](https://pyav.basswood-io.com/), l'FFmpeg
che Home Assistant include già) e lo passa, non decodificato, come lo accettano i decoder
[WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) di un browser:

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

Passali al browser man mano che arrivano: un `DecoderConfig` è `decoder.configure({codec})`,
e ogni `VideoChunk` un `EncodedVideoChunk` (`type` key o delta, `timestamp` in microsecondi,
`data` in Annex B). Ogni codec che una telecamera offre e che un browser decodifica viene
riprodotto: H.264, H.265 (dove il browser lo decodifica: chiedi a `VideoDecoder.isConfigSupported`),
e MJPEG, i cui chunk sono immagini JPEG (codec `jpeg`). `live(audio=True)` aggiunge l'audio:
un `AudioConfig`, poi `AudioChunk` per un `AudioDecoder` (G.711, AAC o Opus).

Gli spettatori di un flusso condividono una sola sessione RTSP, che termina 10 secondi dopo
l'uscita dell'ultimo: un dispositivo ne serve solo alcune. Un nuovo spettatore parte subito,
dall'ultima immagine chiave.
`python -m aiohikvision live <address>` riproduce un flusso per 10 secondi da un terminale, e
dice come è arrivato: il suo codec, quanto ha richiesto la prima immagine, le immagini al secondo.

</details>

## Citofoni

### Porte e altoparlante

Un citofono ha `hik.door_station`: apre le porte, dice cosa ha il citofono, e riproduce
audio dal suo altoparlante fuori da una chiamata:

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

`await door.read_overview()` legge ciò che mostra la home della sua pagina web: le persone,
le tessere, le impronte digitali e le voci del registro accessi, ciascuna `Capacity(used, total)`;
se la sua rete cablata è connessa e se è online su Hik-Connect; e i citofoni e le postazioni
interne collegati, `LinkedDevices(online, offline)`. Ciò a cui non risponde è None.

`door.people` contiene le persone che lascia entrare e le loro tessere: leggile, aggiungi o
modifica una persona (le sue porte, e quando può aprirle), assegna o ritira una tessera. Nomi,
numeri di tessera e password sono dati personali: la libreria non li registra mai nel log, e
non restituisce alcuna password. `set_door_password()` imposta una delle sue 16 password
pubbliche della porta, che aprono una serratura dalla tastiera; una già impostata va prima
rimossa con `remove_door_passwords()`, che il citofono accetta solo con la password
dell'account, come la richiede la sua pagina web.

### Le sue chiamate, via SIP

Un citofono chiama via SIP (`pip install "aiohikvision[sip]"`): la libreria è il server della
sua linea VoIP e risponde, rifiuta o chiude le sue chiamate
([perché SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)):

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

Durante una chiamata a cui si è risposto, `call.push(frame)` invia il tuo microfono alla porta
(G.711, nei pacchetti del suo profilo), e `CallServer(on_audio=...)` passa l'audio della porta
([perché](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
`rtp_parser` sceglie cosa legge il suo RTP: `RtpParser.STDLIB` (il predefinito, la libreria
standard) o `RtpParser.AIORTC` (il parser di aiortc, con l'extra `video`). I loro valori sono
stringhe, così un'applicazione può offrire la scelta come opzione.
Per ricevere l'immagine H.264 della porta su quella chiamata invece che via RTSP, imposta
`video=VideoAnswer.RECEIVE` (ogni chiamata) o rispondi con `answer(call_id,
video=VideoAnswer.RECEIVE)` (quella chiamata), e scegli cosa la riceve:
`video_source=VideoSource.AIORTC` (il predefinito, l'extra `video`) o `VideoSource.PYAV`
(solo PyAV, l'extra `rtsp`). Leggila con `async with call.watch() as view`, come spettatore di
un `LiveHub` (`DecoderConfig`, poi `VideoChunk` dall'ultima immagine chiave, fino alla fine
della chiamata), oppure prendi ogni elemento con `on_video(call, item)`. Un video che non può
partire lascia la chiamata risposta senza di esso (`call.receives_video`).

`CallServer(rtp_ports=range(40000, 40100))` tiene le chiamate su quelle porte UDP, per un container
senza la rete dell'host. `Registrar(passwords={"100": "…"})` chiede al citofono la password della sua
linea. E `CallHistory` conserva le chiamate degli ultimi giorni in un file:

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # la più recente per prima; quelle di oltre 30 giorni vengono cancellate
    print(past.started_at, past.caller, past.outcome)  # risposta, rifiutata o persa
```

Perché una pagina senta il citofono e gli parli via WebRTC, `BrowserSound` (l'extra `webrtc`) risponde
alla sua offerta. Il suono resta il G.711 del citofono; nessun server fuori dalla tua rete viene
interrogato:

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # l'SDP dell'RTCPeerConnection della pagina, e ciò che le si restituisce
browser.play(sound)  # ogni pezzo di on_audio
```

Al contrario, il server delle chiamate può essere un interno di un altro server SIP, le cui chiamate
squillano allora allo stesso modo. Il citofono resta com'è, e una postazione interna Hikvision continua a squillare:

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # interno 5 di una postazione interna
extension = calls.register(ExtensionAccount(server, "200", password))  # di Asterisk, FreePBX, VoIP Stack
```

`extension.state` dice se il server lo ha accettato. Le postazioni interne chiedono di aggiungervi prima
l'interno; questo è stato provato con una controfigura, non ancora con una vera.

`scripts/door_server.py` esegue la libreria come server di un citofono reale, da un
terminale. Ciò che fa il citofono, misurato, è in
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured):
punta la sua linea VoIP al tuo server, e imposta il suo audio SIP solo su G.711.

## Aiutaci a supportare il tuo dispositivo

Genera il rapporto del tuo dispositivo e inviacelo:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

Chiede la password, stampa ciò che la libreria ricava dal dispositivo e scrive un file. Il
file contiene le risposte del dispositivo, **anonimizzate** (niente account, indirizzo, numero
di serie o nomi), e le righe contrassegnate con `!` sono ciò che alla libreria manca per
quel dispositivo. Leggilo, poi
[apri un rapporto del dispositivo](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
e allegalo: diventa un test, e il supporto al tuo modello.

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
dice che cosa si sa di ogni tipo di dispositivo e a che cosa ha portato ogni rapporto.

Per il log di debug, attiva il logger `aiohikvision`:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

Dice una volta come è stato riconosciuto il dispositivo, i suoi flussi, e ogni richiesta che
fallisce, e nulla per quelle che funzionano.

## Quando qualcosa non funziona

Hikvision produce molti più dispositivi di quelli che abbiamo. Parte di ciò che aiohikvision scrive
segue la documentazione di Hikvision e non è mai stata provata su un dispositivo vero: il log lo dice
la prima volta che la usi. Il resto non è ancora scritto e solleva `NotImplementedYet`, che dice cosa
manca. Puoi cambiare le cose, partendo dal più facile:

- **[Invia il rapporto del tuo dispositivo](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#aiutaci-a-supportare-il-tuo-dispositivo).** Le righe contrassegnate con `+` sono ciò che il
  tuo dispositivo offre e aiohikvision non sa ancora fare: di' quali ti servono.
- **Dicci se ha funzionato** quando il log avvisa che qualcosa non è mai stato provato: basta un
  minuto, e l'avviso sparisce per tutti.
- **Prova una beta.** Noi la scriviamo, tu ci dici se ha funzionato.
- **Presta o dona un dispositivo**, anche vecchio o con una parte rotta. Scrivilo nella issue,
  senza il tuo indirizzo: ci accordiamo in privato su come spedirlo.

## Per andare oltre

### Tre livelli

La libreria è costruita su tre livelli, come i construct dell'
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). Ogni livello è fatto di
quello sotto, risponde di più con meno codice ed è meno flessibile; quando uno non basta,
scendi:

| Livello | Cosa | Per scendere |
|---|---|---|
| 3 | `aiohikvision.connect()` → `Hikvision`, `Camera`, `Supports`: le domande che un'integrazione pone | `hik.device` |
| 2 | `Device`: identità, capacità, le regole di ogni modello e firmware, un servizio per dominio (`device.streaming`) | `device.link` |
| 1 | `IsapiLink` e i parser: un documento ISAPI alla volta, per intero | |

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

### Come differiscono i dispositivi

I dispositivi differiscono per modello, e per firmware dello stesso modello: un DS-KD8003
riproduce l'audio di una chiamata lentamente a meno che ogni pacchetto RTP non porti 40 ms.
Ogni differenza è un comportamento, stabilito da regole di modello e firmware (`KNOWN_RULES`,
ciascuna con dove è stata osservata).

![Ciò che fa la maggior parte dei dispositivi Hikvision, in linee, e dove ogni firmware le spezza: 7 dispositivi, tutti diversi, tre dei quali con la stessa V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.it.svg)

Dove è stata osservata ognuna, senza dispositivo né extra: questa libreria ha misurato uno dei
dispositivi, e altri progetti hanno riferito gli altri:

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

Per un dispositivo che la libreria non conosce ancora,
fornisci le tue regole:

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

`overrides=BehaviourPatch(...)` prevale su ogni regola.

## Tutto ciò che fa

Ogni funzione, per ciò a cui appartiene. Quelle contrassegnate *write* modificano il
dispositivo, e rileggono ciò che hanno scritto.

### Il dispositivo: `hik`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | Si connette e legge il dispositivo una sola volta, solo GET; uscendo dal blocco lo chiude. Opzioni: `session=` (una sessione aiohttp), `port=`, `https=`, `ssl_context=`, `trusted=`, `session_login=`, `allow_basic_over_http=`, `rtsp_port=`, `rules=`, `overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | Chi è; `id` è stabile, per gli ID univoci |
| `hik.kind` | `Kind.CAMERA`, `RECORDER`, `DOOR_STATION`, `INDOOR_STATION` o `OTHER` |
| `hik.supports` | Cosa sa fare: snapshot, streaming, eventi, smart, PTZ, audio bidirezionale, citofonia, porte, festività, ingressi, uscite (None dove non lo dice) |
| `hik.cameras`, `hik.camera` | Le sue telecamere, una per canale; `camera` è la prima |
| `await hik.channels()` | Da dove viene ogni telecamera: quella di un videoregistratore (`name`, `online` adesso) o la propria (`local`) |
| `hik.events` | I suoi eventi (sotto); None quando non ne ha |
| `hik.ports` | I suoi ingressi di allarme e le uscite a relè, anche quelli delle telecamere di un videoregistratore |
| `await hik.io_states()` | Se ogni ingresso è in allarme e ogni uscita attiva |
| `await hik.set_output(port, on=)` | Attiva o disattiva un'uscita a relè (*write*) |
| `await hik.disks()` | I dischi o il NAS su cui registra: stato, capacità, spazio libero |
| `await hik.reboot()` | Lo riavvia (*write*): irraggiungibile per un minuto o due |
| `hik.door_station` | Le sue porte, impostazioni e altoparlante (sotto), quando è un citofono |
| `hik.indoor_station` | La sua scena, allarme, relè e chiamate (sotto), quando è una postazione interna |
| `hik.alarm_panel` | Le sue partizioni e zone (sotto), quando è una centrale d'allarme AX PRO |
| `await hik.report()` | Cos'è e cosa risponde, anonimizzato, per un rapporto del dispositivo |
| `await hik.check()` | Chiede chi è: solleva l'errore di un dispositivo spento o che rifiuta l'account |
| `hik.device` | Livello 2 (sotto) |

</details>

### Una telecamera: `hik.camera`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `await camera.snapshot(stream)` | Un JPEG adesso, del flusso principale salvo `StreamKind.SUB` o un id di flusso |
| `await camera.stream_url(stream, credentials=)` | Il suo indirizzo RTSP, sulla porta che il dispositivo indica; `credentials=False` per registrarlo nel log |
| `camera.main`, `camera.sub` | I suoi flussi, quando il dispositivo li elenca |
| `camera.live(stream, audio=)` | Uno spettatore del flusso live per WebCodecs (`[rtsp]`), condiviso con gli altri spettatori |
| `await camera.detections()` | Ogni rilevamento che esegue (`Detection.MOTION`, `LINE_CROSSING`, `INTRUSION`, `FACE`, `PIR`…), e se è attivo |
| `await camera.switch(detection, on=)` | Attiva o disattiva un rilevamento, mantenendone le impostazioni (*write*) |
| `await camera.recorded_days(year, month)` | I giorni di un mese con registrazioni |
| `await camera.recordings(start, end)` | Le registrazioni che si sovrappongono a un periodo, dalla più vecchia |
| `camera.download(recording)` | Un file registrato, un pezzo alla volta (`async for`) |
| `await camera.image()` | Ogni impostazione della sua immagine, con intervallo o scelte e valore |
| `await camera.set_image(setting, value)` | Cambia un'impostazione dell'immagine (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | Se la maschera di privacy è attiva; la attiva o disattiva (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | I testi che scrive sopra la sua immagine; ne cambia uno, scrivendo solo ciò che cambia (*write*) |
| `await camera.presets()`, `goto(preset)` | I suoi preset PTZ; ruota verso uno |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | Si muove finché non arriva `stop()`, ogni velocità da -100 a 100 |
| `await camera.step(direction)` | La sposta di un passo: `pan_left`, `tilt_up`, `zoom_in`… |

</details>

### Eventi: `hik.events`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `events.sources` | Gli eventi che notifica: `EventSource(type, channel)`, e `source.kind` (`motion` per `vmd`) |
| `async for source, state in events.watch()` | Ogni evento che si attiva o disattiva, mantenendo nel frattempo il flusso degli allarmi |
| `await events.run()` | Mantiene aperto il flusso degli allarmi fino all'annullamento, per i sottoscrittori |
| `events.subscribe(callback, source)` | Richiama quando una sorgente (qualsiasi, se None) cambia; restituisce l'annullamento della sottoscrizione |
| `events.state(source)` | Come si trova: `active`, `changed`, `count`; un evento che smette di inviare si disattiva dopo 5 s |
| `events.push(body, content_type)` | Accetta una notifica che il dispositivo ha inviato a un host di notifica, come farebbe il flusso |

</details>

### Un citofono: `hik.door_station`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `door.info` | Cosa ha: `doors`, `locks`, `door_name(door)`, `inputs`, `outputs`, `call_buttons`, `sub_modules`, `talk` |
| `await door.open_door(door)` | Apre una porta: dà un impulso alla serratura (*write*); `NotALock` quando la sua uscita non ne comanda nessuna |
| `await door.hold_door_open(door, held=)` | Tiene una porta aperta, o la riporta alla normalità (*write*) |
| `await door.read_door_modes()` | Se ogni porta segue la sua serratura o è tenuta aperta |
| `await door.call_status()` | Libero, in squillo o in chiamata |
| `async for ring in door.rings()` | Ogni squillo quando inizia, poi risposto o perso, dal solo stato della chiamata: per un citofono che chiama un'altra postazione interna |
| `await door.talk(on_end, on_sound=)` | Apre il suo altoparlante fuori da una chiamata (audio bidirezionale ISAPI): `send()`, `play()`, `close()`; con `on_sound=`, consegna ciò che il suo microfono sente nel frattempo |
| `await door.read_settings()`, `read_setting_values(settings)` | Le impostazioni che offre (volumi, tempo di apertura e nome della porta, immagine, messaggio vocale, flussi, schermo…) e i loro valori |
| `await door.write_setting(setting, value)` | Ne cambia una (*write*) |
| `await door.read_inputs()`, `read_outputs()` | Cosa leggono i suoi ingressi e cosa comandano le sue uscite |
| `await door.read_access_events()` | Cosa dice il suo registro accessi dall'ultima lettura: come si sono aperte le porte, i suoi allarmi |
| `await door.read_overview()` | La home della sua pagina web: persone, tessere, impronte digitali, voci del registro (`Capacity`), rete, dispositivi collegati |
| `door.people` | Le persone che lascia entrare e le loro tessere: `persons()`, `person(no)`, `cards()`, `card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | Aggiunge o modifica una persona, ne rimuove una e le sue tessere (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | Le tessere di una persona (*write*) |
| `await door.read_door_passwords()` | Quali delle sue password della porta sono impostate (mai quali sono) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | Imposta una password pubblica della porta non ancora impostata, ne rimuove alcune (*write*) |
| `await door.read_caller()` | Il dispositivo della chiamata: edificio, unità, piano, zona, numero, tipo |
| `await door.read_clock()` | L'ora che mantiene |
| `await door.read_health()` | La sua CPU, e quanti client ricevono flussi da esso |
| `await door.read_video_clients()` | Chi occupa le sue sessioni video: l'indirizzo di ciascuna |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | Il server SIP con cui si registra la sua linea VoIP; la punta al tuo (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | Se la linea VoIP squilla per prima; fa in modo che sia così (*write*) |
| `await door.read_p2p()` | Se le sue linee VoIP chiamano in P2P invece di registrarsi |
| `door.voip` | L'account di ogni linea SIP, con qualsiasi server o centralino: `register(VoipAccount(server=…, number=…, password=…))`, `wait_registered()`, `lines()`, `limits()`; i numeri che chiama in P2P; i suoi codec (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | Il tono che un visitatore sente mentre squilla, e cosa può essere |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | Importa un WAV come quel tono, o lo rimuove (*write*) |
| `door.screen` | Il suo touch screen: `pictures()`, `add_picture()`, `remove_picture()`, `program()`, `show()`, `text()`, `set_text()`, `limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | Il resto del videocitofono: il suo posto e i collegamenti, i pulsanti di chiamata, i numeri che chiama, gli ascensori |
| `async with door.alarms() as alarms` | Ogni allarme quando accade, solo attraverso la porta 8000 (`[sdk]`) |

</details>

### Una postazione interna: `hik.indoor_station`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `indoor.info` | Che cosa ha: le sue scene, relè e comandi di chiamata |
| `await indoor.read_scene()`, `set_scene(scene)` | La scena della casa (`Scene.HOME`, `OUT`…); la cambia (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | Se il suo allarme è inserito; lo inserisce o disinserisce (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | I suoi relè; ne commuta uno (*write*) |
| `await indoor.call_status()` | Libera, in squillo o in chiamata |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | Risponde alla sua chiamata, la rifiuta o la chiude (*write*) |
| `await indoor.open_door(door)` | Apre una porta del suo citofono (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | La fa squillare e dice che cosa fanno in casa, solo attraverso la porta 8000 (`[sdk]`, *write*) |
| `await indoor.notify(title, text, picture=)` | Mostra un avviso sul suo schermo, solo attraverso la porta 8000 (`[sdk]`, *write*) |

</details>

### Una centrale d'allarme: `hik.alarm_panel`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `await panel.status()` | Tutto il suo stato, con periferiche e batterie |
| `await panel.partitions()` | Ogni partizione: se e come è inserita, e se è in allarme |
| `await panel.zones()` | Ogni zona: il suo rilevatore, se è inserita, esclusa o in allarme |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | Inserisce una partizione, o tutte, senza nessuno o con persone dentro (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | La disinserisce; cancella i suoi allarmi (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | Esclude una zona dall'inserimento; la sorveglia di nuovo (*write*) |

</details>

### Attraverso il cloud: `[cloud]`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | Un account dell'app Hik-Connect; `route=` sceglie un'altra via |
| `await account.devices()` | I suoi dispositivi: nome, modello, numero di serie, se ognuno è online |
| `async with aiohikvision.connect_cloud(account, device) as hik` | Il dispositivo, con lo stesso oggetto di `connect()` |
| `account.at(device)` | Che cosa fa il cloud con un dispositivo: `open_door()`, `snapshot()`, `live()`, `talk()`, `read_call()`, `answer_call()`, `reject_call()`, `hang_up()`, `cameras()`, `areas` |
| `async for message in account.messages()` | Gli squilli, gli allarmi e i dispositivi scollegati, quando accade |

</details>

### Chiamate via SIP: `[sip]`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | La porta UDP, che ascolta solo i citofoni che conosce; `on_dropped` riceve l'indirizzo di ogni altro datagramma (un citofono dietro il NAT di un router) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | Il server della linea VoIP del citofono: squilla, e risponde, rifiuta e chiude su comando, sulle porte che indichi (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | Si mette in ascolto; chiude e rifiuta tutto, e si ferma |
| `await calls.answer(call_id, video=)` | Risponde a una chiamata in squillo (200 OK) |
| `await calls.reject(call_id, code)` | La rifiuta; con 486 la porta mostra "occupato" |
| `await calls.hangup(call_id)` | Chiude una chiamata a cui si è risposto (BYE) |
| `calls.current(door)` | La chiamata di un citofono che non è terminata |
| `calls.register(account, on_change=)` | Lo rende un interno di un altro server SIP, anche di una postazione interna: le sue chiamate squillano qui; `unregister(extension)` lo toglie |
| `calls.send_digit(call_id, "#")` | Preme un tasto del telefono durante una chiamata a cui si è risposto: `#` chiede a una postazione interna di aprire la porta |
| `call.state`, `end_reason` | `CallState.RINGING`, `ANSWERED`, `ENDED`; perché è terminata (`EndReason`) |
| `call.push(frame)` | Invia alla porta un frame G.711 da 20 ms del microfono (`[rtp]`) |
| `call.watch()` | Uno spettatore del video della porta sulla chiamata, come quello di `camera.live()` |
| `Registrar(passwords=)` | Accetta il REGISTER dei citofoni: `registration(host)`; con `passwords=`, chiede a ogni linea la sua password |
| `CallHistory(path, keep=, picture=)` | Le chiamate degli ultimi giorni in un file SQLite, con un'immagine di ognuna: `calls()`, `picture(id)`, `remove(id)`, `clear()`; il suo `take` è l'`on_change` di `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | Il suono del citofono in un browser via WebRTC, nei due sensi: `answer(offer)`, `play(sound)`, `close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | Come un citofono vuole il suo audio (pacchetti da 40 ms su un DS-KD8003) |

</details>

### Video live: `[rtsp]`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `async with camera.live() as view` | Entra nella sessione del flusso; `async for` fornisce `DecoderConfig`, poi `VideoChunk` dall'ultima immagine chiave |
| `live(audio=True)` | Aggiunge `AudioConfig` e `AudioChunk` (G.711, AAC, Opus) |
| `hik.hub`, `LiveHub` | Le sessioni di un dispositivo, una sessione RTSP per flusso, terminata 10 s dopo l'ultimo spettatore |

</details>

### Livello 2: `hik.device`

<details>
<summary>Funzioni</summary>

| | Cosa fa |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | Chi è per intero; cosa dice di saper fare (`support(Domain.PTZ)`); come si comporta dove i dispositivi differiscono |
| `device.system` | `clock()`, `holidays()`, `set_holiday()`, `protocols()`, `proxy_channels()`, `reboot()` |
| `device.streaming` | `streams()`, `snapshot(stream, width=, height=)`, `rtsp_url()`, `sessions()` |
| `device.events` | `sources()`, `alarm_servers()`, `set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()`, `states()`, `switch()`, `armed()`, `arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | Un servizio per dominio; None dove il dispositivo non ne ha |
| `device.areas`, `schedules`, `overlays` | Dove guardano i rilevamenti di una telecamera, la settimana in cui sono attivi, e la data e il nome sull'immagine |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | Ciò che una telecamera conta, riconosce e misura: persone, code, volti, targhe (e sbarre), temperature |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | Che cosa si registra e quando, le telecamere che un registratore raggiunge, il registro del dispositivo, la sua rete e i suoi account |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | I piani settimanali di porte e persone, impronte e volti, lettori di tessere; come è configurata una centrale d'allarme |
| `device.link` | Livello 1: `read_xml()`, `read_json()`, `read_text()`, `read_bytes()`, `write_xml()`, `call()` |
| `device.report()`, `summary()` | Il rapporto anonimizzato; come è stato riconosciuto, per un log |

</details>

### Errori

<details>
<summary>Tutti gli errori</summary>

Ogni errore è un `HikvisionError`:

| | Quando |
|---|---|
| `BadCredentials` | Il dispositivo ha rifiutato l'account, dopo una nuova sfida |
| `LockedOut` | Ha bloccato l'account o il nostro indirizzo; la libreria si ferma prima di arrivarci |
| `Forbidden` | All'account manca un privilegio |
| `Unreachable` | Nessuna connessione, o nessuna risposta in tempo |
| `SdkPortOnly` | Non risponde via HTTP, ma la porta 8000 sì: connettiti con `sdk=True`. È un `Unreachable` |
| `Unsupported` | Non su questo dispositivo o firmware |
| `DeviceRejected` | Ha capito e rifiutato (valore errato, occupato); `VerifyMismatch` quando rilegge un altro valore, `PictureRefused` per un'immagine dello schermo, `NoCall` quando dice di non avere una chiamata da rispondere, rifiutare o chiudere |
| `InsecureAuth` | Chiede un'autenticazione che esporrebbe la password (Basic su HTTP in chiaro) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | Non è un dispositivo ISAPI; non è un citofono; una porta la cui uscita non comanda alcuna serratura |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | Non è stato possibile aprire il flusso; l'account è stato rifiutato; nessuna sessione video disponibile; nessun codec che un browser decodifichi |
| `MissingExtra` | Una parte usata senza il suo extra (anche un `ImportError`) |
| `NotImplementedYet` | aiohikvision non lo fa ancora; non è stato inviato nulla |
| `CaptchaNeeded`, `VerificationCodeNeeded` | Il cloud chiede un captcha (è un `BadCredentials`); il codice di verifica di un dispositivo cifrato manca o è sbagliato |

`CallError` (un comando per una chiamata che non esiste, o non in quello stato) e
`TalkError` (l'altoparlante non si è potuto aprire) vengono dalle chiamate e dal talk.

`python -m aiohikvision report <address>` e `live <address>` fanno lo stesso da un terminale.

</details>

## Extra

Ogni parte è un extra; l'installazione predefinita non ha dipendenze, e una parte usata senza
il suo extra solleva `MissingExtra`, che dice cosa installare.

| Extra | Installa | Per |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | i dispositivi via ISAPI: tutto quanto sopra tranne le chiamate |
| `rtsp` | av (PyAV) | il video live (`camera.live()`, `LiveHub`); il video di una chiamata letto con PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | le chiamate dei citofoni |
| `rtp` | audioop-lts | RTP e G.711: l'audio delle chiamate |
| `crypto` | cryptography | i flussi di programma cifrati delle registrazioni |
| `cgi` | `[isapi]` | vecchie telecamere che hanno il CGI di Hikvision e non hanno ISAPI ([da leggere prima](#lextra-cgi)) |
| `sdk` | cryptography | ISAPI e istantanee attraverso la porta 8000, quella dell'SDK di Hikvision: solo per ciò che ISAPI via HTTP non raggiunge ([da leggere prima](#lextra-sdk)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | un dispositivo che la tua rete non raggiunge, attraverso il cloud di Hikvision, con l'utente e la password dell'app Hik-Connect ([da leggere prima](#lextra-cloud)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | il video di una chiamata, ricevuto con aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` richiede solo PyAV); il parser RTP di aiortc (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | il suono di un citofono in un browser, nei due sensi, via WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | sostituti di hikvision e hikconnect ([come usarli](#migrare-ad-aiohikvision)) |
| `all` | tutto | |

### L'extra `cgi`

> [!WARNING]
> - Usa `cgi` solo per una telecamera che non supporta ISAPI.
> - Prima aggiorna il firmware della telecamera e verifica se ora supporta ISAPI.
> - Hikvision ha [abbandonato CGI nelle sue telecamere IP nel giugno
>   2022](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf):
>   i nuovi progetti dovrebbero usare ISAPI.
> - Una telecamera così vecchia può accettare solo l'accesso Basic, e via HTTP chiunque nella rete può
>   leggere la password. `connect()` lo rifiuta, a meno che tu non passi `allow_basic_over_http=True`.

CGI è ciò che era ISAPI prima di avere il suo prefisso: le stesse risorse, senza `/ISAPI` davanti. Non
c'è nulla da scegliere: quando una telecamera non ha ISAPI, `connect()` cerca il suo CGI e lo usa, e
`hik.device.link.cgi` diventa `True`. È stato provato solo con dispositivi simulati:
[facci sapere](https://github.com/webysther/aio-hikvision/issues) se funziona sulla tua telecamera.

| Percorso CGI | Che cosa ottieni |
|---|---|
| `/System` | chi è la telecamera, il suo orologio, il suo registro e i suoi dischi: `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | le sue immagini e il suo video: `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | le impostazioni dell'immagine e ciò che vi è scritto sopra: `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | il suo rilevamento del movimento e dove guarda: `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | gli eventi nel momento in cui accadono, e quando ciascuno è attivo: `hik.events`, `hik.device.schedules` |
| `/Record` | quando registra: `hik.device.recorder` |
| `/PTZCtrl` | muoverla, e le sue posizioni predefinite: `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | i suoi ingressi e uscite di allarme: `hik.ports`, `hik.set_output()` |
| `/Network` | la sua rete: `hik.device.network` |

Non c'è altro: manca ciò che ISAPI ha aggiunto dopo, come i rilevamenti intelligenti e la ricerca delle
registrazioni. A parte l'interruttore del rilevamento del movimento, modificare una telecamera
in questo modo non è mai stato provato su una vera: il registro lo dice la prima volta.

![Da PSIA, passando per l'SDK e CGI, a ISAPI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.it.svg)

Perché supportare qualcosa di così vecchio? Una telecamera che funziona ancora non dovrebbe diventare un
rifiuto perché la sua API è invecchiata. È il motivo che dà Home Assistant per controllare i dispositivi
via [infrarossi](https://www.home-assistant.io/blog/2026/04/01/release-20264/) e via
[radio](https://www.home-assistant.io/blog/2026/05/06/release-20265/): allungare la vita dei
dispositivi esistenti e ridurre i rifiuti elettronici.

> [!NOTE]
> PSIA, ancora più vecchia, non è supportata: nessuno dei progetti che aiohikvision segue la usa. Se la
> tua telecamera non ha nulla di più recente, [apri una issue](https://github.com/webysther/aio-hikvision/issues) e chiedila.

### L'extra `sdk`

> [!WARNING]
> - Usa `sdk` solo per un dispositivo che non supporta ISAPI via HTTP, o per qualcosa che
>   esiste solo tramite l'SDK (elencato sotto).
> - Prima aggiorna il firmware del dispositivo e verifica se ora supporta ISAPI.
> - Hikvision pubblica ancora il suo SDK, ma non lo consiglia più per i nuovi progetti:
>   [consiglia l'integrazione tramite la sua
>   API](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

`connect(host, username, password, sdk=True)` invia le stesse richieste ISAPI attraverso la
porta 8000: letture, modifiche e istantanee funzionano come via HTTP. Il firmware deve avere
ISAPI, anche se non lo offre via HTTP. Gli eventi e la voce usano i canali propri della porta;
i download e i file richiedono HTTP. È solo Python, senza alcun file dell'SDK: il traffico
dell'SDK è stato letto, e sono stati scritti test finché la libreria non ha inviato lo stesso e
ricevuto le stesse risposte. Letture, istantanee, movimento e allarmi di un citofono sono stati
verificati su un DS-KD8003 (V3.7.3) reale; il resto non è ancora stato provato su un
dispositivo reale, e il log lo dice.

Ciò che esiste solo tramite l'SDK, e se `sdk` lo fa già:

| Solo tramite l'SDK | Con `sdk` |
|---|---|
| Un dispositivo che risponde solo sulla porta 8000 | Sì |
| Far squillare una postazione interna | Sì, non ancora provato su un dispositivo reale: `hik.indoor_station.ring()` |
| Un avviso, con testo e immagine, su una postazione interna | Sì, non ancora provato su un dispositivo reale: `hik.indoor_station.notify()` |
| Gli allarmi di un citofono nel momento in cui accadono: SOS, serratura smart… | Sì: `hik.door_station.alarms()` |
| Il movimento di un citofono senza flusso di eventi | Sì: `hik.events` |
| Parlare attraverso un citofono senza audio bidirezionale via ISAPI | Sì, non ancora provato su un dispositivo reale: `hik.door_station.talk()` |

### L'extra `cloud`

> [!WARNING]
> Non risulta che qualcuno lo abbia usato con un account reale: è stato provato solo con cloud
> simulati. Hikvision non documenta l'API dell'app Hik-Connect e può cambiarla in qualsiasi momento, e
> non abbiamo letto che cosa dicono i suoi termini sugli altri programmi. Usa un account creato per
> questo, con i dispositivi condivisi con esso, e [facci sapere](https://github.com/webysther/aio-hikvision/issues) se ha funzionato.

Raggiunge un dispositivo che la tua rete non raggiunge, con l'utente e la password dell'app
Hik-Connect. `connect_cloud()` restituisce lo stesso oggetto di `connect()`:

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

Letture, modifiche e istantanee funzionano così. Ciò che il cloud fa da sé è sull'account: porte,
chiamate, istantanee, video live, conversazione e aree di allarme con `account.at(device)`, gli squilli e
gli allarmi con `account.messages()`:

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- Tieni un solo `CloudAccount` per account: accede alla prima richiesta e rinnova la sessione. Il cloud
  rifiuta un account che accede troppo spesso.
- Quando l'accesso chiede un captcha viene sollevata `CaptchaNeeded`: mostra l'immagine di
  `await account.captcha()` a una persona e passa ciò che legge a `await account.answer_captcha(code)`.
- Un dispositivo con la crittografia di immagini e video attiva richiede il codice di verifica della sua
  etichetta: `connect_cloud(account, device, verification_code=...)`, e lo stesso con `account.at()`.
- Un account invia al massimo cinque richieste al secondo, condivise tra i suoi dispositivi: connettersi
  a uno richiede diversi secondi.
- Gli eventi (`hik.events`), i download e i file richiedono la rete del dispositivo.

Il terzo argomento di `CloudAccount` sceglie un'altra via. Hik-Connect for Teams ha un'API ufficiale,
che usa le chiavi del suo account e inoltra solo XML e JSON: niente istantanee, video, audio o messaggi.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

Per una via tua, scrivi una classe che implementi `aiohikvision.CloudRoute`.

Il report di un dispositivo così: `python -m aiohikvision report <serial> --cloud --username <user>`,
oppure, con un account Teams, `--cloud europe --username <appKey>`.

## Altri progetti

### Perché un altro progetto?

| Libreria | Che cos'è | Coperto |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | La libreria di [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) del core di Home Assistant | 100% |
| [hikvision](https://github.com/fbradyirl/hikvision) | Il rilevamento del movimento delle vecchie telecamere di [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) del core di Home Assistant | 100% |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | La centrale d'allarme AX PRO | 100% |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | Dispositivi attraverso il cloud dell'app Hik-Connect | 100% |

| Progetto | Che cos'è | Coperto |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | Citofoni e postazioni interne: l'add-on Hikvision Doorbell | 100% |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Telecamere e videoregistratori in Home Assistant; non più mantenuta, passa a [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | Il flusso degli allarmi in Home Assistant; non più mantenuta, passa a [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | Un server SIP per citofoni, collegato al browser via WebRTC | 100% |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | Parla attraverso il citofono e vi riproduce file; invariato da novembre 2025, per parlare da Home Assistant usa [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100% |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Campanello e porte in Home Assistant, via ISAPI | 100% |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | Citofoni a 2 fili in Home Assistant, tramite l'SDK di Hikvision | 100% |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | Il citofono come campanello video di Apple HomeKit | 100% |

Nessuno basta da solo:

![Dodici progetti per Hikvision come cerchi che si incrociano in parte: il più grande ha 41 delle 103 funzioni, e servono 10 progetti per averle tutte](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.it.svg)

Così è successo quello che succede sempre:

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="Vignetta: ci sono 14 standard in concorrenza; qualcuno ne crea uno che copre i casi d'uso di tutti; presto ci sono 15 standard in concorrenza"></a>

Con una differenza: questa fa [quello che fa ciascuno degli altri](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md):

![Che cosa copre aiohikvision di ogni progetto, come insiemi: ognuno è un cerchio grande quanto le sue funzioni, per intero dentro quello di aiohikvision](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.it.svg)

[Migrare ad aiohikvision](https://github.com/webysther/aio-hikvision/blob/main/README.it.md#migrare-ad-aiohikvision) da
hikvision o hikconnect vuol dire cambiare l'import.

### Migrare ad aiohikvision

aiohikvision punta a essere l'unica libreria di cui hanno bisogno i progetti Hikvision.
Per passare da un'altra libreria, installa l'extra `shim` e cambia l'import;
il tuo codice resta com'è:

```bash
pip install "aiohikvision[shim]"
```

| Libreria | Prima | Dopo |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

Ogni sostituto ha tutti i metodi dell'originale, con gli stessi nomi, argomenti, risposte ed errori, e il
lavoro lo fa aiohikvision. La docstring di ogni modulo dice in che cosa differisce.
Per il codice nuovo è meglio l'API di aiohikvision.

## Qualità

Più di 4400 test tengono insieme la libreria, e nulla viene pubblicato finché uno di questi controlli fallisce:

- **100% di copertura.** È il minimo, non un obiettivo: al 99,99% la CI fallisce.
- **mypy strict**, sulla libreria e sui suoi test.
- **Gli avvisi sono errori**: qualcosa di obsoleto in una dipendenza fa fallire i test prima di arrivare a te.

## Sviluppo

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

I test non raggiungono mai un dispositivo: girano su doppioni di quelli misurati
(`tests/fakes`), con risposte anonimizzate. Per provarne uno reale, copia `.env.example` in `.env`
(git lo ignora), inserisci il suo indirizzo e account, ed esegui `uv run pytest -m device -s`:
quei test leggono soltanto (ogni richiesta che potrebbe cambiare il dispositivo fallisce prima di
partire), e stampano ciò che hanno misurato. Gli esempi qui sopra leggono le stesse variabili:
`set -a; . ./.env; set +a` le esporta nella tua shell.
