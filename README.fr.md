<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · **Français** · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/pypi/l/aiohikvision)](https://github.com/webysther/aio-hikvision/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

Bibliothèque asyncio pour les appareils Hikvision : caméras, enregistreurs et portiers
vidéo via ISAPI, et les appels SIP des portiers vidéo. Elle est entièrement typée, ne
dépend pas de Home Assistant et n'installe que les parties que vous utilisez. Elle vise
à être la seule bibliothèque dont les projets Hikvision de Home Assistant ont besoin ;
sa première utilisatrice est
[Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station).

Chaque appareil qu'elle a rencontré fonctionne parce que quelqu'un a envoyé son
rapport. Le vôtre peut être le suivant : les étapes ci-dessous prennent cinq minutes.

## Votre appareil, étape par étape

### 1. Installer

```sh
pip install "aiohikvision[isapi]"
```

Python 3.13 ou plus récent. Chaque partie de la bibliothèque est un extra, et
l'installation par défaut n'a aucune dépendance :

| Extra | Installe | Pour |
|---|---|---|
| (aucun) | rien | les modèles, ce qui distingue les appareils (`behaviours`), les erreurs |
| `isapi` | aiohttp, yarl, defusedxml | `HikvisionClient`, `Device`, `DoorStation` : l'API HTTP des appareils |
| `rtp` | audioop-lts | RTP et G.711 : le son des appels, dans les deux sens |
| `rtsp` | av (PyAV) | la vidéo en direct (`camera.live()`, `LiveHub`) ; la vidéo d'un appel, lue avec PyAV (`VideoSource.PYAV`) |
| `sip` | `[rtp]`, aiosipua | les appels SIP des portiers vidéo |
| `crypto` | `[isapi]`, cryptography | les flux de programme chiffrés des enregistrements |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | la vidéo d'un appel, reçue avec aiortc (`VideoSource.AIORTC` ; `VideoSource.PYAV` n'a besoin que de PyAV) ; le lecteur RTP d'aiortc (`RtpParser.AIORTC`) |
| `all` | tout | |

Une partie utilisée sans son extra lève `MissingExtra`, qui indique quoi installer.

### 2. Faire connaissance avec votre appareil

`aiohikvision.connect(...)` lit, une seule fois et uniquement en GET, qui
est l'appareil, ce qu'il sait faire et comment il se comporte. Rien ne change sur
l'appareil.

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

Sur un portier vidéo DS-KD8003, il affiche :

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915 · door_station
Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102> rtsp://192.0.2.10:554/Streaming/Channels/101
```

Donnez-lui la session `aiohttp` de votre application avec `aiohikvision.connect(..., session=session)`.
`hik.camera` liste ses flux (`camera.streams`), prend une photo
(`snapshot()`) et donne l'adresse RTSP de chacun (`stream_url()`).

## Événements et commandes

`hik.events` indique les événements signalés par l'appareil et suit leur état. Un événement qui n'est plus envoyé est désactivé après cinq secondes ; sur un appareil sans événements, `hik.events` vaut `None`. Les caméras permettent de consulter et de commuter les détections avec `detections()` et `switch()`. `hik.ports` énumère les entrées et sorties ; `io_states()` lit leur état et `set_output()` commande une sortie. Les disques, le redémarrage, les enregistrements, les réglages d'image, le masque de confidentialité et PTZ sont également disponibles.

### 3. Générer son rapport

Le rapport, c'est tout ce que la bibliothèque lit de l'appareil et ce qu'elle en
déduit : ses documents, **anonymisés** (ni compte, ni adresse, ni numéro de série, ni
MAC, ni les noms que vous lui avez donnés), les domaines qu'il présente et la façon
dont la bibliothèque couvre chacun, les comportements qu'elle utilise et pourquoi, et
ce qu'elle n'a pas reconnu. Depuis un terminal :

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

Les lignes avec `!` indiquent ce qui manque à la bibliothèque pour votre appareil : des
valeurs qu'elle ne reconnaît pas, des documents en échec, ou l'absence de règle pour
votre modèle et votre firmware. Dans votre propre code, `await hik.report()` renvoie
le même rapport (`report.to_json()`).

### 4. L'envoyer

Lisez d'abord le fichier : il ne devrait rien contenir de votre domicile, et vous
pouvez retirer tout ce que vous préférez ne pas partager. Ensuite,
[ouvrez un rapport d'appareil](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml),
joignez-y le fichier et dites ce qui fonctionne et ce qui ne fonctionne pas. Un rapport
devient une fixture des tests, une règle pour votre modèle et votre firmware, et les
services dont votre appareil a besoin : la bibliothèque s'améliore de la même façon
pour tous les appareils.

### 5. Quand quelque chose ne va pas

Le journal de débogage de la bibliothèque est court et dit ce qui compte, une seule
fois :

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

- comment l'appareil a été reconnu : son modèle et son firmware, les domaines qu'il
  présente et la façon dont chacun est couvert, les comportements qui ne sont pas ceux
  par défaut et la règle qui les a fixés ;
- ses flux, quand ils sont lus pour la première fois et quand ils changent ;
- chaque requête qui échoue, la première fois, puis quand elle répond de nouveau ;
  aucune ligne pour les requêtes qui fonctionnent.

Joignez ce journal à l'issue, avec le rapport. Dans Home Assistant, choisissez
**Activer la journalisation de débogage** dans l'intégration : le journal de la
bibliothèque est inclus.

## Pour aller plus loin

La bibliothèque comporte trois niveaux : `connect()` et `Hikvision` répondent aux questions courantes d'une intégration ; `Device` et ses services offrent des capacités typées par domaine ; `IsapiLink` et les analyseurs donnent accès à chaque document ISAPI complet. Descendez d'un niveau lorsque le précédent ne fournit pas assez de contrôle. Chaque niveau supérieur utilise uniquement le niveau inférieur immédiat.

Les modèles et les versions de firmware peuvent se comporter différemment. `Behaviours` décrit ces différences et `KNOWN_RULES` applique les règles observées pour chaque appareil. Vous pouvez transmettre vos règles à `connect(..., rules=...)` ; `overrides=BehaviourPatch(...)` l'emporte sur toutes les règles. Le code consulte le comportement résolu, et non le modèle directement.

`hik.door_station` expose les portes, entrées, sorties, réglages et le haut-parleur. `CallServer` reçoit les appels SIP afin que l'application puisse répondre, refuser ou raccrocher. Pendant l'appel, `call.push(frame)` envoie l'audio G.711 et `CallServer(on_audio=...)` reçoit le son du portier. Il faut des paquets RTP de 40 ms et G.711 comme seul codec SIP. Consultez les décisions sur les [appels hybrides](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md), le [son du portier par SIP](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md) et les [résultats mesurés](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md).

La bibliothèque couvre l'identité et les capacités des appareils, les caméras et flux, les événements, les détections et les E/S, les enregistrements, les réglages d'image, PTZ, les enregistreurs et les appels SIP des portiers vidéo. La vidéo en direct est également incluse : le RTSP est lu avec PyAV et transmis en fragments prêts pour WebCodecs dans le navigateur (`camera.live()`, `LiveHub` ; voir le [README en anglais](https://github.com/webysther/aio-hikvision/blob/main/README.md#live-video)). Guides de migration : [pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md), [hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md) et [projets d'interphone](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md).

Développement : `uv sync`, `uv run pytest --cov`, `uv run mypy`, `uv run ruff check .` et `uv run ruff format --check .`. Les tests utilisent les appareils simulés de `tests/fakes` et ne contactent jamais d'appareil réel.

Licence MIT, sauf les parties dérivées de [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge), qui conservent la [Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE) : la couche ISAPI, l'authentification digest, ainsi que leurs tests et simulations. Hikvision est une marque de son propriétaire ; ce projet n'y est pas affilié. Pour plus de détails, consultez le [README en anglais](https://github.com/webysther/aio-hikvision/blob/main/README.md).
