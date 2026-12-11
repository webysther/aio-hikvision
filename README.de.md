<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · **Deutsch** · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/pypi/l/aiohikvision)](https://github.com/webysther/aio-hikvision/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

Asyncio-Bibliothek für Hikvision-Geräte: Kameras, Rekorder und Türstationen über ISAPI
sowie die SIP-Anrufe von Video-Türstationen. Sie ist vollständig typisiert, hängt
nicht von Home Assistant ab und installiert nur die Teile, die du nutzt. Sie will die
eine Bibliothek sein, die die Hikvision-Projekte von Home Assistant brauchen; ihr
erster Nutzer ist
[Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station).

Jedes Gerät, dem sie bisher begegnet ist, funktioniert, weil jemand seinen Bericht
geschickt hat. Deins kann das nächste sein: Die Schritte unten dauern fünf Minuten.

## Dein Gerät, Schritt für Schritt

### 1. Installieren

```sh
pip install "aiohikvision[isapi]"
```

Python 3.13 oder neuer. Jeder Teil der Bibliothek ist ein Extra, und die
Standardinstallation hat keine Abhängigkeiten:

| Extra | Installiert | Wofür |
|---|---|---|
| (keins) | nichts | die Datenmodelle, wie sich Geräte unterscheiden (`behaviours`), die Fehlerklassen |
| `isapi` | aiohttp, yarl, defusedxml | `HikvisionClient`, `Device`, `DoorStation`: die HTTP-API der Geräte |
| `rtp` | audioop-lts | RTP und G.711: der Ton von Anrufen, in beide Richtungen |
| `rtsp` | av (PyAV) | Live-Video (`camera.live()`, `LiveHub`); das Video eines Anrufs, mit PyAV gelesen (`VideoSource.PYAV`) |
| `sip` | `[rtp]`, aiosipua | die SIP-Anrufe von Türstationen |
| `crypto` | `[isapi]`, cryptography | verschlüsselte Program Streams von Aufzeichnungen |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | das Video eines Anrufs, mit aiortc empfangen (`VideoSource.AIORTC`; `VideoSource.PYAV` braucht nur PyAV); der RTP-Parser von aiortc (`RtpParser.AIORTC`) |
| `all` | alles | |

Wird ein Teil ohne sein Extra verwendet, löst er `MissingExtra` aus, und die Meldung
sagt dir, was du installieren musst.

### 2. Lerne dein Gerät kennen

`aiohikvision.connect(...)` liest einmal und nur per GET, wer das Gerät
ist, was es kann und wie es sich verhält. Am Gerät ändert sich nichts.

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

Auf einer DS-KD8003-Türstation gibt das Skript aus:

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915 · door_station
Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102> rtsp://192.0.2.10:554/Streaming/Channels/101
```

Mit `aiohikvision.connect(..., session=session)` übergibst du die `aiohttp`-Session deiner Anwendung.
`hik.camera` listet die Streams des Geräts auf
(`camera.streams`), nimmt ein Bild auf (`snapshot()`) und liefert
die RTSP-Adresse jedes Streams (`stream_url()`).

## Ereignisse und Steuerung

`hik.events` zeigt die vom Gerät gemeldeten Ereignisse und verfolgt deren Zustand. Ereignisse, die nicht mehr gesendet werden, werden nach fünf Sekunden ausgeschaltet; bei Geräten ohne Ereignisse ist `hik.events` `None`. Kameras können Erkennungen mit `detections()` abfragen und mit `switch()` umschalten. `hik.ports` listet Eingänge und Ausgänge; `io_states()` liest deren Zustand und `set_output()` steuert einen Ausgang. Ebenfalls verfügbar sind Speicher, Neustart, Aufzeichnungen, Bildeinstellungen, Privatsphärenmaske und PTZ.

### 3. Erstelle seinen Bericht

Der Bericht enthält alles, was die Bibliothek vom Gerät liest, und was sie daraus
macht: seine Dokumente, **anonymisiert** (ohne Konto, Adresse, Seriennummer, MAC oder
von dir vergebene Namen), die Domänen, die es anbietet, und wie die Bibliothek jede
davon abdeckt, die Verhaltensweisen (behaviours), die sie verwendet, und warum, und
was sie nicht erkannt hat. Im Terminal:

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

Die Zeilen mit `!` zeigen, was der Bibliothek für dein Gerät fehlt: Werte, die sie
nicht erkennt, Dokumente, deren Abruf fehlgeschlagen ist, oder eine fehlende Regel für
dein Modell und deine Firmware. In deinem eigenen Code liefert `await hik.report()`
denselben Bericht (`report.to_json()`).

### 4. Schick ihn ab

Lies die Datei zuerst: Sie sollte nichts über dein Zuhause enthalten, und du kannst
alles entfernen, was du lieber nicht teilen möchtest. Dann
[eröffne einen Gerätebericht](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml),
hänge die Datei an und schreib, was funktioniert und was nicht. Aus einem Bericht
werden ein Test-Fixture, eine Regel für dein Modell und deine Firmware und die
Dienste, die dein Gerät braucht: So wird die Bibliothek für jedes Gerät auf dieselbe
Weise besser.

### 5. Wenn etwas schiefgeht

Das Debug-Log der Bibliothek ist kurz und sagt, was wichtig ist, und zwar nur einmal:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

- wie das Gerät erkannt wurde: sein Modell und seine Firmware, die Domänen, die es
  anbietet, und wie jede abgedeckt ist, die Verhaltensweisen, die von den
  Standardwerten abweichen, und die Regel, die sie festgelegt hat;
- seine Streams, wenn sie zum ersten Mal gelesen werden und wenn sie sich ändern;
- jede fehlschlagende Anfrage, beim ersten Mal und wenn das Gerät wieder antwortet;
  keine Zeile für Anfragen, die funktionieren.

Hänge dieses Log zusammen mit dem Bericht an das Issue an. Wähle in Home Assistant bei
der Integration **Debug-Protokoll aktivieren** (Enable debug logging): Das Log der
Bibliothek wird dann mit aufgezeichnet.

## Mehr erfahren

Die Bibliothek hat drei Ebenen: `connect()` und `Hikvision` beantworten die üblichen Fragen einer Integration; `Device` und seine Services bieten typisierte Funktionen pro Bereich; `IsapiLink` und die Parser ermöglichen den vollständigen Zugriff auf jedes ISAPI-Dokument. Wechsle eine Ebene nach unten, wenn du mehr Kontrolle brauchst. Jede höhere Ebene verwendet nur die jeweils darunterliegende.

Modelle und Firmwareversionen können sich unterschiedlich verhalten. `Behaviours` beschreibt diese Unterschiede, und `KNOWN_RULES` wendet die für Geräte ermittelten Regeln an. Eigene Regeln übergibst du mit `connect(..., rules=...)`; `overrides=BehaviourPatch(...)` hat Vorrang vor allen Regeln. Der Code fragt das aufgelöste Verhalten ab, nicht direkt das Modell.

`hik.door_station` bietet Türen, Eingänge, Ausgänge, Einstellungen und Lautsprecher. `CallServer` empfängt SIP-Anrufe, damit die Anwendung sie annehmen, ablehnen oder beenden kann. Während eines Anrufs sendet `call.push(frame)` G.711-Audio und `CallServer(on_audio=...)` empfängt den Ton der Türstation. Erforderlich sind RTP-Pakete mit 40 ms und G.711 als einziger SIP-Codec. Siehe die Entscheidungen zu [hybriden Anrufen](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md), [Türstationsaudio über SIP](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md) und die [Messergebnisse](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md).

Die Bibliothek unterstützt Geräteidentität und -funktionen, Kameras und Streams, Ereignisse, Erkennungen und Ein-/Ausgänge, Aufzeichnungen, Bildeinstellungen, PTZ, Rekorder und SIP-Anrufe von Türstationen. Auch Live-Video ist enthalten: RTSP wird mit PyAV gelesen und in Chunks weitergereicht, die WebCodecs im Browser direkt dekodiert (`camera.live()`, `LiveHub`; siehe das [englische README](https://github.com/webysther/aio-hikvision/blob/main/README.md#live-video)). Migrationsanleitungen: [pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md), [hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md) und [Intercom-Projekte](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md).

Entwicklung: `uv sync`, `uv run pytest --cov`, `uv run mypy`, `uv run ruff check .` und `uv run ruff format --check .`. Die Tests verwenden Gerätedoubles unter `tests/fakes` und greifen nie auf echte Geräte zu.

MIT-Lizenz, außer den von [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) abgeleiteten Teilen, die weiterhin der [Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE) unterliegen: ISAPI-Schicht, Digest-Authentifizierung sowie zugehörige Tests und Gerätedoubles. Hikvision ist eine Marke des jeweiligen Eigentümers; dieses Projekt ist nicht mit ihm verbunden. Weitere Details stehen im [englischen README](https://github.com/webysther/aio-hikvision/blob/main/README.md).
