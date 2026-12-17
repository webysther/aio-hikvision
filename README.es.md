<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · **Español** · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![pruebas: 4400+](https://img.shields.io/badge/pruebas-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#calidad)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

La biblioteca para Hikvision: todos los dispositivos y protocolos, sin concesiones.

```sh
pip install "aiohikvision[all]"
```

| Construido sobre ella                                                                                | En Home Assistant                                                           |
| ---------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------- |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | Cámaras, grabadores y videoporteros                                         |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | Unidad interior virtual de un videoportero                                  |

También cubre [todas las funciones de más de 10 proyectos](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#por-qué-otro-proyecto).

## Contenido

- [A qué llega](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#a-qué-llega)
- [Primeros pasos](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#primeros-pasos)
  - [Una imagen y un flujo](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#una-imagen-y-un-flujo)
  - [Qué admite](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#qué-admite)
  - [Sus eventos](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#sus-eventos)
  - [Qué conmuta](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#qué-conmuta)
  - [Vídeo en directo](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#vídeo-en-directo)
- [Videoporteros](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#videoporteros)
  - [Puertas y altavoz](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#puertas-y-altavoz)
  - [Sus llamadas, por SIP](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#sus-llamadas-por-sip)
- [Ayúdanos a cubrir tu dispositivo](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#ayúdanos-a-cubrir-tu-dispositivo)
- [Cuando algo no funciona](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#cuando-algo-no-funciona)
- [Más a fondo](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#más-a-fondo)
  - [Tres niveles](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#tres-niveles)
  - [Cómo difieren los dispositivos](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#cómo-difieren-los-dispositivos)
- [Todo lo que hace](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#todo-lo-que-hace)
  - [El dispositivo: `hik`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#el-dispositivo-hik)
  - [Una cámara: `hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#una-cámara-hikcamera)
  - [Eventos: `hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#eventos-hikevents)
  - [Un videoportero: `hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#un-videoportero-hikdoor_station)
  - [Una unidad interior: `hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#una-unidad-interior-hikindoor_station)
  - [Un panel de alarma: `hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#un-panel-de-alarma-hikalarm_panel)
  - [Por la nube: `[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#por-la-nube-cloud)
  - [Llamadas por SIP: `[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#llamadas-por-sip-sip)
  - [Vídeo en directo: `[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#vídeo-en-directo-rtsp)
  - [Nivel 2: `hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#nivel-2-hikdevice)
  - [Errores](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#errores)
- [Extras](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#extras)
  - [El extra `cgi`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#el-extra-cgi)
  - [El extra `sdk`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#el-extra-sdk)
  - [El extra `cloud`](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#el-extra-cloud)
- [Otros proyectos](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#otros-proyectos)
  - [¿Por qué otro proyecto?](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#por-qué-otro-proyecto)
  - [Migrar a ella](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#migrar-a-ella)
- [Calidad](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#calidad)
- [Desarrollo](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#desarrollo)

## A qué llega

| Dispositivo | | Qué obtienes |
|---|---|---|
| [Cámaras](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | imágenes, vídeo en directo, grabaciones, detecciones, PTZ; conteo de personas, rostros, matrículas, temperaturas |
| [Grabadores](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | lo mismo para cada cámara que graba, sus discos y las cámaras a las que llega |
| [Videoporteros](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | puertas, llamadas, conversación, personas, tarjetas y contraseñas, la pantalla táctil, el videoportero entero |
| [Unidades interiores](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | su escena, alarma, relés y llamadas; hacerla sonar y mostrar un aviso en su pantalla |
| [Control de acceso](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | huellas, rostros, lectores de tarjetas, los planes semanales de puertas y personas |
| [Paneles de alarma AX PRO](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | sus particiones y zonas, armar, desarmar, anular zonas |

Cada tipo en detalle, cómo lo reconoce la biblioteca, los informes recibidos y lo que aún se desconoce: [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>Dispositivos probados (82)</summary>

| Dispositivo | Modelo | Firmware | Probado |
|---|---|---|---|
| Cámaras | DS-2CD1047G3H-LIU | V5.11.0 | Parcial |
| Cámaras | DS-2CD1343G2-LIU | V5.8.10 | Parcial |
| Cámaras | DS-2CD1643G2-LIZSU | V5.8.10 | Parcial |
| Cámaras | DS-2CD20126G3-IUY | V5.8.3 | Sí |
| Cámaras | DS-2CD2023G2-IU | V5.7.0 | Sí |
| Cámaras | DS-2CD2046G2-IU | V5.7.17 | Parcial |
| Cámaras | DS-2CD2132F-IS | V5.2.5 | Parcial |
| Cámaras | DS-2CD2146G2-ISU | V5.7.17 | Parcial |
| Cámaras | DS-2CD2187G3-LIS2UY | V5.8.40 | Sí |
| Cámaras | DS-2CD2346G2-ISU/SL | V5.7.23 | Sí |
| Cámaras | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | Parcial |
| Cámaras | DS-2CD2347G3-LIY | V5.8.13 | Parcial |
| Cámaras | DS-2CD2366G2-ISU/SL | V5.7.13 | Parcial |
| Cámaras | DS-2CD2386G2-ISU/SL | V5.7.18 | Parcial |
| Cámaras | DS-2CD2387G2P-LSU/SL | V5.7.20 | Sí |
| Cámaras | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Sí |
| Cámaras | DS-2CD2425FWD-IW | V5.5.5 | Parcial |
| Cámaras | DS-2CD2443G0-IW | V5.6.5 | Parcial |
| Cámaras | DS-2CD2532F-IWS | V5.2.0 | Parcial |
| Cámaras | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Sí |
| Cámaras | DS-2CD2T47G1-L | V5.6.820 | Parcial |
| Cámaras | DS-2CD2T87G2-L | V5.7.23 | Sí |
| Cámaras | DS-2CD4A26FWD-IZS/P | V5.4.7 | Parcial |
| Cámaras | DS-I253M(C) | V5.7.3 | Sí |
| Cámaras | DS-2DE3A400BW-DE | V5.8.0 | Parcial |
| Cámaras | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | Sí |
| Cámaras | DS-2SC3Q140MY-TE | V5.7.12 | Parcial |
| Cámaras | DS-2SE4C425MWG-E/26 | V5.8.1 | Parcial |
| Cámaras | PTZ-N4MP-P | V5.8.1 | Parcial |
| Cámaras | DS-2TD1228-2/QA | V5.5.98 | Parcial |
| Grabadores | DS-7104HQHI-K1 | V3.5.37 | Sí |
| Grabadores | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | Parcial |
| Grabadores | DS-7108N-SN/P | V3.0.13 | Parcial |
| Grabadores | DS-7208HQHI-K1 | V4.20.000 | Parcial |
| Grabadores | DS-7208HQHI-K1/E | V4.30.210 | Parcial |
| Grabadores | DS-7608NI-E2/A | V3.4.92 | Parcial |
| Grabadores | DS-7608NI-I2 | V4.31.108 | Parcial |
| Grabadores | DS-7608NI-I2/8P | V4.50.015 | Parcial |
| Grabadores | DS-7608NI-K1/8P | V4.75.206 | Parcial |
| Grabadores | DS-7608NI-K2 | V4.32.115 | Parcial |
| Grabadores | DS-7608NI-Q2/8P | V4.75.200 | Parcial |
| Grabadores | DS-7608NXI-I2/8P/4S | V4.1.18 | Sí |
| Grabadores | DS-7608NXI-I2/8P/S | V5.04.066 | Sí |
| Grabadores | DS-7608NXI-K2/8P | V4.76.015 | Parcial |
| Grabadores | DS-7616NI-E2/16P | V3.4.96 | Parcial |
| Grabadores | DS-7616NI-K2 | V4.74.210 | Parcial |
| Grabadores | DS-7616NI-M2/16P | V4.61.430 | Parcial |
| Grabadores | DS-7616NI-Q2/16P | V4.30.097 | Parcial |
| Grabadores | DS-7616NXI-K2 | V4.76.005 | Parcial |
| Grabadores | DS-7616NXI-K2(D) | V4.84.100 | Parcial |
| Grabadores | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | Parcial |
| Grabadores | DS-7932N-Z4/X(B) | V4.84.000 | Parcial |
| Grabadores | ERI-K104-P4 | V3.4.100 | Parcial |
| Grabadores | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | Parcial |
| Grabadores | HWN-4108MH | V4.32.110 | Parcial |
| Grabadores | iDS-7204HUHI-M1/E | V4.75.011 | Parcial |
| Grabadores | iDS-7204HUHI-M1/FA/A | V4.26.120 | Parcial |
| Grabadores | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | Parcial |
| Grabadores | iDS-7208HUHI-M1/S | V4.26.131 | Parcial |
| Grabadores | N46PCK | V4.30.216 | Parcial |
| Grabadores | NVR-104MH-C/4P | V4.83.006 | Parcial |
| Videoporteros | DS-KD-TDM | V1.0.3 | Sí |
| Videoporteros | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | Sí |
| Videoporteros | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | Sí |
| Videoporteros | DS-KV6113-WPE1(C) | V2.2.65 | Sí |
| Videoporteros | DS-KV8213-WME1(C) | V2.2.77 | Parcial |
| Videoporteros | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | Parcial |
| Videoporteros | VDM10-VM-POE-2.0 | V3.7.1 | Parcial |
| Unidades interiores | DS-KH6320-WTE1 | V2.2.20 | Parcial |
| Unidades interiores | DS-KH8301-WT | V1.5.1 | Parcial |
| Paneles de alarma AX PRO | DS-PHA20-P | V1.3.2 | Parcial |
| Paneles de alarma AX PRO | DS-PWA32-HG | V1.0.8 | Parcial |
| Paneles de alarma AX PRO | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Parcial |
| Paneles de alarma AX PRO | DS-PWA48-M-WB | V1.2.51 | Parcial |
| Paneles de alarma AX PRO | DS-PWA64-L-WE | V1.2.9 | Parcial |
| Paneles de alarma AX PRO | DS-PWA96-M-WB/12V | V1.2.8 | Parcial |
| Paneles de alarma AX PRO | DS-PWA96-M-WE | V1.2.9 | Parcial |
| Paneles de alarma AX PRO | DS-PWA96-M2H-WE | V1.2.88 | Parcial |
| Control de acceso | DS-K1T341AM | V3.2.30 | Parcial |
| Control de acceso | DS-K1T341M | V3.2.30 | Parcial |
| Control de acceso | DS-K1T342MFWX | V3.16.1 | Parcial |
| Control de acceso | DS-K1T343MWX | V3.14.0 | Parcial |

De dónde viene cada uno: [Dispositivos probados](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| Camino | Extra | Para |
|---|---|---|
| HTTP y HTTPS (ISAPI) | `isapi` | todo salvo las llamadas y el vídeo en directo |
| HTTP, con las rutas de antes de ISAPI (CGI) | `cgi` | cámaras antiguas sin ISAPI: su vídeo, imagen, PTZ, detección de movimiento y eventos |
| RTSP | `rtsp` | vídeo en directo para navegadores |
| SIP y RTP | `sip` | las llamadas de los videoporteros |
| Puerto 8000, el del SDK de Hikvision, sin el SDK | `sdk` | dispositivos a los que ISAPI no llega por HTTP, hacer sonar y avisos |
| La nube de Hikvision, con la cuenta de la aplicación Hik-Connect | `cloud` | dispositivos fuera de tu red |

No habla ONVIF, ISUP (EHome) ni [PSIA](#el-extra-cgi), y no busca dispositivos en la red (SADP). Una parte nunca se probó en un dispositivo real: [ayúdanos a cubrir el tuyo](#ayúdanos-a-cubrir-tu-dispositivo).

## Primeros pasos

Conéctate y pregunta al dispositivo qué es:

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

`connect` lee el dispositivo una sola vez, solo con GET: nada cambia en él. Todo lo
que sigue parte de `hik`; cada función está en la lista de
[Todo lo que hace](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#todo-lo-que-hace).

### Una imagen y un flujo

<details>
<summary>Ejemplo</summary>

Cada cámara del dispositivo toma una imagen y da su dirección RTSP:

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

Ambos usan el flujo principal; `camera.snapshot(StreamKind.SUB)` toma el subflujo, una
imagen más pequeña. Una cámara o un videoportero tiene una cámara, `hik.camera`; un grabador
tiene una por canal, `hik.cameras`. `await hik.channels()` dice de dónde viene cada una:
la cámara a la que llega un grabador (`channel.name`, y `channel.online` ahora), o la
propia del dispositivo (`channel.local`).

</details>

### Qué admite

<details>
<summary>Ejemplo</summary>

`hik.kind` dice qué es el dispositivo, y `hik.supports` qué puede hacer:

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

`None` en `Supports` significa que el dispositivo no lo dijo.

</details>

### Sus eventos

<details>
<summary>Ejemplo</summary>

`hik.events` dice qué eventos notifica el dispositivo, y los sigue mientras se activan y
desactivan:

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

Un evento que el dispositivo deja de enviar se desactiva a los 5 segundos: muchos nunca
avisan de cuándo terminan. Una integración ejecuta `hik.events.run()` como una tarea propia y suscribe cada
entidad, `hik.events.subscribe(entity.update, source)`, que luego lee
`hik.events.state(source)`. Un dispositivo sin eventos tiene `hik.events` en None.

En algunos dispositivos el flujo de alertas atiende a un solo cliente a la vez (un videoportero cuyo flujo
retiene un grabador rechaza a los demás). Un dispositivo así también puede enviar sus eventos a un
servidor de notificaciones: `hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))` apunta una de
sus ranuras a un servidor y la vuelve a leer, y el servidor entrega cada envío a
`hik.events.push(body, content_type)`, que cambia los mismos estados y avisa a los mismos
suscriptores, con o sin el flujo.

</details>

### Qué conmuta

<details>
<summary>Ejemplo</summary>

Una cámara dice qué detecciones ejecuta, y las conmuta; el dispositivo enumera sus entradas
de alarma y salidas de relé:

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

`await hik.io_states()` dice qué entradas están en alarma y qué salidas activas,
`await hik.disks()` en qué graba el dispositivo, y `await hik.reboot()` lo reinicia.
Una cámara también tiene sus grabaciones (`recorded_days()`, `recordings(start, end)`,
`download()`), los ajustes de su imagen tal como los describen sus capacidades
(`image()`, `set_image()`), su máscara de privacidad, y PTZ (`presets()`, `goto()`, `move()`,
`stop()`, y `step()` para darle un toque).

</details>

### Vídeo en directo

<details>
<summary>Ejemplo</summary>

`camera.live()` reproduce un flujo por RTSP (con [PyAV](https://pyav.basswood-io.com/), el
FFmpeg que Home Assistant ya incluye) y lo entrega sin decodificar, tal como lo toman los
decodificadores [WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) de un navegador:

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

Pásalos al navegador según llegan: un `DecoderConfig` es `decoder.configure({codec})`,
y cada `VideoChunk` un `EncodedVideoChunk` (`type` clave o delta, `timestamp` en
microsegundos, `data` en Annex B). Se reproduce todo códec que ofrezca una cámara y que un navegador decodifique:
H.264, H.265 (donde el navegador lo decodifica: consulta `VideoDecoder.isConfigSupported`) y MJPEG,
cuyos fragmentos son imágenes JPEG (códec `jpeg`). `live(audio=True)` añade el sonido: un
`AudioConfig`, y luego `AudioChunk`s para un `AudioDecoder` (G.711, AAC u Opus).

Los espectadores de un flujo comparten una sesión RTSP, que termina 10 segundos después de que
se va el último: un dispositivo atiende solo unas pocas. Un espectador nuevo empieza al instante, desde la última imagen
clave.
`python -m aiohikvision live <address>` reproduce un flujo durante 10 segundos desde un terminal, y
dice cómo llegó: su códec, cuánto tardó la primera imagen, las imágenes por segundo.

</details>

## Videoporteros

### Puertas y altavoz

Un videoportero tiene `hik.door_station`: abre las puertas, dice qué tiene el videoportero
y reproduce sonido por su altavoz fuera de una llamada:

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

`await door.read_overview()` lee lo que muestra la página de inicio de su página web: sus personas,
tarjetas, huellas dactilares y entradas del registro de accesos, cada una `Capacity(used, total)`; si su red
cableada está conectada y está en línea en Hik-Connect; y los videoporteros y unidades
interiores vinculados a él, `LinkedDevices(online, offline)`. Lo que no responde es None.

`door.people` guarda las personas a las que deja entrar y sus tarjetas: léelas, añade o cambia una persona
(sus puertas, y cuándo pueden abrirlas), da o quita una tarjeta. Los nombres, números de tarjeta y
contraseñas son datos personales: la biblioteca nunca los registra, y no devuelve ninguna contraseña.
`set_door_password()` fija una de sus 16 contraseñas de puerta públicas, que abren una cerradura desde su
teclado; una ya fijada se quita antes con `remove_door_passwords()`, que el videoportero
acepta solo con la contraseña de la cuenta, tal como lo pide su página web.

### Sus llamadas, por SIP

Un videoportero llama por SIP (`pip install "aiohikvision[sip]"`): la biblioteca es el
servidor de su línea VoIP y atiende, rechaza o cuelga sus llamadas
([por qué SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)):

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

Durante una llamada atendida, `call.push(frame)` envía tu micrófono a la puerta (G.711,
en los paquetes de su perfil), y `CallServer(on_audio=...)` entrega el sonido
de la puerta ([por qué](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
`rtp_parser` elige qué lee su RTP: `RtpParser.STDLIB` (el predeterminado, la biblioteca
estándar) o `RtpParser.AIORTC` (el analizador de aiortc, con el extra `video`). Sus valores son
cadenas, así que una aplicación puede ofrecer la elección como una opción.
Para recibir la imagen H.264 de la puerta por esa llamada en vez de por RTSP, fija
`video=VideoAnswer.RECEIVE` (todas las llamadas) o atiende con `answer(call_id,
video=VideoAnswer.RECEIVE)` (esa llamada), y elige qué la recibe:
`video_source=VideoSource.AIORTC` (el predeterminado, el extra `video`) o `VideoSource.PYAV`
(solo PyAV, el extra `rtsp`). Léela con `async with call.watch() as view`, como espectador de
un `LiveHub` (`DecoderConfig`, y luego `VideoChunk`s desde la última imagen clave, terminando con la
llamada), o recibe cada elemento con `on_video(call, item)`. Un vídeo que no puede iniciarse deja la
llamada atendida sin él (`call.receives_video`).

`CallServer(rtp_ports=range(40000, 40100))` mantiene las llamadas en esos puertos UDP, para un
contenedor sin la red del host. `Registrar(passwords={"100": "…"})` pide al videoportero la contraseña
de su línea. Y `CallHistory` guarda las llamadas de los últimos días en un archivo:

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # la más reciente primero; las de más de 30 días se borran
    print(past.started_at, past.caller, past.outcome)  # atendida, rechazada o perdida
```

Para que una página oiga el videoportero y le hable por WebRTC, `BrowserSound` (el extra `webrtc`)
responde a su oferta. El sonido sigue siendo el G.711 del videoportero; no se consulta ningún servidor
fuera de tu red:

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # el SDP del RTCPeerConnection de la página, y lo que devolverle
browser.play(sound)  # cada trozo de on_audio
```

Al revés, el servidor de llamadas puede ser una extensión de otro servidor SIP, cuyas llamadas suenan
entonces igual. El videoportero queda como está, y una unidad interior de Hikvision sigue sonando también:

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # extensión 5 de una unidad interior
extension = calls.register(ExtensionAccount(server, "200", password))  # de Asterisk, FreePBX, VoIP Stack
```

`extension.state` dice si el servidor la aceptó. Las unidades interiores piden que añadas antes la
extensión en ellas; esto se probó con un doble, aún no con una real.

`scripts/door_server.py` ejecuta la biblioteca como servidor de un videoportero real, desde
un terminal. Lo que hace el videoportero, medido, está en
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured):
apunta su línea VoIP a tu servidor y configura su audio SIP solo en G.711.

## Ayúdanos a cubrir tu dispositivo

Genera el informe de tu dispositivo y envíanoslo:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

Pide la contraseña, imprime lo que la biblioteca entiende del dispositivo y escribe un
archivo. El archivo contiene las respuestas del dispositivo, **anonimizadas** (sin cuenta, dirección, número de serie
ni nombres), y las líneas marcadas con `!` son lo que a la biblioteca le falta para él. Léelo,
luego [abre un informe de dispositivo](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
y adjúntalo: se convierte en una prueba, y en compatibilidad con tu modelo.

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
dice lo que se sabe de cada tipo de dispositivo y en qué quedó cada informe.

Para el registro de depuración, activa el logger `aiohikvision`:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

Dice una vez cómo se reconoció el dispositivo, sus flujos y cada petición que falla,
y nada de las peticiones que funcionan.

## Cuando algo no funciona

Hikvision fabrica muchos más dispositivos de los que tenemos. Parte de lo que aiohikvision escribe
sigue la documentación de Hikvision y nunca se probó en un dispositivo real: el registro lo dice la
primera vez que lo usas. El resto aún no está escrito y lanza `NotImplementedYet`, que dice lo que
falta. Tú puedes cambiarlo, empezando por lo más fácil:

- **[Envía el informe de tu dispositivo](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#ayúdanos-a-cubrir-tu-dispositivo).** Sus líneas marcadas con `+` son lo que tu
  dispositivo ofrece y aiohikvision aún no sabe hacer: di cuáles necesitas.
- **Dinos si funcionó** cuando el registro avise de que algo nunca se probó: es un minuto, y el
  aviso desaparece para todos.
- **Prueba una beta.** Nosotros la escribimos, tú nos dices si funcionó.
- **Presta o dona un dispositivo**, aunque sea viejo o tenga una pieza rota. Dilo en la issue,
  sin tu dirección: acordamos en privado cómo enviarlo.

## Más a fondo

### Tres niveles

La biblioteca se construye en tres niveles, como los constructos del
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). Cada nivel está hecho de
el de abajo, responde más con menos código y es menos flexible; cuando uno no
basta, baja:

| Nivel | Qué | Cómo bajar |
|---|---|---|
| 3 | `aiohikvision.connect()` → `Hikvision`, `Camera`, `Supports`: las preguntas que hace una integración | `hik.device` |
| 2 | `Device`: identidad, capacidades, las reglas de cada modelo y firmware, un servicio por dominio (`device.streaming`) | `device.link` |
| 1 | `IsapiLink` y los analizadores: un documento ISAPI cada vez, completo | |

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

### Cómo difieren los dispositivos

Los dispositivos difieren por modelo, y por firmware del mismo modelo: un DS-KD8003 reproduce el sonido
de una llamada despacio a menos que cada paquete RTP lleve 40 ms. Cada diferencia es un comportamiento,
fijado por reglas de modelo y firmware (`KNOWN_RULES`, cada una con dónde se vio).

![Lo que hace la mayoría de los dispositivos Hikvision, en líneas, y dónde las rompe cada firmware: 7 dispositivos, todos distintos, tres de ellos con la misma V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.es.svg)

Dónde se vio cada una, sin dispositivo ni extra: esta biblioteca midió uno de los
dispositivos, y otros proyectos informaron de los demás:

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

Para un dispositivo que la biblioteca aún no conoce, da tus propias reglas:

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

`overrides=BehaviourPatch(...)` prevalece sobre todas las reglas.

## Todo lo que hace

Cada función, según a qué pertenece. Las marcadas como *write* cambian el dispositivo y
vuelven a leer lo que escribieron.

### El dispositivo: `hik`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | Se conecta y lee el dispositivo una vez, solo GET; salir del bloque lo cierra. Opciones: `session=` (una sesión de aiohttp), `port=`, `https=`, `ssl_context=`, `trusted=`, `session_login=`, `allow_basic_over_http=`, `rtsp_port=`, `rules=`, `overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | Quién es; `id` es estable, para IDs únicos |
| `hik.kind` | `Kind.CAMERA`, `RECORDER`, `DOOR_STATION`, `INDOOR_STATION` u `OTHER` |
| `hik.supports` | Qué puede hacer: imagen, streaming, eventos, smart, PTZ, audio bidireccional, intercomunicador, puertas, festivos, entradas, salidas (None donde no lo dice) |
| `hik.cameras`, `hik.camera` | Sus cámaras, una por canal; `camera` es la primera |
| `await hik.channels()` | De dónde viene cada cámara: la de un grabador (`name`, `online` ahora) o la propia (`local`) |
| `hik.events` | Sus eventos (abajo); None cuando no tiene |
| `hik.ports` | Sus entradas de alarma y salidas de relé, también las de las cámaras de un grabador |
| `await hik.io_states()` | Si cada entrada está en alarma y cada salida activa |
| `await hik.set_output(port, on=)` | Activa o desactiva una salida de relé (*write*) |
| `await hik.disks()` | Los discos o NAS en los que graba: estado, capacidad, espacio libre |
| `await hik.reboot()` | Lo reinicia (*write*): inalcanzable durante un minuto o dos |
| `hik.door_station` | Sus puertas, ajustes y altavoz (abajo), cuando es un videoportero |
| `hik.indoor_station` | Su escena, alarma, relés y llamadas (abajo), cuando es una unidad interior |
| `hik.alarm_panel` | Sus particiones y zonas (abajo), cuando es un panel de alarma AX PRO |
| `await hik.report()` | Qué es y qué responde, anonimizado, para un informe de dispositivo |
| `await hik.check()` | Pregunta quién es: lanza el fallo de un dispositivo caído o que rechaza la cuenta |
| `hik.device` | Nivel 2 (abajo) |

</details>

### Una cámara: `hik.camera`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `await camera.snapshot(stream)` | Un JPEG ahora, del flujo principal salvo que se indique `StreamKind.SUB` o un id de flujo |
| `await camera.stream_url(stream, credentials=)` | Su dirección RTSP, en el puerto que informa el dispositivo; `credentials=False` para registrarla |
| `camera.main`, `camera.sub` | Sus flujos, cuando el dispositivo los enumera |
| `camera.live(stream, audio=)` | Un espectador del flujo en directo para WebCodecs (`[rtsp]`), compartido con los demás espectadores |
| `await camera.detections()` | Cada detección que ejecuta (`Detection.MOTION`, `LINE_CROSSING`, `INTRUSION`, `FACE`, `PIR`…), y si está activa |
| `await camera.switch(detection, on=)` | Activa o desactiva una detección, conservando sus ajustes (*write*) |
| `await camera.recorded_days(year, month)` | Los días de un mes con grabaciones |
| `await camera.recordings(start, end)` | Las grabaciones que se solapan con un periodo, las más antiguas primero |
| `camera.download(recording)` | Un archivo grabado, por partes (`async for`) |
| `await camera.image()` | Cada ajuste de su imagen, con su rango u opciones y su valor |
| `await camera.set_image(setting, value)` | Cambia un ajuste de la imagen (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | Si su máscara de privacidad está activa; la activa o desactiva (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | Los textos que escribe sobre su imagen; cambia uno y escribe solo lo que cambia (*write*) |
| `await camera.presets()`, `goto(preset)` | Sus preajustes PTZ; gira hacia uno |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | Se mueve hasta `stop()`, cada velocidad de -100 a 100 |
| `await camera.step(direction)` | Le da un toque de un paso: `pan_left`, `tilt_up`, `zoom_in`… |

</details>

### Eventos: `hik.events`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `events.sources` | Los eventos que notifica: `EventSource(type, channel)`, y `source.kind` (`motion` para `vmd`) |
| `async for source, state in events.watch()` | Cada evento que se activa o desactiva, ejecutando entretanto el flujo de alertas |
| `await events.run()` | Mantiene abierto el flujo de alertas hasta que se cancela, para los suscriptores |
| `events.subscribe(callback, source)` | Avisa cuando cambia una fuente (cualquiera, si es None); devuelve la función para cancelar la suscripción |
| `events.state(source)` | Cómo está: `active`, `changed`, `count`; un evento que deja de enviar se desactiva a los 5 s |
| `events.push(body, content_type)` | Recibe una notificación que el dispositivo envió a un servidor de notificaciones, como lo haría el flujo |

</details>

### Un videoportero: `hik.door_station`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `door.info` | Lo que tiene: `doors`, `locks`, `door_name(door)`, `inputs`, `outputs`, `call_buttons`, `sub_modules`, `talk` |
| `await door.open_door(door)` | Abre una puerta: da un pulso a su cerradura (*write*); `NotALock` cuando su salida no maneja ninguna |
| `await door.hold_door_open(door, held=)` | Mantiene una puerta abierta, o la devuelve a lo normal (*write*) |
| `await door.read_door_modes()` | Si cada puerta sigue su cerradura o está retenida |
| `await door.call_status()` | Libre, sonando o en llamada |
| `async for ring in door.rings()` | Cada timbrazo cuando empieza, luego contestado o perdido, solo por el estado de la llamada: para un videoportero que llama a otra unidad interior |
| `await door.talk(on_end, on_sound=)` | Abre su altavoz fuera de una llamada (audio bidireccional ISAPI): `send()`, `play()`, `close()`; con `on_sound=`, entrega lo que oye su micrófono mientras tanto |
| `await door.read_settings()`, `read_setting_values(settings)` | Los ajustes que ofrece (volúmenes, tiempo de apertura y nombre de la puerta, imagen, aviso de voz, flujos, pantalla…) y sus valores |
| `await door.write_setting(setting, value)` | Cambia uno (*write*) |
| `await door.read_inputs()`, `read_outputs()` | Lo que leen sus entradas y lo que manejan sus salidas |
| `await door.read_access_events()` | Lo que dice su registro de accesos desde la última lectura: cómo se abrieron las puertas, sus alarmas |
| `await door.read_overview()` | El inicio de su página web: personas, tarjetas, huellas dactilares, entradas del registro (`Capacity`), red, dispositivos vinculados |
| `door.people` | Las personas a las que deja entrar y sus tarjetas: `persons()`, `person(no)`, `cards()`, `card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | Añade o cambia una persona, quita una y sus tarjetas (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | Las tarjetas de una persona (*write*) |
| `await door.read_door_passwords()` | Cuáles de sus contraseñas de puerta están fijadas (nunca cuáles son) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | Fija una contraseña de puerta pública aún sin fijar, quita algunas (*write*) |
| `await door.read_caller()` | El dispositivo de la llamada: edificio, unidad, planta, zona, número, tipo |
| `await door.read_clock()` | La hora que mantiene |
| `await door.read_health()` | Su CPU, y cuántos clientes reciben flujo de él |
| `await door.read_video_clients()` | Quién ocupa sus sesiones de vídeo: la dirección de cada una |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | El servidor SIP en el que se registra su línea VoIP; la apunta al tuyo (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | Si la línea VoIP suena primero; lo hace así (*write*) |
| `await door.read_p2p()` | Si sus líneas VoIP llaman por P2P en vez de registrarse |
| `door.voip` | La cuenta de cada línea SIP, con cualquier servidor o centralita: `register(VoipAccount(server=…, number=…, password=…))`, `wait_registered()`, `lines()`, `limits()`; los números a los que llama por P2P; sus códecs (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | El tono que oye un visitante mientras suena, y cuál puede ser |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | Importa un WAV como ese tono, o lo quita (*write*) |
| `door.screen` | Su pantalla táctil: `pictures()`, `add_picture()`, `remove_picture()`, `program()`, `show()`, `text()`, `set_text()`, `limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | El resto del videoportero: su lugar y enlaces, sus botones de llamada, los números a los que llama, los ascensores |
| `async with door.alarms() as alarms` | Cada alarma cuando ocurre, solo por el puerto 8000 (`[sdk]`) |

</details>

### Una unidad interior: `hik.indoor_station`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `indoor.info` | Lo que tiene: sus escenas, relés y órdenes de llamada |
| `await indoor.read_scene()`, `set_scene(scene)` | La escena de la casa (`Scene.HOME`, `OUT`…); la cambia (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | Si su alarma está armada; la arma o desarma (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | Sus relés; enciende o apaga uno (*write*) |
| `await indoor.call_status()` | Libre, sonando o en llamada |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | Contesta, rechaza o termina su llamada (*write*) |
| `await indoor.open_door(door)` | Abre una puerta de su videoportero (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | La hace sonar y dice qué hacen en la casa, solo por el puerto 8000 (`[sdk]`, *write*) |
| `await indoor.notify(title, text, picture=)` | Muestra un aviso en su pantalla, solo por el puerto 8000 (`[sdk]`, *write*) |

</details>

### Un panel de alarma: `hik.alarm_panel`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `await panel.status()` | Todo su estado, con periféricos y baterías |
| `await panel.partitions()` | Cada partición: si está armada, cómo, y si está en alarma |
| `await panel.zones()` | Cada zona: su detector, si está armada, anulada o en alarma |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | Arma una partición, o todas, sin nadie o con gente dentro (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | La desarma; borra sus alarmas (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | Deja una zona fuera del armado; la vuelve a vigilar (*write*) |

</details>

### Por la nube: `[cloud]`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | Una cuenta de la aplicación Hik-Connect; `route=` elige otro camino |
| `await account.devices()` | Sus dispositivos: nombre, modelo, número de serie, si cada uno está en línea |
| `async with aiohikvision.connect_cloud(account, device) as hik` | El dispositivo, con el mismo objeto que `connect()` |
| `account.at(device)` | Lo que la nube hace con un dispositivo: `open_door()`, `snapshot()`, `live()`, `talk()`, `read_call()`, `answer_call()`, `reject_call()`, `hang_up()`, `cameras()`, `areas` |
| `async for message in account.messages()` | Los timbres, las alarmas y los dispositivos que se desconectan, cuando ocurren |

</details>

### Llamadas por SIP: `[sip]`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | El puerto UDP, que solo oye a los videoporteros que conoce; `on_dropped` recibe la dirección de cualquier otro datagrama (una puerta tras el NAT de un router) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | El servidor de la línea VoIP del videoportero: suena, y atiende, rechaza y cuelga bajo órdenes, en los puertos que indiques (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | Escucha; cuelga y rechaza todo, y se detiene |
| `await calls.answer(call_id, video=)` | Atiende una llamada que suena (200 OK) |
| `await calls.reject(call_id, code)` | La rechaza; con 486 la puerta muestra "ocupado" |
| `await calls.hangup(call_id)` | Cuelga una llamada atendida (BYE) |
| `calls.current(door)` | La llamada de un videoportero que no ha terminado |
| `calls.register(account, on_change=)` | Lo convierte en una extensión de otro servidor SIP, incluida una unidad interior: sus llamadas suenan aquí; `unregister(extension)` la retira |
| `calls.send_digit(call_id, "#")` | Pulsa una tecla del teléfono durante una llamada atendida: `#` pide a una unidad interior que abra la puerta |
| `call.state`, `end_reason` | `CallState.RINGING`, `ANSWERED`, `ENDED`; por qué terminó (`EndReason`) |
| `call.push(frame)` | Envía una trama G.711 de 20 ms del micrófono a la puerta (`[rtp]`) |
| `call.watch()` | Un espectador del vídeo de la puerta durante la llamada, como el de `camera.live()` |
| `Registrar(passwords=)` | Acepta el REGISTER de los videoporteros: `registration(host)`; con `passwords=`, pide a cada línea su contraseña |
| `CallHistory(path, keep=, picture=)` | Las llamadas de los últimos días en un archivo SQLite, con una foto de cada una: `calls()`, `picture(id)`, `remove(id)`, `clear()`; su `take` es el `on_change` de `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | El sonido del videoportero en un navegador por WebRTC, en ambos sentidos: `answer(offer)`, `play(sound)`, `close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | Cómo quiere su audio un videoportero (paquetes de 40 ms en un DS-KD8003) |

</details>

### Vídeo en directo: `[rtsp]`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `async with camera.live() as view` | Se une a la sesión del flujo; `async for` da `DecoderConfig`, y luego `VideoChunk`s desde la última imagen clave |
| `live(audio=True)` | Añade `AudioConfig` y `AudioChunk`s (G.711, AAC, Opus) |
| `hik.hub`, `LiveHub` | Las sesiones de un dispositivo, una sesión RTSP por flujo, que termina 10 s después de su último espectador |

</details>

### Nivel 2: `hik.device`

<details>
<summary>Funciones</summary>

| | Qué hace |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | Quién es en detalle; lo que dice que puede hacer (`support(Domain.PTZ)`); cómo se comporta donde los dispositivos difieren |
| `device.system` | `clock()`, `holidays()`, `set_holiday()`, `protocols()`, `proxy_channels()`, `reboot()` |
| `device.streaming` | `streams()`, `snapshot(stream, width=, height=)`, `rtsp_url()`, `sessions()` |
| `device.events` | `sources()`, `alarm_servers()`, `set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()`, `states()`, `switch()`, `armed()`, `arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | Un servicio por dominio; None donde el dispositivo no tiene |
| `device.areas`, `schedules`, `overlays` | Dónde miran las detecciones de una cámara, la semana en que están armadas, y la fecha y el nombre sobre la imagen |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | Lo que una cámara cuenta, reconoce y mide: personas, colas, rostros, matrículas (y barreras), temperaturas |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | Qué se graba y cuándo, las cámaras que alcanza un grabador, el registro del dispositivo, su red y sus cuentas |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | Los planes semanales de puertas y personas, huellas y rostros, lectores de tarjetas; cómo está configurado un panel de alarma |
| `device.link` | Nivel 1: `read_xml()`, `read_json()`, `read_text()`, `read_bytes()`, `write_xml()`, `call()` |
| `device.report()`, `summary()` | El informe anonimizado; cómo se reconoció, para un registro |

</details>

### Errores

<details>
<summary>Todos los errores</summary>

Todo error es un `HikvisionError`:

| | Cuándo |
|---|---|
| `BadCredentials` | El dispositivo rechazó la cuenta, tras un desafío nuevo |
| `LockedOut` | Bloqueó la cuenta o nuestra dirección; la biblioteca se detiene antes de llegar ahí |
| `Forbidden` | A la cuenta le falta un privilegio |
| `Unreachable` | Sin conexión, o sin respuesta a tiempo |
| `SdkPortOnly` | No responde por HTTP, pero el puerto 8000 sí: conecte con `sdk=True`. Es un `Unreachable` |
| `Unsupported` | No está en este dispositivo o firmware |
| `DeviceRejected` | Lo entendió y lo rechazó (valor erróneo, ocupado); `VerifyMismatch` cuando al volver a leer da otro valor, `PictureRefused` para una imagen de pantalla, `NoCall` cuando dice no tener llamada que contestar, rechazar o terminar |
| `InsecureAuth` | Pide una autenticación que expondría la contraseña (Basic sobre HTTP sin cifrar) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | No es un dispositivo ISAPI; no es un videoportero; una puerta cuya salida no maneja ninguna cerradura |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | No se pudo abrir el flujo; se rechazó la cuenta; no queda ninguna sesión de vídeo; ningún códec que un navegador decodifique |
| `MissingExtra` | Una parte usada sin su extra (también un `ImportError`) |
| `NotImplementedYet` | aiohikvision todavía no lo hace; no se envió nada |
| `CaptchaNeeded`, `VerificationCodeNeeded` | La nube pide un captcha (es un `BadCredentials`); falta el código de verificación de un dispositivo cifrado, o es erróneo |

`CallError` (una orden para una llamada que no existe, o que no está en ese estado) y
`TalkError` (no se pudo abrir el altavoz) vienen de las llamadas y del habla.

`python -m aiohikvision report <address>` y `live <address>` hacen lo mismo desde un terminal.

</details>

## Extras

Cada parte es un extra; la instalación predeterminada no tiene ninguna dependencia, y una parte usada sin
su extra lanza `MissingExtra`, que indica qué instalar.

| Extra | Instala | Para |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | los dispositivos por ISAPI: todo lo anterior salvo las llamadas |
| `rtsp` | av (PyAV) | vídeo en directo (`camera.live()`, `LiveHub`); el vídeo de una llamada leído con PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | las llamadas de los videoporteros |
| `rtp` | audioop-lts | RTP y G.711: el sonido de las llamadas |
| `crypto` | cryptography | flujos de programa cifrados de las grabaciones |
| `cgi` | `[isapi]` | cámaras antiguas que tienen el CGI de Hikvision y no tienen ISAPI ([lee esto antes](#el-extra-cgi)) |
| `sdk` | cryptography | ISAPI y capturas por el puerto 8000, el del SDK de Hikvision: solo para lo que ISAPI por HTTP no alcanza ([lee esto antes](#el-extra-sdk)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | un dispositivo que tu red no alcanza, por la nube de Hikvision, con el usuario y la contraseña de la aplicación Hik-Connect ([lee esto antes](#el-extra-cloud)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | el vídeo de una llamada, recibido con aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` solo necesita PyAV); el analizador RTP de aiortc (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | el sonido de un videoportero en un navegador, en ambos sentidos, por WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | sustitutos de hikvision y hikconnect ([cómo usarlos](#migrar-a-ella)) |
| `all` | todo | |

### El extra `cgi`

> [!WARNING]
> - Usa `cgi` solo para una cámara que no admite ISAPI.
> - Antes, actualiza el firmware de la cámara y comprueba si ya admite ISAPI.
> - Hikvision [retiró CGI de sus cámaras IP en junio de
>   2022](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf):
>   los proyectos nuevos deben usar ISAPI.
> - Una cámara tan antigua puede aceptar solo el inicio de sesión Basic, y por HTTP cualquiera en la
>   red puede leer la contraseña. `connect()` lo rechaza salvo que pases `allow_basic_over_http=True`.

CGI es lo que era ISAPI antes de tener su prefijo: los mismos recursos, sin `/ISAPI` delante. No hay
nada que elegir: cuando una cámara no tiene ISAPI, `connect()` busca su CGI y lo usa, y
`hik.device.link.cgi` pasa a ser `True`. Solo se probó con dispositivos simulados:
[cuéntanos](https://github.com/webysther/aio-hikvision/issues) si funciona en tu cámara.

| Ruta CGI | Qué obtienes |
|---|---|
| `/System` | quién es la cámara, su reloj, su registro y sus discos: `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | sus imágenes y su vídeo: `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | los ajustes de la imagen y lo que se escribe sobre ella: `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | su detección de movimiento y dónde mira: `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | los eventos en cuanto ocurren y cuándo está armado cada uno: `hik.events`, `hik.device.schedules` |
| `/Record` | cuándo graba: `hik.device.recorder` |
| `/PTZCtrl` | moverla, y sus posiciones predefinidas: `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | sus entradas y salidas de alarma: `hik.ports`, `hik.set_output()` |
| `/Network` | su red: `hik.device.network` |

No tiene nada más: falta lo que ISAPI añadió después, como las detecciones inteligentes y la búsqueda
de grabaciones. Salvo el interruptor de la detección de movimiento, cambiar una cámara de esta
forma nunca se probó en una real: el registro lo dice la primera vez.

![De PSIA, pasando por el SDK y CGI, a ISAPI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.es.svg)

¿Por qué dar soporte a algo tan antiguo? Una cámara que todavía funciona no debería acabar en la basura
porque su API envejeció. Es el motivo que da Home Assistant para controlar dispositivos por
[infrarrojos](https://www.home-assistant.io/blog/2026/04/01/release-20264/) y por
[radio](https://www.home-assistant.io/blog/2026/05/06/release-20265/): alargar la vida de los
dispositivos que ya existen y reducir los residuos electrónicos.

> [!NOTE]
> PSIA, aún más antigua, no está soportada: ninguno de los proyectos que aiohikvision sigue la usa. Si
> tu cámara no tiene nada más nuevo, [abre una issue](https://github.com/webysther/aio-hikvision/issues) y pídela.

### El extra `sdk`

> [!WARNING]
> - Usa `sdk` solo para un dispositivo que no admite ISAPI por HTTP, o para algo que solo
>   existe mediante el SDK (listado abajo).
> - Antes, actualiza el firmware del dispositivo y comprueba si ya admite ISAPI.
> - Hikvision sigue publicando su SDK, pero ya no lo recomienda para proyectos nuevos:
>   [recomienda integrarse mediante su
>   API](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

`connect(host, username, password, sdk=True)` envía las mismas peticiones ISAPI por el puerto
8000: las lecturas, los cambios y las capturas funcionan como por HTTP. El firmware debe tener
ISAPI, aunque no lo ofrezca por HTTP. Los eventos y la voz usan los canales propios del puerto;
las descargas y los archivos necesitan HTTP. Es solo Python, sin ningún archivo del SDK: se
leyó el tráfico del SDK y se escribieron pruebas hasta que la biblioteca envió lo mismo y
recibió las mismas respuestas. Las lecturas, las capturas, el movimiento y las alarmas de un
intercomunicador se comprobaron en un DS-KD8003 (V3.7.3) real; el resto aún no se ha probado en
un dispositivo real, y el registro lo avisa.

Lo que solo existe mediante el SDK, y si `sdk` ya lo hace:

| Solo mediante el SDK | Con `sdk` |
|---|---|
| Un dispositivo que solo responde por el puerto 8000 | Sí |
| Llamar a una unidad interior | Sí, aún sin probar en un dispositivo real: `hik.indoor_station.ring()` |
| Un aviso, con texto e imagen, en una unidad interior | Sí, aún sin probar en un dispositivo real: `hik.indoor_station.notify()` |
| Las alarmas de un intercomunicador en el momento: SOS, cerradura inteligente… | Sí: `hik.door_station.alarms()` |
| El movimiento de un videoportero sin flujo de eventos | Sí: `hik.events` |
| Hablar por un videoportero sin audio bidireccional por ISAPI | Sí, aún sin probar en un dispositivo real: `hik.door_station.talk()` |

### El extra `cloud`

> [!WARNING]
> No se sabe de nadie que lo haya usado con una cuenta real: solo se probó con nubes simuladas.
> Hikvision no documenta la API de la aplicación Hik-Connect y puede cambiarla en cualquier momento, y
> no hemos leído qué dicen sus condiciones sobre otros programas. Usa una cuenta creada para esto, con
> los dispositivos compartidos con ella, y [cuéntanos](https://github.com/webysther/aio-hikvision/issues) si funcionó.

Llega a un dispositivo que tu red no alcanza, con el usuario y la contraseña de la aplicación
Hik-Connect. `connect_cloud()` devuelve el mismo objeto que `connect()`:

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

Las lecturas, los cambios y las capturas funcionan así. Lo que hace la propia nube está en la cuenta:
puertas, llamadas, capturas, vídeo en directo, conversación y áreas de alarma con `account.at(device)`,
y los timbres y las alarmas con `account.messages()`:

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- Mantén un solo `CloudAccount` por cuenta: inicia sesión en su primera petición y la renueva. La nube
  rechaza una cuenta que inicia sesión demasiadas veces.
- Cuando el inicio de sesión pide un captcha, se lanza `CaptchaNeeded`: muestra la imagen de
  `await account.captcha()` a una persona y pasa lo que lea a `await account.answer_captcha(code)`.
- Un dispositivo con el cifrado de imagen y vídeo activado necesita el código de verificación de su
  etiqueta: `connect_cloud(account, device, verification_code=...)`, y lo mismo en `account.at()`.
- Una cuenta envía cinco peticiones por segundo como máximo, repartidas entre sus dispositivos:
  conectar con uno tarda varios segundos.
- Los eventos (`hik.events`), las descargas y los archivos necesitan la red del dispositivo.

El tercer argumento de `CloudAccount` elige otro camino. Hik-Connect for Teams tiene una API oficial,
que usa las claves de su cuenta y solo reenvía XML y JSON: sin capturas, vídeo, sonido ni mensajes.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

Para un camino propio, escribe una clase que implemente `aiohikvision.CloudRoute`.

El informe de un dispositivo así: `python -m aiohikvision report <serial> --cloud --username <user>`,
o, con una cuenta de Teams, `--cloud europe --username <appKey>`.

## Otros proyectos

### ¿Por qué otro proyecto?

| Biblioteca | Qué es | Cubierto |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | La biblioteca de [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) del núcleo de Home Assistant | 100% |
| [hikvision](https://github.com/fbradyirl/hikvision) | La detección de movimiento de las cámaras antiguas de [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) del núcleo de Home Assistant | 100% |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | La central de alarma AX PRO | 100% |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | Dispositivos por la nube de la aplicación Hik-Connect | 100% |

| Proyecto | Qué es | Cubierto |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | Videoporteros y unidades interiores: el complemento Hikvision Doorbell | 100% |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Cámaras y grabadores en Home Assistant; sin mantenimiento, migra a [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | El flujo de alertas en Home Assistant; sin mantenimiento, migra a [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | Un servidor SIP para videoporteros, unido al navegador por WebRTC | 100% |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | Habla por el videoportero y reproduce archivos en él; sin cambios desde noviembre de 2025, para hablar desde Home Assistant usa [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100% |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Timbre y puertas en Home Assistant, por ISAPI | 100% |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | Videoporteros de 2 hilos en Home Assistant, con el SDK de Hikvision | 100% |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | El videoportero como timbre con vídeo de Apple HomeKit | 100% |

Ninguno basta por sí solo:

![Doce proyectos para Hikvision en círculos que se cruzan en parte: el mayor tiene 41 de las 103 funciones y hacen falta 10 proyectos para tenerlas todas](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.es.svg)

Así que pasó lo de siempre:

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="Viñeta: hay 14 estándares que compiten; alguien crea uno que cubre los casos de uso de todos; pronto hay 15 estándares que compiten"></a>

Con una diferencia: esta hace [lo que hace cada uno de los demás](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md):

![Lo que aiohikvision cubre de cada proyecto, en conjuntos: cada uno es un círculo del tamaño de sus funciones, entero dentro del de aiohikvision](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.es.svg)

[Migrar a ella](https://github.com/webysther/aio-hikvision/blob/main/README.es.md#migrar-a-ella) desde
hikvision o hikconnect es cambiar el import.

### Migrar a ella

aiohikvision aspira a ser la única biblioteca que necesiten los proyectos Hikvision.
Para venir de otra biblioteca, instala el extra `shim` y cambia el import; tu código sigue igual:

```bash
pip install "aiohikvision[shim]"
```

| Biblioteca | Antes | Después |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

Cada sustituto tiene todos los métodos del original, con los mismos nombres, argumentos, respuestas y
errores, y el trabajo lo hace aiohikvision. El docstring de cada módulo dice en qué se diferencia.
Para código nuevo, mejor la API de aiohikvision.

## Calidad

Más de 4400 pruebas sostienen la biblioteca, y nada se publica mientras falle una de estas:

- **100% de cobertura.** Es el mínimo, no una meta: con 99,99% la CI falla.
- **mypy strict**, en la biblioteca y en sus pruebas.
- **Los avisos son errores**: algo obsoleto en una dependencia hace fallar las pruebas antes de llegar a ti.

## Desarrollo

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

Las pruebas nunca llegan a un dispositivo: se ejecutan contra dobles de los medidos
(`tests/fakes`), con respuestas anonimizadas. Para probar uno real, copia `.env.example` a `.env`
(git lo ignora), rellena su dirección y cuenta, y ejecuta `uv run pytest -m device -s`:
esas pruebas solo leen (cualquier petición que pudiera cambiar el dispositivo falla antes de salir), e
imprimen lo que midieron. Los ejemplos de arriba leen las mismas variables: `set -a; . ./.env; set +a`
las exporta a tu shell.
