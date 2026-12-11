<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · **Español** · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/pypi/l/aiohikvision)](https://github.com/webysther/aio-hikvision/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

Biblioteca asyncio para dispositivos Hikvision: cámaras, grabadores y videoporteros por
ISAPI, y las llamadas SIP de los videoporteros. Está totalmente tipada, no depende de
Home Assistant e instala solo las partes que usas. Aspira a ser la única biblioteca que
necesiten los proyectos Hikvision de Home Assistant; su primer usuario es
[Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station).

Todos los dispositivos que ha conocido funcionan porque alguien envió su informe. El
tuyo puede ser el siguiente: los pasos de abajo llevan cinco minutos.

## Tu dispositivo, paso a paso

### 1. Instala

```sh
pip install "aiohikvision[isapi]"
```

Python 3.13 o posterior. Cada parte de la biblioteca es un extra, y la instalación
predeterminada no tiene ninguna dependencia:

| Extra | Instala | Para |
|---|---|---|
| (ninguno) | nada | los modelos, en qué difieren los dispositivos (`behaviours`), los errores |
| `isapi` | aiohttp, yarl, defusedxml | `HikvisionClient`, `Device`, `DoorStation`: la API HTTP de los dispositivos |
| `rtp` | audioop-lts | RTP y G.711: el audio de las llamadas, en ambos sentidos |
| `rtsp` | av (PyAV) | el vídeo en directo (`camera.live()`, `LiveHub`); el vídeo de una llamada, leído con PyAV (`VideoSource.PYAV`) |
| `sip` | `[rtp]`, aiosipua | las llamadas SIP de los videoporteros |
| `crypto` | `[isapi]`, cryptography | los flujos de programa cifrados de las grabaciones |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | el vídeo de una llamada, recibido con aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` solo necesita PyAV); el lector RTP de aiortc (`RtpParser.AIORTC`) |
| `all` | todo | |

Una parte usada sin su extra lanza `MissingExtra`, que indica qué instalar.

### 2. Conoce tu dispositivo

`aiohikvision.connect(...)` lee, una sola vez y solo con GET, quién es el
dispositivo, qué puede hacer y cómo se comporta. Nada cambia en el dispositivo.

```python
import asyncio
import os
from pathlib import Path

import aiohikvision


async def main() -> None:
    async with aiohikvision.connect(
        os.environ["DEVICE_HOST"],
        os.environ["DEVICE_USERNAME"],
        os.environ["DEVICE_PASSWORD"],
        port=int(os.environ.get("DEVICE_PORT", "80")),
    ) as hik:
        print(hik.name, "·", hik.model, hik.firmware, "·", hik.kind)
        print(hik.supports)
        print(hik.camera, await hik.camera.stream_url(credentials=False))
        Path("picture.jpg").write_bytes(await hik.camera.snapshot())


asyncio.run(main())
```

En un videoportero DS-KD8003 imprime:

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915 · door_station
Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102> rtsp://192.0.2.10:554/Streaming/Channels/101
```

Pásale la sesión `aiohttp` de tu aplicación con `aiohikvision.connect(..., session=session)`.
`hik.camera` lista sus flujos (`camera.streams`), captura una
imagen (`snapshot()`) y da la dirección RTSP de cada uno (`stream_url()`).

## Eventos y controles

`hik.events` indica qué eventos notifica el dispositivo y sigue sus estados. Los eventos que dejan de llegar se desactivan tras cinco segundos; en dispositivos sin eventos, `hik.events` es `None`. Las cámaras permiten consultar y cambiar detecciones con `detections()` y `switch()`. `hik.ports` enumera las entradas y salidas; `io_states()` consulta sus estados y `set_output()` controla una salida. También están disponibles discos, reinicio, grabaciones, ajustes de imagen, máscara de privacidad y PTZ.

### 3. Genera su informe

El informe es todo lo que la biblioteca lee del dispositivo y lo que deduce de ello:
sus documentos, **anonimizados** (sin cuenta, dirección, número de serie, MAC ni los
nombres que le diste), los dominios que muestra y cómo la biblioteca cubre cada uno,
los comportamientos que usa y por qué, y lo que no reconoció. Desde una terminal:

```sh
export AIOHIKVISION_PASSWORD='the password'   # or leave it out to be asked
python -m aiohikvision report 192.0.2.10 --username admin
```

```text
DS-KD8003-IME1(B) V3.7.3 build 260915 (VIS)
Domains: streaming (service), events (door_station), io (door_station), video_intercom (door_station), access_control (door_station), two_way_audio (door_station)
  talk_packet: 40ms (rule)
  alert_stream: multipart (default)
  call_status: advertised (default)
  triggers: event_triggers (default)
Report written to aiohikvision-report-DS-KD8003-IME1-B.json: read it, then attach it to https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml
```

Las líneas con `!` son lo que le falta a la biblioteca para tu dispositivo: valores que
no reconoce, documentos que fallaron o la falta de una regla para tu modelo y firmware.
En tu propio código, `await hik.report()` devuelve el mismo informe
(`report.to_json()`).

### 4. Envíalo

Primero lee el archivo: no debería contener nada de tu casa, y puedes quitar todo lo
que prefieras no compartir. Después
[abre un informe de dispositivo](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml),
adjúntalo y cuenta qué funciona y qué no. Un informe se convierte en un fixture de las
pruebas, en una regla para tu modelo y firmware, y en los servicios que necesita tu
dispositivo: la biblioteca mejora de la misma forma para todos los dispositivos.

### 5. Cuando algo falla

El registro de depuración de la biblioteca es breve y dice lo que importa, una sola vez:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

- cómo se reconoció el dispositivo: su modelo y firmware, los dominios que muestra y
  cómo se cubre cada uno, los comportamientos que no son los predeterminados y la regla
  que los definió;
- sus flujos, cuando se leen por primera vez y cuando cambian;
- cada petición que falla, la primera vez, y cuando vuelve a responder; ninguna línea
  para las peticiones que funcionan.

Adjunta ese registro al issue junto con el informe. En Home Assistant, usa **Habilitar
el registro de depuración** en la integración: el registro de la biblioteca viene
incluido.

## Para profundizar

La biblioteca tiene tres niveles: `connect()` y `Hikvision` responden a las preguntas habituales de una integración; `Device` y sus servicios ofrecen capacidades tipadas por dominio; `IsapiLink` y los parsers permiten acceder a cada documento ISAPI completo. Baja un nivel cuando necesites más control. Cada nivel superior solo utiliza el inmediatamente inferior.

Los modelos y las versiones de firmware pueden comportarse de forma distinta. `Behaviours` describe esas diferencias y `KNOWN_RULES` aplica reglas observadas para cada dispositivo. Puedes pasar reglas propias a `connect(..., rules=...)`; `overrides=BehaviourPatch(...)` prevalece sobre todas ellas. El código consulta el comportamiento resuelto, no el modelo directamente.

`hik.door_station` ofrece las puertas, entradas, salidas, ajustes y el altavoz. Las llamadas SIP se reciben con `CallServer`, para que la aplicación pueda responder, rechazar o colgar. Durante la llamada, `call.push(frame)` envía audio G.711 y `CallServer(on_audio=...)` recibe el audio del portero. Se necesitan paquetes RTP de 40 ms y G.711 como único códec SIP. Consulta las decisiones sobre [llamadas híbridas](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md), [audio del portero por SIP](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md) y los [resultados medidos](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md).

La biblioteca cubre identidad y capacidades del dispositivo, cámaras y streams, eventos, detecciones y E/S, grabaciones, ajustes de imagen, PTZ, grabadores y llamadas SIP de videoporteros. También incluye vídeo en directo: el RTSP se lee con PyAV y se entrega en fragmentos listos para WebCodecs en el navegador (`camera.live()`, `LiveHub`; consulta el [README en inglés](https://github.com/webysther/aio-hikvision/blob/main/README.md#live-video)). Guías de migración: [pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md), [hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md) y [proyectos de interfono](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md).

Desarrollo: `uv sync`, `uv run pytest --cov`, `uv run mypy`, `uv run ruff check .` y `uv run ruff format --check .`. Las pruebas usan réplicas en `tests/fakes` y nunca acceden a dispositivos reales.

Licencia MIT, salvo las partes derivadas de [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge), que conservan la [Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE): la capa ISAPI, la autenticación digest y sus pruebas y réplicas. Hikvision es una marca registrada de su propietario; este proyecto no está afiliado. Consulta el [README en inglés](https://github.com/webysther/aio-hikvision/blob/main/README.md) para más detalles.
