<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · **Italiano**

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/pypi/l/aiohikvision)](https://github.com/webysther/aio-hikvision/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

Libreria asyncio per i dispositivi Hikvision: telecamere, videoregistratori e citofoni
via ISAPI, e le chiamate SIP dei videocitofoni. È completamente tipizzata, non dipende
da Home Assistant e installa solo le parti che usi. Punta a essere l'unica libreria di
cui hanno bisogno i progetti Hikvision di Home Assistant; la prima a usarla è
[Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station).

Ogni dispositivo che ha incontrato funziona perché qualcuno ne ha inviato il rapporto.
Il tuo può essere il prossimo: i passi qui sotto richiedono cinque minuti.

## Il tuo dispositivo, passo dopo passo

### 1. Installa

```sh
pip install "aiohikvision[isapi]"
```

Python 3.13 o più recente. Ogni parte della libreria è un extra, e l'installazione
predefinita non ha alcuna dipendenza:

| Extra | Installa | Per |
|---|---|---|
| (nessuno) | niente | i modelli, come differiscono i dispositivi (`behaviours`), gli errori |
| `isapi` | aiohttp, yarl, defusedxml | `HikvisionClient`, `Device`, `DoorStation`: l'API HTTP dei dispositivi |
| `rtp` | audioop-lts | RTP e G.711: l'audio delle chiamate, in entrambe le direzioni |
| `rtsp` | av (PyAV) | il video live (`camera.live()`, `LiveHub`); il video di una chiamata, letto con PyAV (`VideoSource.PYAV`) |
| `sip` | `[rtp]`, aiosipua | le chiamate SIP dei citofoni |
| `crypto` | `[isapi]`, cryptography | i flussi di programma cifrati delle registrazioni |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | il video di una chiamata, ricevuto con aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` richiede solo PyAV); il lettore RTP di aiortc (`RtpParser.AIORTC`) |
| `all` | tutto | |

Una parte usata senza il suo extra solleva `MissingExtra`, che dice cosa installare.

### 2. Conosci il tuo dispositivo

`aiohikvision.connect(...)` legge, una sola volta e solo con GET, chi è il
dispositivo, cosa sa fare e come si comporta. Sul dispositivo non cambia nulla.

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

Su un citofono DS-KD8003 stampa:

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915 · door_station
Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102> rtsp://192.0.2.10:554/Streaming/Channels/101
```

Passagli la sessione `aiohttp` della tua applicazione con `aiohikvision.connect(..., session=session)`.
`hik.camera` elenca i suoi flussi (`camera.streams`), scatta
una foto (`snapshot()`) e dà l'indirizzo RTSP di ciascuno (`stream_url()`).

## Eventi e controlli

`hik.events` indica gli eventi notificati dal dispositivo e ne segue lo stato. Un evento che non viene più inviato si disattiva dopo cinque secondi; se il dispositivo non ha eventi, `hik.events` è `None`. Le telecamere consentono di consultare e commutare i rilevamenti con `detections()` e `switch()`. `hik.ports` elenca ingressi e uscite; `io_states()` ne legge gli stati e `set_output()` controlla un'uscita. Sono disponibili anche dischi, riavvio, registrazioni, impostazioni immagine, maschera privacy e PTZ.

### 3. Genera il suo rapporto

Il rapporto è tutto ciò che la libreria legge del dispositivo e ciò che ne ricava: i
suoi documenti, **anonimizzati** (niente account, indirizzo, numero di serie, MAC né i
nomi che gli hai dato), i domini che mostra e come la libreria copre ciascuno, i
comportamenti che usa e perché, e ciò che non ha riconosciuto. Da un terminale:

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

Le righe con `!` sono ciò che manca alla libreria per il tuo dispositivo: valori che
non riconosce, documenti che non è riuscita a leggere, o la mancanza di una regola per
il tuo modello e firmware. Nel tuo codice, `await hik.report()` restituisce lo
stesso rapporto (`report.to_json()`).

### 4. Invialo

Leggi prima il file: non dovrebbe contenere nulla di casa tua, e puoi togliere tutto
ciò che preferisci non condividere. Poi
[apri un rapporto del dispositivo](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml),
allegalo e racconta cosa funziona e cosa no. Un rapporto diventa una fixture dei test,
una regola per il tuo modello e firmware, e i servizi di cui ha bisogno il tuo
dispositivo: la libreria migliora allo stesso modo per ogni dispositivo.

### 5. Quando qualcosa va storto

Il log di debug della libreria è breve e dice ciò che conta, una volta sola:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

- come è stato riconosciuto il dispositivo: il suo modello e firmware, i domini che
  mostra e come è coperto ciascuno, i comportamenti che non sono quelli predefiniti e
  la regola che li ha impostati;
- i suoi flussi, quando vengono letti la prima volta e quando cambiano;
- ogni richiesta che fallisce, la prima volta, e quando torna a rispondere; nessuna
  riga per le richieste che funzionano.

Allega quel log alla issue insieme al rapporto. In Home Assistant, usa **Abilita la
registrazione di debug** dell'integrazione: il log della libreria è incluso.

## Per approfondire

La libreria ha tre livelli: `connect()` e `Hikvision` rispondono alle domande comuni di un'integrazione; `Device` e i suoi servizi offrono capacità tipizzate per dominio; `IsapiLink` e i parser danno accesso completo a ogni documento ISAPI. Scendi di un livello quando serve più controllo. Ogni livello superiore usa solo quello immediatamente inferiore.

Modelli e versioni firmware possono comportarsi diversamente. `Behaviours` descrive queste differenze e `KNOWN_RULES` applica le regole osservate per ciascun dispositivo. Passa regole personalizzate a `connect(..., rules=...)`; `overrides=BehaviourPatch(...)` prevale su tutte. Il codice consulta il comportamento risolto, non direttamente il modello.

`hik.door_station` espone porte, ingressi, uscite, impostazioni e altoparlante. `CallServer` riceve le chiamate SIP affinché l'applicazione possa rispondere, rifiutare o riagganciare. Durante la chiamata, `call.push(frame)` invia audio G.711 e `CallServer(on_audio=...)` riceve l'audio del videocitofono. Servono pacchetti RTP da 40 ms e G.711 come unico codec SIP. Consulta le decisioni sulle [chiamate ibride](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md), sull'[audio del citofono via SIP](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md) e i [risultati misurati](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md).

La libreria copre identità e funzionalità del dispositivo, telecamere e stream, eventi, rilevazioni e I/O, registrazioni, impostazioni immagine, PTZ, videoregistratori e chiamate SIP dei videocitofoni. È incluso anche il video live: l'RTSP viene letto con PyAV e consegnato in blocchi pronti per WebCodecs nel browser (`camera.live()`, `LiveHub`; vedi il [README in inglese](https://github.com/webysther/aio-hikvision/blob/main/README.md#live-video)). Guide alla migrazione: [pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md), [hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md) e [progetti intercom](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md).

Sviluppo: `uv sync`, `uv run pytest --cov`, `uv run mypy`, `uv run ruff check .` e `uv run ruff format --check .`. I test usano dispositivi simulati in `tests/fakes` e non contattano mai dispositivi reali.

Licenza MIT, tranne le parti derivate da [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge), che mantengono la [Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE): livello ISAPI, autenticazione digest e relativi test e dispositivi simulati. Hikvision è un marchio del rispettivo proprietario; questo progetto non è affiliato. Per altri dettagli, consulta il [README in inglese](https://github.com/webysther/aio-hikvision/blob/main/README.md).
