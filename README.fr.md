<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · **Français** · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![tests: 4400+](https://img.shields.io/badge/tests-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#qualité)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

La bibliothèque pour Hikvision : tous les appareils et protocoles, sans compromis.

```sh
pip install "aiohikvision[all]"
```

| Construits dessus                                                                                    | Dans Home Assistant                                              |
| ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | Caméras, enregistreurs et portiers vidéo                         |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | Moniteur intérieur virtuel d'un portier vidéo                    |

Elle couvre aussi [toutes les fonctions de plus de 10 projets](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#pourquoi-un-autre-projet-).

## Sommaire

- [Ce qu'elle atteint](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#ce-quelle-atteint)
- [Premiers pas](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#premiers-pas)
  - [Une image et un flux](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#une-image-et-un-flux)
  - [Ce qu'elle prend en charge](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#ce-quelle-prend-en-charge)
  - [Ses événements](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#ses-événements)
  - [Ce qu'elle commute](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#ce-quelle-commute)
  - [Vidéo en direct](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#vidéo-en-direct)
- [Portiers vidéo](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#portiers-vidéo)
  - [Portes et haut-parleur](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#portes-et-haut-parleur)
  - [Ses appels, via SIP](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#ses-appels-via-sip)
- [Aidez-nous à prendre en charge votre appareil](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#aidez-nous-à-prendre-en-charge-votre-appareil)
- [Quand quelque chose ne marche pas](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#quand-quelque-chose-ne-marche-pas)
- [Aller plus loin](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#aller-plus-loin)
  - [Trois niveaux](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#trois-niveaux)
  - [Comment les appareils diffèrent](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#comment-les-appareils-diffèrent)
- [Tout ce qu'elle fait](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#tout-ce-quelle-fait)
  - [L'appareil : `hik`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#lappareil--hik)
  - [Une caméra : `hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#une-caméra--hikcamera)
  - [Événements : `hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#événements--hikevents)
  - [Un portier vidéo : `hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#un-portier-vidéo--hikdoor_station)
  - [Un moniteur intérieur : `hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#un-moniteur-intérieur--hikindoor_station)
  - [Une centrale d'alarme : `hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#une-centrale-dalarme--hikalarm_panel)
  - [Par le cloud : `[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#par-le-cloud--cloud)
  - [Appels via SIP : `[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#appels-via-sip--sip)
  - [Vidéo en direct : `[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#vidéo-en-direct--rtsp)
  - [Niveau 2 : `hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#niveau-2--hikdevice)
  - [Erreurs](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#erreurs)
- [Extras](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#extras)
  - [L'extra `cgi`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#lextra-cgi)
  - [L'extra `sdk`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#lextra-sdk)
  - [L'extra `cloud`](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#lextra-cloud)
- [Autres projets](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#autres-projets)
  - [Pourquoi un autre projet ?](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#pourquoi-un-autre-projet-)
  - [Migrer vers la bibliothèque](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#migrer-vers-la-bibliothèque)
- [Qualité](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#qualité)
- [Développement](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#développement)

## Ce qu'elle atteint

| Appareil | | Ce que vous obtenez |
|---|---|---|
| [Caméras](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | images, vidéo en direct, enregistrements, détections, PTZ ; comptage de personnes, visages, plaques, températures |
| [Enregistreurs](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | la même chose pour chaque caméra qu'il enregistre, ses disques et les caméras qu'il atteint |
| [Portiers vidéo](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | portes, appels, conversation, personnes, cartes et mots de passe, l'écran tactile, tout l'interphone vidéo |
| [Moniteurs intérieurs](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | sa scène, son alarme, ses relais et ses appels ; le faire sonner et afficher un avis sur son écran |
| [Contrôle d'accès](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | empreintes, visages, lecteurs de cartes, les plannings hebdomadaires des portes et des personnes |
| [Centrales d'alarme AX PRO](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | ses partitions et zones, armer, désarmer, exclure des zones |

Chaque type en détail, comment la bibliothèque le reconnaît, les rapports reçus et ce qui reste inconnu : [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>Appareils testés (82)</summary>

| Appareil | Modèle | Firmware | Testé |
|---|---|---|---|
| Caméras | DS-2CD1047G3H-LIU | V5.11.0 | Partiel |
| Caméras | DS-2CD1343G2-LIU | V5.8.10 | Partiel |
| Caméras | DS-2CD1643G2-LIZSU | V5.8.10 | Partiel |
| Caméras | DS-2CD20126G3-IUY | V5.8.3 | Oui |
| Caméras | DS-2CD2023G2-IU | V5.7.0 | Oui |
| Caméras | DS-2CD2046G2-IU | V5.7.17 | Partiel |
| Caméras | DS-2CD2132F-IS | V5.2.5 | Partiel |
| Caméras | DS-2CD2146G2-ISU | V5.7.17 | Partiel |
| Caméras | DS-2CD2187G3-LIS2UY | V5.8.40 | Oui |
| Caméras | DS-2CD2346G2-ISU/SL | V5.7.23 | Oui |
| Caméras | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | Partiel |
| Caméras | DS-2CD2347G3-LIY | V5.8.13 | Partiel |
| Caméras | DS-2CD2366G2-ISU/SL | V5.7.13 | Partiel |
| Caméras | DS-2CD2386G2-ISU/SL | V5.7.18 | Partiel |
| Caméras | DS-2CD2387G2P-LSU/SL | V5.7.20 | Oui |
| Caméras | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Oui |
| Caméras | DS-2CD2425FWD-IW | V5.5.5 | Partiel |
| Caméras | DS-2CD2443G0-IW | V5.6.5 | Partiel |
| Caméras | DS-2CD2532F-IWS | V5.2.0 | Partiel |
| Caméras | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Oui |
| Caméras | DS-2CD2T47G1-L | V5.6.820 | Partiel |
| Caméras | DS-2CD2T87G2-L | V5.7.23 | Oui |
| Caméras | DS-2CD4A26FWD-IZS/P | V5.4.7 | Partiel |
| Caméras | DS-I253M(C) | V5.7.3 | Oui |
| Caméras | DS-2DE3A400BW-DE | V5.8.0 | Partiel |
| Caméras | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | Oui |
| Caméras | DS-2SC3Q140MY-TE | V5.7.12 | Partiel |
| Caméras | DS-2SE4C425MWG-E/26 | V5.8.1 | Partiel |
| Caméras | PTZ-N4MP-P | V5.8.1 | Partiel |
| Caméras | DS-2TD1228-2/QA | V5.5.98 | Partiel |
| Enregistreurs | DS-7104HQHI-K1 | V3.5.37 | Oui |
| Enregistreurs | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | Partiel |
| Enregistreurs | DS-7108N-SN/P | V3.0.13 | Partiel |
| Enregistreurs | DS-7208HQHI-K1 | V4.20.000 | Partiel |
| Enregistreurs | DS-7208HQHI-K1/E | V4.30.210 | Partiel |
| Enregistreurs | DS-7608NI-E2/A | V3.4.92 | Partiel |
| Enregistreurs | DS-7608NI-I2 | V4.31.108 | Partiel |
| Enregistreurs | DS-7608NI-I2/8P | V4.50.015 | Partiel |
| Enregistreurs | DS-7608NI-K1/8P | V4.75.206 | Partiel |
| Enregistreurs | DS-7608NI-K2 | V4.32.115 | Partiel |
| Enregistreurs | DS-7608NI-Q2/8P | V4.75.200 | Partiel |
| Enregistreurs | DS-7608NXI-I2/8P/4S | V4.1.18 | Oui |
| Enregistreurs | DS-7608NXI-I2/8P/S | V5.04.066 | Oui |
| Enregistreurs | DS-7608NXI-K2/8P | V4.76.015 | Partiel |
| Enregistreurs | DS-7616NI-E2/16P | V3.4.96 | Partiel |
| Enregistreurs | DS-7616NI-K2 | V4.74.210 | Partiel |
| Enregistreurs | DS-7616NI-M2/16P | V4.61.430 | Partiel |
| Enregistreurs | DS-7616NI-Q2/16P | V4.30.097 | Partiel |
| Enregistreurs | DS-7616NXI-K2 | V4.76.005 | Partiel |
| Enregistreurs | DS-7616NXI-K2(D) | V4.84.100 | Partiel |
| Enregistreurs | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | Partiel |
| Enregistreurs | DS-7932N-Z4/X(B) | V4.84.000 | Partiel |
| Enregistreurs | ERI-K104-P4 | V3.4.100 | Partiel |
| Enregistreurs | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | Partiel |
| Enregistreurs | HWN-4108MH | V4.32.110 | Partiel |
| Enregistreurs | iDS-7204HUHI-M1/E | V4.75.011 | Partiel |
| Enregistreurs | iDS-7204HUHI-M1/FA/A | V4.26.120 | Partiel |
| Enregistreurs | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | Partiel |
| Enregistreurs | iDS-7208HUHI-M1/S | V4.26.131 | Partiel |
| Enregistreurs | N46PCK | V4.30.216 | Partiel |
| Enregistreurs | NVR-104MH-C/4P | V4.83.006 | Partiel |
| Portiers vidéo | DS-KD-TDM | V1.0.3 | Oui |
| Portiers vidéo | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | Oui |
| Portiers vidéo | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | Oui |
| Portiers vidéo | DS-KV6113-WPE1(C) | V2.2.65 | Oui |
| Portiers vidéo | DS-KV8213-WME1(C) | V2.2.77 | Partiel |
| Portiers vidéo | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | Partiel |
| Portiers vidéo | VDM10-VM-POE-2.0 | V3.7.1 | Partiel |
| Moniteurs intérieurs | DS-KH6320-WTE1 | V2.2.20 | Partiel |
| Moniteurs intérieurs | DS-KH8301-WT | V1.5.1 | Partiel |
| Centrales d'alarme AX PRO | DS-PHA20-P | V1.3.2 | Partiel |
| Centrales d'alarme AX PRO | DS-PWA32-HG | V1.0.8 | Partiel |
| Centrales d'alarme AX PRO | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Partiel |
| Centrales d'alarme AX PRO | DS-PWA48-M-WB | V1.2.51 | Partiel |
| Centrales d'alarme AX PRO | DS-PWA64-L-WE | V1.2.9 | Partiel |
| Centrales d'alarme AX PRO | DS-PWA96-M-WB/12V | V1.2.8 | Partiel |
| Centrales d'alarme AX PRO | DS-PWA96-M-WE | V1.2.9 | Partiel |
| Centrales d'alarme AX PRO | DS-PWA96-M2H-WE | V1.2.88 | Partiel |
| Contrôle d'accès | DS-K1T341AM | V3.2.30 | Partiel |
| Contrôle d'accès | DS-K1T341M | V3.2.30 | Partiel |
| Contrôle d'accès | DS-K1T342MFWX | V3.16.1 | Partiel |
| Contrôle d'accès | DS-K1T343MWX | V3.14.0 | Partiel |

D'où vient chacun : [Appareils testés](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| Chemin | Extra | Pour |
|---|---|---|
| HTTP et HTTPS (ISAPI) | `isapi` | tout sauf les appels et la vidéo en direct |
| HTTP, avec les chemins d'avant ISAPI (CGI) | `cgi` | les anciennes caméras sans ISAPI : leur vidéo, leur image, leur PTZ, leur détection de mouvement et leurs événements |
| RTSP | `rtsp` | la vidéo en direct pour les navigateurs |
| SIP et RTP | `sip` | les appels des portiers vidéo |
| Port 8000, celui du SDK de Hikvision, sans le SDK | `sdk` | les appareils qu'ISAPI n'atteint pas par HTTP, faire sonner et avis |
| Le cloud de Hikvision, avec le compte de l'application Hik-Connect | `cloud` | les appareils hors de votre réseau |

Elle ne parle ni ONVIF, ni ISUP (EHome), ni [PSIA](#lextra-cgi), et ne cherche pas les appareils du réseau (SADP). Une partie n'a jamais été essayée sur un vrai appareil : [aidez-nous à couvrir le vôtre](#aidez-nous-à-prendre-en-charge-votre-appareil).

## Premiers pas

Connectez-vous, et demandez à l'appareil ce qu'il est :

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

`connect` lit l'appareil une seule fois, en GET uniquement : rien ne change sur lui. Tout ce
qui suit part de `hik` ; chaque fonction est listée dans
[Tout ce qu'elle fait](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#tout-ce-quelle-fait).

### Une image et un flux

<details>
<summary>Exemple</summary>

Chaque caméra de l'appareil prend une image et donne son adresse RTSP :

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

Les deux prennent le flux principal ; `camera.snapshot(StreamKind.SUB)` prend le flux
secondaire, une image plus petite. Une caméra ou un portier vidéo a une seule caméra, `hik.camera` ;
un enregistreur en a une par canal, `hik.cameras`. `await hik.channels()` dit d'où vient
chacune : la caméra qu'un enregistreur atteint (`channel.name`, et `channel.online` à présent),
ou celle de l'appareil lui-même (`channel.local`).

</details>

### Ce qu'elle prend en charge

<details>
<summary>Exemple</summary>

`hik.kind` dit ce qu'est l'appareil, et `hik.supports` ce qu'il sait faire :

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

`None` dans `Supports` signifie que l'appareil ne l'a pas dit.

</details>

### Ses événements

<details>
<summary>Exemple</summary>

`hik.events` dit quels événements l'appareil notifie, et les suit quand ils s'activent et
se désactivent :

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

Un événement que l'appareil cesse de publier se désactive après 5 secondes : beaucoup ne disent
jamais quand ils se terminent. Une intégration exécute `hik.events.run()` comme une tâche à part
et abonne chaque entité, `hik.events.subscribe(entity.update, source)`, qui lit ensuite
`hik.events.state(source)`. Un appareil sans événements a `hik.events` à None.

Le flux d'alertes ne sert qu'un client à la fois sur certains appareils (un portier vidéo dont
un enregistreur tient le flux refuse les autres). Un tel appareil peut aussi publier ses événements vers un hôte
de notification : `hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))` pointe
l'un de ses emplacements vers un serveur et le relit, et le serveur transmet chaque publication à
`hik.events.push(body, content_type)`, qui change les mêmes états et prévient les mêmes
abonnés, avec ou sans le flux.

</details>

### Ce qu'elle commute

<details>
<summary>Exemple</summary>

Une caméra dit quelles détections elle exécute, et les commute ; l'appareil liste ses entrées
d'alarme et ses sorties relais :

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

`await hik.io_states()` dit quelles entrées sont en alarme et quelles sorties actives,
`await hik.disks()` sur quoi l'appareil enregistre, et `await hik.reboot()` le redémarre.
Une caméra a aussi ses enregistrements (`recorded_days()`, `recordings(start, end)`,
`download()`), les réglages de son image tels que ses capacités les décrivent
(`image()`, `set_image()`), son masque de confidentialité, et le PTZ (`presets()`, `goto()`, `move()`,
`stop()`, et `step()` pour le pousser d'un cran).

</details>

### Vidéo en direct

<details>
<summary>Exemple</summary>

`camera.live()` lit un flux en RTSP (avec [PyAV](https://pyav.basswood-io.com/), le
FFmpeg que Home Assistant fournit déjà) et le transmet, non décodé, comme les décodeurs
[WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) d'un navigateur le prennent :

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

Passez-les au navigateur au fur et à mesure : un `DecoderConfig` devient `decoder.configure({codec})`,
et chaque `VideoChunk` un `EncodedVideoChunk` (`type` image clé ou delta, `timestamp` en
microsecondes, `data` en Annex B). Tout codec qu'une caméra propose et qu'un navigateur décode est lu :
H.264, H.265 (là où le navigateur le décode : demandez à `VideoDecoder.isConfigSupported`), et MJPEG,
dont les chunks sont des images JPEG (codec `jpeg`). `live(audio=True)` ajoute le son : un
`AudioConfig`, puis des `AudioChunk` pour un `AudioDecoder` (G.711, AAC ou Opus).

Les spectateurs d'un flux partagent une session RTSP, qui prend fin 10 secondes après le départ du
dernier : un appareil n'en sert que quelques-unes. Un nouveau spectateur démarre aussitôt, à partir de la dernière image
clé.
`python -m aiohikvision live <address>` lit un flux pendant 10 secondes depuis un terminal, et
dit comment il est arrivé : son codec, le temps qu'a pris la première image, les images par seconde.

</details>

## Portiers vidéo

### Portes et haut-parleur

Un portier vidéo a `hik.door_station` : il ouvre les portes, dit ce que le portier
possède, et joue du son par son haut-parleur hors appel :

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

`await door.read_overview()` lit ce que montre la page d'accueil de sa page web : ses personnes,
cartes, empreintes et entrées du journal d'accès, chacune en `Capacity(used, total)` ; si son réseau
filaire est connecté et s'il est en ligne sur Hik-Connect ; et les portiers vidéo et moniteurs
intérieurs qui lui sont liés, `LinkedDevices(online, offline)`. Ce à quoi il ne répond pas vaut None.

`door.people` contient les personnes qu'il laisse entrer et leurs cartes : lisez-les, ajoutez ou modifiez une personne
(ses portes, et quand elle peut les ouvrir), donnez ou retirez une carte. Les noms, numéros de carte et
mots de passe sont des données personnelles : la bibliothèque ne les journalise jamais, et ne rend aucun mot de passe.
`set_door_password()` définit l'un de ses 16 mots de passe de porte publics, qui ouvrent une serrure depuis son
clavier ; un mot de passe déjà défini est d'abord supprimé avec `remove_door_passwords()`, que le portier
n'accepte qu'avec le mot de passe du compte, comme le demande sa page web.

### Ses appels, via SIP

Un portier vidéo appelle via SIP (`pip install "aiohikvision[sip]"`) : la bibliothèque est le
serveur de sa ligne VoIP et répond à ses appels, les refuse ou les raccroche
([pourquoi SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)) :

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

Pendant un appel décroché, `call.push(frame)` envoie votre microphone au portier (G.711,
dans les paquets de son profil), et `CallServer(on_audio=...)` transmet le son du portier
([pourquoi](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
`rtp_parser` choisit ce qui lit son RTP : `RtpParser.STDLIB` (par défaut, la bibliothèque
standard) ou `RtpParser.AIORTC` (le parseur d'aiortc, avec l'extra `video`). Leurs valeurs sont des
chaînes, une application peut donc proposer le choix comme option.
Pour recevoir l'image H.264 du portier par cet appel plutôt que par RTSP, définissez
`video=VideoAnswer.RECEIVE` (chaque appel) ou répondez avec `answer(call_id,
video=VideoAnswer.RECEIVE)` (cet appel), et choisissez ce qui la reçoit :
`video_source=VideoSource.AIORTC` (par défaut, l'extra `video`) ou `VideoSource.PYAV`
(PyAV seul, l'extra `rtsp`). Lisez-la avec `async with call.watch() as view`, comme spectateur d'un
`LiveHub` (`DecoderConfig`, puis des `VideoChunk` à partir de la dernière image clé, jusqu'à la fin de
l'appel), ou prenez chaque élément avec `on_video(call, item)`. Une vidéo qui ne peut pas démarrer laisse
l'appel décroché sans elle (`call.receives_video`).

`CallServer(rtp_ports=range(40000, 40100))` garde les appels sur ces ports UDP, pour un conteneur
sans le réseau de l'hôte. `Registrar(passwords={"100": "…"})` demande au portier vidéo le mot de passe
de sa ligne. Et `CallHistory` garde les appels des derniers jours dans un fichier :

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # le plus récent en premier ; ceux de plus de 30 jours sont effacés
    print(past.started_at, past.caller, past.outcome)  # répondu, refusé ou manqué
```

Pour qu'une page entende le portier et lui parle par WebRTC, `BrowserSound` (l'extra `webrtc`) répond à
son offre. Le son reste le G.711 du portier ; aucun serveur hors de votre réseau n'est interrogé :

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # le SDP du RTCPeerConnection de la page, et ce qui lui est renvoyé
browser.play(sound)  # chaque morceau de on_audio
```

À l'inverse, le serveur d'appels peut être un poste d'un autre serveur SIP, dont les appels sonnent alors
de la même façon. Le portier vidéo reste tel quel, et un moniteur intérieur Hikvision continue de sonner aussi :

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # poste 5 d'un moniteur intérieur
extension = calls.register(ExtensionAccount(server, "200", password))  # d'Asterisk, FreePBX, VoIP Stack
```

`extension.state` dit si le serveur l'a accepté. Les moniteurs intérieurs demandent d'y ajouter d'abord
le poste ; cela a été testé avec une doublure, pas encore sur un vrai.

`scripts/door_server.py` exécute la bibliothèque comme serveur d'un vrai portier vidéo, depuis
un terminal. Ce que fait le portier vidéo, mesuré, est dans
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured) :
pointez sa ligne VoIP vers votre serveur, et réglez son audio SIP sur G.711 uniquement.

## Aidez-nous à prendre en charge votre appareil

Faites le rapport de votre appareil, et envoyez-le-nous :

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

Il demande le mot de passe, affiche ce que la bibliothèque comprend de l'appareil, et écrit un
fichier. Le fichier contient les réponses de l'appareil, **anonymisées** (ni compte, ni adresse, ni numéro de série
ni noms), et les lignes marquées `!` sont ce qui manque à la bibliothèque pour lui. Lisez-le,
puis [ouvrez un rapport d'appareil](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
et joignez-le : il devient un test, et la prise en charge de votre modèle.

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
dit ce que l'on sait de chaque type d'appareil et ce qu'est devenu chaque rapport.

Pour le journal de débogage, activez le logger `aiohikvision` :

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

Il dit une fois comment l'appareil a été reconnu, ses flux, et chaque requête qui échoue,
et rien pour les requêtes qui fonctionnent.

## Quand quelque chose ne marche pas

Hikvision fabrique bien plus d'appareils que nous n'en avons. Une partie de ce qu'aiohikvision
écrit suit la documentation de Hikvision sans avoir été essayée sur un vrai appareil : le journal le
dit à la première utilisation. Le reste n'est pas encore écrit et lève `NotImplementedYet`, qui dit
ce qui manque. Vous pouvez changer cela, en commençant par le plus simple :

- **[Envoyez le rapport de votre appareil](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#aidez-nous-à-prendre-en-charge-votre-appareil).** Ses lignes marquées `+` sont ce que votre
  appareil offre et qu'aiohikvision ne sait pas encore faire : dites lesquelles il vous faut.
- **Dites-nous si cela a marché** quand le journal signale que quelque chose n'a jamais été essayé :
  c'est l'affaire d'une minute, et l'avis disparaît pour tout le monde.
- **Essayez une bêta.** Nous l'écrivons, vous nous dites si elle a marché.
- **Prêtez ou donnez un appareil**, même ancien ou avec une pièce cassée. Dites-le dans l'issue,
  sans votre adresse : nous convenons en privé de la façon de l'envoyer.

## Aller plus loin

### Trois niveaux

La bibliothèque est construite en trois niveaux, comme les constructs du
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). Chaque niveau est fait de
celui du dessous, répond à plus avec moins de code, et est moins flexible ; quand l'un ne
suffit pas, descendez :

| Niveau | Quoi | Pour descendre |
|---|---|---|
| 3 | `aiohikvision.connect()` → `Hikvision`, `Camera`, `Supports` : les questions que pose une intégration | `hik.device` |
| 2 | `Device` : identité, capacités, les règles de chaque modèle et firmware, un service par domaine (`device.streaming`) | `device.link` |
| 1 | `IsapiLink` et les parseurs : un document ISAPI à la fois, en entier | |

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

### Comment les appareils diffèrent

Les appareils diffèrent par le modèle, et par le firmware d'un même modèle : un DS-KD8003 joue le son
d'un appel lentement sauf si chaque paquet RTP porte 40 ms. Chaque différence est un comportement,
fixé par des règles de modèle et de firmware (`KNOWN_RULES`, chacune avec l'endroit où elle a été vue).

![Ce que fait la plupart des appareils Hikvision, en lignes, et où chaque firmware les rompt : 7 appareils, tous différents, dont trois avec la même V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.fr.svg)

Où chacune a été vue, sans appareil ni extra : cette bibliothèque a mesuré un des
appareils, et d'autres projets ont signalé les autres :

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

Pour un appareil que la bibliothèque ne connaît pas encore, donnez vos propres règles :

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

`overrides=BehaviourPatch(...)` l'emporte sur toutes les règles.

## Tout ce qu'elle fait

Chaque fonction, selon ce à quoi elle appartient. Celles marquées *write* modifient l'appareil, et
relisent ce qu'elles ont écrit.

### L'appareil : `hik`

<details>
<summary>Fonctions</summary>

| | Ce qu'elle fait |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | Se connecte et lit l'appareil une fois, en GET uniquement ; quitter le bloc le ferme. Options : `session=` (une session aiohttp), `port=`, `https=`, `ssl_context=`, `trusted=`, `session_login=`, `allow_basic_over_http=`, `rtsp_port=`, `rules=`, `overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | Qui il est ; `id` est stable, pour les identifiants uniques |
| `hik.kind` | `Kind.CAMERA`, `RECORDER`, `DOOR_STATION`, `INDOOR_STATION` ou `OTHER` |
| `hik.supports` | Ce qu'il sait faire : snapshot, streaming, events, smart, PTZ, two-way audio, intercom, doors, holidays, inputs, outputs (None là où il ne le dit pas) |
| `hik.cameras`, `hik.camera` | Ses caméras, une par canal ; `camera` est la première |
| `await hik.channels()` | D'où vient chaque caméra : celle d'un enregistreur (`name`, `online` à présent) ou la sienne (`local`) |
| `hik.events` | Ses événements (ci-dessous) ; None quand il n'en a pas |
| `hik.ports` | Ses entrées d'alarme et sorties relais, y compris celles des caméras d'un enregistreur |
| `await hik.io_states()` | Si chaque entrée est en alarme et chaque sortie active |
| `await hik.set_output(port, on=)` | Active ou désactive une sortie relais (*write*) |
| `await hik.disks()` | Les disques ou le NAS sur lesquels il enregistre : état, capacité, espace libre |
| `await hik.reboot()` | Le redémarre (*write*) : injoignable une minute ou deux |
| `hik.door_station` | Ses portes, réglages et haut-parleur (ci-dessous), quand c'est un portier vidéo |
| `hik.indoor_station` | Sa scène, son alarme, ses relais et ses appels (ci-dessous), quand c'est un moniteur intérieur |
| `hik.alarm_panel` | Ses partitions et zones (ci-dessous), quand c'est une centrale d'alarme AX PRO |
| `await hik.report()` | Ce qu'il est et ce qu'il répond, anonymisé, pour un rapport d'appareil |
| `await hik.check()` | Demande qui il est : lève l'erreur d'un appareil éteint ou qui refuse le compte |
| `hik.device` | Niveau 2 (ci-dessous) |

</details>

### Une caméra : `hik.camera`

<details>
<summary>Fonctions</summary>

| | Ce qu'elle fait |
|---|---|
| `await camera.snapshot(stream)` | Un JPEG à l'instant, du flux principal sauf `StreamKind.SUB` ou un identifiant de flux |
| `await camera.stream_url(stream, credentials=)` | Son adresse RTSP, sur le port que l'appareil indique ; `credentials=False` pour la journaliser |
| `camera.main`, `camera.sub` | Ses flux, quand l'appareil les liste |
| `camera.live(stream, audio=)` | Un spectateur du flux en direct pour WebCodecs (`[rtsp]`), partagé avec les autres spectateurs |
| `await camera.detections()` | Chaque détection qu'elle exécute (`Detection.MOTION`, `LINE_CROSSING`, `INTRUSION`, `FACE`, `PIR`…), et si elle est active |
| `await camera.switch(detection, on=)` | Active ou désactive une détection, en gardant ses réglages (*write*) |
| `await camera.recorded_days(year, month)` | Les jours d'un mois qui ont des enregistrements |
| `await camera.recordings(start, end)` | Les enregistrements qui recouvrent une période, du plus ancien au plus récent |
| `camera.download(recording)` | Un fichier enregistré, un morceau à la fois (`async for`) |
| `await camera.image()` | Chaque réglage de son image, avec sa plage ou ses choix et sa valeur |
| `await camera.set_image(setting, value)` | Change un réglage de l'image (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | Si son masque de confidentialité est actif ; l'active ou le désactive (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | Les textes qu'elle écrit sur son image ; en change un, en n'écrivant que ce qui change (*write*) |
| `await camera.presets()`, `goto(preset)` | Ses préréglages PTZ ; tourne vers l'un d'eux |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | Se déplace jusqu'à `stop()`, chaque vitesse de -100 à 100 |
| `await camera.step(direction)` | La pousse d'un cran : `pan_left`, `tilt_up`, `zoom_in`… |

</details>

### Événements : `hik.events`

<details>
<summary>Fonctions</summary>

| | Ce qu'elle fait |
|---|---|
| `events.sources` | Les événements qu'il notifie : `EventSource(type, channel)`, et `source.kind` (`motion` pour `vmd`) |
| `async for source, state in events.watch()` | Chaque événement qui s'active ou se désactive, en exécutant le flux d'alertes entre-temps |
| `await events.run()` | Garde le flux d'alertes ouvert jusqu'à l'annulation, pour les abonnés |
| `events.subscribe(callback, source)` | Rappelle quand une source (n'importe laquelle, si None) change ; renvoie le désabonnement |
| `events.state(source)` | Où il en est : `active`, `changed`, `count` ; un événement qu'il cesse de publier se désactive après 5 s |
| `events.push(body, content_type)` | Prend une notification que l'appareil a publiée vers un hôte de notification, comme le ferait le flux |

</details>

### Un portier vidéo : `hik.door_station`

<details>
<summary>Fonctions</summary>

| | Ce qu'il fait |
|---|---|
| `door.info` | Ce qu'il a : `doors`, `locks`, `door_name(door)`, `inputs`, `outputs`, `call_buttons`, `sub_modules`, `talk` |
| `await door.open_door(door)` | Ouvre une porte : impulsion sur sa serrure (*write*) ; `NotALock` quand sa sortie n'en commande aucune |
| `await door.hold_door_open(door, held=)` | Maintient une porte ouverte, ou la remet à la normale (*write*) |
| `await door.read_door_modes()` | Si chaque porte suit sa serrure ou est maintenue |
| `await door.call_status()` | Au repos, en sonnerie ou en appel |
| `async for ring in door.rings()` | Chaque sonnerie à son début, puis répondue ou manquée, d'après le seul état de l'appel : pour un portier vidéo qui appelle un autre moniteur intérieur |
| `await door.talk(on_end, on_sound=)` | Ouvre son haut-parleur hors appel (audio bidirectionnel ISAPI) : `send()`, `play()`, `close()` ; avec `on_sound=`, donne ce que son micro entend pendant ce temps |
| `await door.read_settings()`, `read_setting_values(settings)` | Les réglages qu'il propose (volumes, durée d'ouverture et nom de la porte, image, message vocal, flux, écran…) et leurs valeurs |
| `await door.write_setting(setting, value)` | En change un (*write*) |
| `await door.read_inputs()`, `read_outputs()` | Ce que lisent ses entrées et ce que commandent ses sorties |
| `await door.read_access_events()` | Ce que dit son journal d'accès depuis la dernière lecture : comment les portes se sont ouvertes, ses alarmes |
| `await door.read_overview()` | L'accueil de sa page web : personnes, cartes, empreintes, entrées du journal (`Capacity`), réseau, appareils liés |
| `door.people` | Les personnes qu'il laisse entrer et leurs cartes : `persons()`, `person(no)`, `cards()`, `card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | Ajoute ou modifie une personne, en supprime une avec ses cartes (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | Les cartes d'une personne (*write*) |
| `await door.read_door_passwords()` | Lesquels de ses mots de passe de porte sont définis (jamais lesquels ils sont) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | Définit un mot de passe de porte public pas encore défini, en supprime (*write*) |
| `await door.read_caller()` | L'appareil de l'appel : bâtiment, unité, étage, zone, numéro, type |
| `await door.read_clock()` | L'heure qu'il garde |
| `await door.read_health()` | Son CPU, et combien de clients reçoivent un flux de lui |
| `await door.read_video_clients()` | Qui occupe ses sessions vidéo : l'adresse de chacune |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | Le serveur SIP auprès duquel sa ligne VoIP s'enregistre ; le pointe vers le vôtre (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | Si la ligne VoIP sonne en premier ; fait en sorte qu'elle le fasse (*write*) |
| `await door.read_p2p()` | Si ses lignes VoIP appellent en P2P au lieu de s'enregistrer |
| `door.voip` | Le compte de chaque ligne SIP, sur tout serveur ou PABX : `register(VoipAccount(server=…, number=…, password=…))`, `wait_registered()`, `lines()`, `limits()` ; les numéros qu'il appelle en P2P ; ses codecs (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | La tonalité qu'entend un visiteur pendant la sonnerie, et ce qu'elle peut être |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | Importe un WAV comme cette tonalité, ou la supprime (*write*) |
| `door.screen` | Son écran tactile : `pictures()`, `add_picture()`, `remove_picture()`, `program()`, `show()`, `text()`, `set_text()`, `limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | Le reste de l'interphone vidéo : sa place et ses liens, ses boutons d'appel, les numéros qu'il appelle, les ascenseurs |
| `async with door.alarms() as alarms` | Chaque alarme quand elle arrive, par le port 8000 seulement (`[sdk]`) |

</details>

### Un moniteur intérieur : `hik.indoor_station`

<details>
<summary>Fonctions</summary>

| | Ce qu'il fait |
|---|---|
| `indoor.info` | Ce qu'il a : ses scènes, relais et commandes d'appel |
| `await indoor.read_scene()`, `set_scene(scene)` | La scène du foyer (`Scene.HOME`, `OUT`…) ; la change (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | Si son alarme est armée ; l'arme ou la désarme (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | Ses relais ; en commute un (*write*) |
| `await indoor.call_status()` | Libre, en sonnerie ou en appel |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | Répond à son appel, le refuse ou le termine (*write*) |
| `await indoor.open_door(door)` | Ouvre une porte de son portier vidéo (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | Le fait sonner et dit ce que fait le foyer, par le port 8000 seulement (`[sdk]`, *write*) |
| `await indoor.notify(title, text, picture=)` | Affiche un avis sur son écran, par le port 8000 seulement (`[sdk]`, *write*) |

</details>

### Une centrale d'alarme : `hik.alarm_panel`

<details>
<summary>Fonctions</summary>

| | Ce qu'il fait |
|---|---|
| `await panel.status()` | Tout son état, périphériques et batteries compris |
| `await panel.partitions()` | Chaque partition : armée ou non, comment, et si elle est en alarme |
| `await panel.zones()` | Chaque zone : son détecteur, si elle est armée, exclue ou en alarme |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | Arme une partition, ou toutes, sans personne ou avec du monde à l'intérieur (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | La désarme ; efface ses alarmes (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | Exclut une zone de l'armement ; la surveille de nouveau (*write*) |

</details>

### Par le cloud : `[cloud]`

<details>
<summary>Fonctions</summary>

| | Ce qu'il fait |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | Un compte de l'application Hik-Connect ; `route=` choisit un autre chemin |
| `await account.devices()` | Ses appareils : nom, modèle, numéro de série, si chacun est en ligne |
| `async with aiohikvision.connect_cloud(account, device) as hik` | L'appareil, avec le même objet que `connect()` |
| `account.at(device)` | Ce que le cloud fait d'un appareil : `open_door()`, `snapshot()`, `live()`, `talk()`, `read_call()`, `answer_call()`, `reject_call()`, `hang_up()`, `cameras()`, `areas` |
| `async for message in account.messages()` | Les sonneries, les alarmes et les appareils déconnectés, quand cela arrive |

</details>

### Appels via SIP : `[sip]`

<details>
<summary>Fonctions</summary>

| | Ce qu'elle fait |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | Le port UDP, n'écoutant que les portiers vidéo qu'il connaît ; `on_dropped` reçoit l'adresse de tout autre datagramme (un portier derrière le NAT d'un routeur) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | Le serveur de la ligne VoIP du portier vidéo : sonne, et décroche, refuse et raccroche sur commande, sur les ports que vous indiquez (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | Écoute ; raccroche et refuse tout, puis s'arrête |
| `await calls.answer(call_id, video=)` | Décroche un appel en sonnerie (200 OK) |
| `await calls.reject(call_id, code)` | Le refuse ; avec 486 le portier affiche « occupé » |
| `await calls.hangup(call_id)` | Raccroche un appel décroché (BYE) |
| `calls.current(door)` | L'appel d'un portier vidéo qui n'est pas terminé |
| `calls.register(account, on_change=)` | En fait un poste d'un autre serveur SIP, moniteur intérieur compris : ses appels sonnent ici ; `unregister(extension)` le retire |
| `calls.send_digit(call_id, "#")` | Appuie sur une touche du téléphone pendant un appel décroché : `#` demande à un moniteur intérieur d'ouvrir la porte |
| `call.state`, `end_reason` | `CallState.RINGING`, `ANSWERED`, `ENDED` ; pourquoi il s'est terminé (`EndReason`) |
| `call.push(frame)` | Envoie une trame G.711 de 20 ms du microphone au portier (`[rtp]`) |
| `call.watch()` | Un spectateur de la vidéo du portier pendant l'appel, comme celui de `camera.live()` |
| `Registrar(passwords=)` | Accepte les REGISTER des portiers vidéo : `registration(host)` ; avec `passwords=`, demande à chaque ligne son mot de passe |
| `CallHistory(path, keep=, picture=)` | Les appels des derniers jours dans un fichier SQLite, avec une image de chacun : `calls()`, `picture(id)`, `remove(id)`, `clear()` ; son `take` est le `on_change` de `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | Le son du portier dans un navigateur par WebRTC, dans les deux sens : `answer(offer)`, `play(sound)`, `close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | Comment un portier vidéo veut son audio (paquets de 40 ms sur un DS-KD8003) |

</details>

### Vidéo en direct : `[rtsp]`

<details>
<summary>Fonctions</summary>

| | Ce qu'elle fait |
|---|---|
| `async with camera.live() as view` | Rejoint la session du flux ; `async for` donne `DecoderConfig`, puis des `VideoChunk` à partir de la dernière image clé |
| `live(audio=True)` | Ajoute `AudioConfig` et `AudioChunk` (G.711, AAC, Opus) |
| `hik.hub`, `LiveHub` | Les sessions d'un appareil, une session RTSP par flux, terminée 10 s après leur dernier spectateur |

</details>

### Niveau 2 : `hik.device`

<details>
<summary>Fonctions</summary>

| | Ce qu'il fait |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | Qui il est en détail ; ce qu'il dit savoir faire (`support(Domain.PTZ)`) ; comment il se comporte là où les appareils diffèrent |
| `device.system` | `clock()`, `holidays()`, `set_holiday()`, `protocols()`, `proxy_channels()`, `reboot()` |
| `device.streaming` | `streams()`, `snapshot(stream, width=, height=)`, `rtsp_url()`, `sessions()` |
| `device.events` | `sources()`, `alarm_servers()`, `set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()`, `states()`, `switch()`, `armed()`, `arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | Un service par domaine ; None là où l'appareil n'en a pas |
| `device.areas`, `schedules`, `overlays` | Où regardent les détections d'une caméra, la semaine où elles sont armées, et la date et le nom sur l'image |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | Ce qu'une caméra compte, reconnaît et mesure : personnes, files d'attente, visages, plaques (et barrières), températures |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | Ce qui est enregistré et quand, les caméras qu'un enregistreur atteint, le journal de l'appareil, son réseau et ses comptes |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | Les plannings hebdomadaires des portes et des personnes, empreintes et visages, lecteurs de cartes ; la configuration d'une centrale d'alarme |
| `device.link` | Niveau 1 : `read_xml()`, `read_json()`, `read_text()`, `read_bytes()`, `write_xml()`, `call()` |
| `device.report()`, `summary()` | Le rapport anonymisé ; comment il a été reconnu, pour un journal |

</details>

### Erreurs

<details>
<summary>Toutes les erreurs</summary>

Toute erreur est une `HikvisionError` :

| | Quand |
|---|---|
| `BadCredentials` | L'appareil a refusé le compte, après un nouveau défi |
| `LockedOut` | Il a verrouillé le compte ou notre adresse ; la bibliothèque s'arrête avant d'en arriver là |
| `Forbidden` | Le compte n'a pas un privilège |
| `Unreachable` | Pas de connexion, ou pas de réponse à temps |
| `SdkPortOnly` | Ne répond pas en HTTP, mais le port 8000 répond : connectez-vous avec `sdk=True`. C'est un `Unreachable` |
| `Unsupported` | Pas sur cet appareil ou ce firmware |
| `DeviceRejected` | Il a compris et refusé (valeur invalide, occupé) ; `VerifyMismatch` quand il relit une autre valeur, `PictureRefused` pour une image d'écran, `NoCall` quand il dit n'avoir aucun appel à prendre, refuser ou terminer |
| `InsecureAuth` | Il demande une authentification qui exposerait le mot de passe (Basic sur HTTP en clair) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | Pas un appareil ISAPI ; pas un portier vidéo ; une porte dont la sortie ne commande aucune serrure |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | Le flux n'a pas pu être ouvert ; le compte a été refusé ; plus de session vidéo disponible ; aucun codec qu'un navigateur décode |
| `MissingExtra` | Une partie utilisée sans son extra (aussi une `ImportError`) |
| `NotImplementedYet` | aiohikvision ne le fait pas encore ; rien n'a été envoyé |
| `CaptchaNeeded`, `VerificationCodeNeeded` | Le cloud demande un captcha (c'est un `BadCredentials`) ; le code de vérification d'un appareil chiffré manque ou est faux |

`CallError` (une commande pour un appel qui n'existe pas, ou pas dans cet état) et
`TalkError` (le haut-parleur n'a pas pu s'ouvrir) viennent des appels et du talk.

`python -m aiohikvision report <address>` et `live <address>` font de même depuis un terminal.

</details>

## Extras

Chaque partie est un extra ; l'installation par défaut n'a aucune dépendance, et une partie utilisée sans
son extra lève `MissingExtra`, qui indique quoi installer.

| Extra | Installe | Pour |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | les appareils via ISAPI : tout ce qui précède sauf les appels |
| `rtsp` | av (PyAV) | la vidéo en direct (`camera.live()`, `LiveHub`) ; la vidéo d'un appel lue avec PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | les appels des portiers vidéo |
| `rtp` | audioop-lts | RTP et G.711 : le son des appels |
| `crypto` | cryptography | les flux de programme chiffrés des enregistrements |
| `cgi` | `[isapi]` | les anciennes caméras qui ont le CGI de Hikvision et pas ISAPI ([à lire d'abord](#lextra-cgi)) |
| `sdk` | cryptography | ISAPI et captures par le port 8000, celui du SDK de Hikvision : uniquement pour ce qu'ISAPI en HTTP n'atteint pas ([à lire d'abord](#lextra-sdk)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | un appareil que votre réseau n'atteint pas, par le cloud de Hikvision, avec l'utilisateur et le mot de passe de l'application Hik-Connect ([à lire d'abord](#lextra-cloud)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | la vidéo d'un appel, reçue avec aiortc (`VideoSource.AIORTC` ; `VideoSource.PYAV` n'a besoin que de PyAV) ; le parseur RTP d'aiortc (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | le son d'un portier vidéo dans un navigateur, dans les deux sens, par WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | remplaçants d'hikvision et de hikconnect ([comment les utiliser](#migrer-vers-la-bibliothèque)) |
| `all` | tout | |

### L'extra `cgi`

> [!WARNING]
> - N'utilisez `cgi` que pour une caméra qui ne prend pas en charge ISAPI.
> - D'abord, mettez à jour le firmware de la caméra et vérifiez si elle prend désormais en charge
>   ISAPI.
> - Hikvision a [arrêté CGI dans ses caméras IP en juin
>   2022](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf) :
>   les nouveaux projets doivent utiliser ISAPI.
> - Une caméra aussi ancienne peut n'accepter que la connexion Basic, et en HTTP n'importe qui sur le
>   réseau peut lire le mot de passe. `connect()` la refuse, sauf avec `allow_basic_over_http=True`.

CGI est ce qu'était ISAPI avant d'avoir son préfixe : les mêmes ressources, sans `/ISAPI` devant. Il n'y
a rien à choisir : quand une caméra n'a pas ISAPI, `connect()` cherche son CGI et l'utilise, et
`hik.device.link.cgi` vaut alors `True`. Il n'a été testé qu'avec des appareils simulés :
[dites-nous](https://github.com/webysther/aio-hikvision/issues) s'il fonctionne sur votre caméra.

| Chemin CGI | Ce que vous obtenez |
|---|---|
| `/System` | qui est la caméra, son horloge, son journal et ses disques : `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | ses images et sa vidéo : `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | les réglages de l'image et ce qui est écrit dessus : `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | sa détection de mouvement et où elle regarde : `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | les événements au moment où ils se produisent, et quand chacun est armé : `hik.events`, `hik.device.schedules` |
| `/Record` | quand elle enregistre : `hik.device.recorder` |
| `/PTZCtrl` | la déplacer, et ses positions prédéfinies : `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | ses entrées et sorties d'alarme : `hik.ports`, `hik.set_output()` |
| `/Network` | son réseau : `hik.device.network` |

Il n'y a rien de plus : il manque ce qu'ISAPI a ajouté ensuite, comme les détections intelligentes et la
recherche des enregistrements. À part l'interrupteur de la détection de mouvement, modifier
une caméra ainsi n'a jamais été essayé sur une vraie : le journal le dit la première fois.

![De PSIA à ISAPI, en passant par le SDK et CGI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.fr.svg)

Pourquoi prendre en charge quelque chose d'aussi ancien ? Une caméra qui fonctionne encore ne devrait
pas devenir un déchet parce que son API a vieilli. C'est la raison que donne Home Assistant pour
commander des appareils par [infrarouge](https://www.home-assistant.io/blog/2026/04/01/release-20264/)
et par [radio](https://www.home-assistant.io/blog/2026/05/06/release-20265/) : prolonger la vie des
appareils existants et réduire les déchets électroniques.

> [!NOTE]
> PSIA, plus ancienne encore, n'est pas prise en charge : aucun des projets qu'aiohikvision suit ne
> l'utilise. Si votre caméra n'a rien de plus récent, [ouvrez une issue](https://github.com/webysther/aio-hikvision/issues)
> et demandez-la.

### L'extra `sdk`

> [!WARNING]
> - N'utilisez `sdk` que pour un appareil qui ne prend pas en charge ISAPI en HTTP, ou pour ce
>   qui n'existe que par le SDK (liste ci-dessous).
> - D'abord, mettez à jour le firmware de l'appareil et vérifiez s'il prend désormais en charge
>   ISAPI.
> - Hikvision publie encore son SDK, mais ne le recommande plus pour les nouveaux projets :
>   elle [recommande l'intégration par son
>   API](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

`connect(host, username, password, sdk=True)` envoie les mêmes requêtes ISAPI par le port
8000 : les lectures, les modifications et les captures fonctionnent comme en HTTP. Le firmware
doit avoir ISAPI, même s'il ne le propose pas en HTTP. Les événements et la voix passent par
les canaux propres au port ; les téléchargements et les fichiers ont besoin de HTTP. C'est
uniquement du Python, sans aucun fichier du SDK : le trafic du SDK a été lu, et des tests ont
été écrits jusqu'à ce que la bibliothèque envoie la même chose et reçoive les mêmes réponses.
Les lectures, les captures, le mouvement et les alarmes d'un interphone ont été vérifiés sur un
vrai DS-KD8003 (V3.7.3) ; le reste n'a pas encore été essayé sur un vrai appareil, et le
journal le dit.

Ce qui n'existe que par le SDK, et si `sdk` le fait déjà :

| Uniquement par le SDK | Avec `sdk` |
|---|---|
| Un appareil qui ne répond que sur le port 8000 | Oui |
| Faire sonner un moniteur intérieur | Oui, pas encore essayé sur un vrai appareil : `hik.indoor_station.ring()` |
| Un message, avec texte et image, sur un moniteur intérieur | Oui, pas encore essayé sur un vrai appareil : `hik.indoor_station.notify()` |
| Les alarmes d'un interphone au moment où elles surviennent : SOS, serrure connectée… | Oui : `hik.door_station.alarms()` |
| Le mouvement d'un portier vidéo sans flux d'événements | Oui : `hik.events` |
| Parler par un portier vidéo sans audio bidirectionnel via ISAPI | Oui, pas encore essayé sur un vrai appareil : `hik.door_station.talk()` |

### L'extra `cloud`

> [!WARNING]
> À notre connaissance, personne ne l'a utilisé avec un vrai compte : il n'a été testé qu'avec des
> clouds simulés. Hikvision ne documente pas l'API de l'application Hik-Connect et peut la changer à tout
> moment, et nous n'avons pas lu ce que ses conditions disent des autres programmes. Utilisez un compte
> créé pour cela, avec lequel les appareils sont partagés, et [dites-nous](https://github.com/webysther/aio-hikvision/issues) si cela a
> fonctionné.

Il atteint un appareil que votre réseau n'atteint pas, avec l'utilisateur et le mot de passe de
l'application Hik-Connect. `connect_cloud()` donne le même objet que `connect()` :

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

Les lectures, les modifications et les captures fonctionnent ainsi. Ce que le cloud fait lui-même est
sur le compte : portes, appels, captures, vidéo en direct, conversation et zones d'alarme avec
`account.at(device)`, les sonneries et les alarmes avec `account.messages()` :

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- Gardez un seul `CloudAccount` par compte : il se connecte à sa première requête et renouvelle sa
  session. Le cloud refuse un compte qui se connecte trop souvent.
- Quand la connexion demande un captcha, `CaptchaNeeded` est levée : montrez l'image de
  `await account.captcha()` à une personne et donnez ce qu'elle lit à `await account.answer_captcha(code)`.
- Un appareil dont le chiffrement des images et de la vidéo est activé demande le code de vérification
  de son étiquette : `connect_cloud(account, device, verification_code=...)`, de même avec `account.at()`.
- Un compte envoie cinq requêtes par seconde au plus, partagées entre ses appareils : se connecter à
  l'un d'eux prend plusieurs secondes.
- Les événements (`hik.events`), les téléchargements et les fichiers ont besoin du réseau de l'appareil.

Le troisième argument de `CloudAccount` choisit un autre chemin. Hik-Connect for Teams a une API
officielle, qui prend les clés de son compte et ne relaie que du XML et du JSON : ni captures, ni vidéo,
ni son, ni messages.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

Pour un chemin à vous, écrivez une classe qui implémente `aiohikvision.CloudRoute`.

Le rapport d'un tel appareil : `python -m aiohikvision report <serial> --cloud --username <user>`,
ou, avec un compte Teams, `--cloud europe --username <appKey>`.

## Autres projets

### Pourquoi un autre projet ?

| Bibliothèque | Ce que c'est | Couvert |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | La bibliothèque de [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) du cœur de Home Assistant | 100 % |
| [hikvision](https://github.com/fbradyirl/hikvision) | La détection de mouvement des anciennes caméras de [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) du cœur de Home Assistant | 100 % |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | La centrale d'alarme AX PRO | 100 % |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | Les appareils par le cloud de l'application Hik-Connect | 100 % |

| Projet | Ce que c'est | Couvert |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | Portiers vidéo et moniteurs intérieurs : le module Hikvision Doorbell | 100 % |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Caméras et enregistreurs dans Home Assistant ; non maintenue, migrez vers [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100 % |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | Le flux d'alertes dans Home Assistant ; non maintenue, migrez vers [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100 % |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | Un serveur SIP pour portiers vidéo, relié au navigateur par WebRTC | 100 % |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | Parle par le portier vidéo et y joue des fichiers ; inchangé depuis novembre 2025, pour parler depuis Home Assistant utilisez [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100 % |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Sonnette et portes dans Home Assistant, en ISAPI | 100 % |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | Interphones 2 fils dans Home Assistant, par le SDK de Hikvision | 100 % |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | Le portier vidéo comme sonnette vidéo Apple HomeKit | 100 % |

Aucun ne suffit à lui seul :

![Douze projets pour Hikvision en cercles qui se croisent en partie : le plus grand a 41 des 103 fonctions, et il faut 10 projets pour les avoir toutes](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.fr.svg)

Il est donc arrivé ce qui arrive toujours :

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="Bande dessinée : il y a 14 standards concurrents ; quelqu'un en crée un qui couvre les besoins de tous ; bientôt, il y a 15 standards concurrents"></a>

À une différence près : celle-ci fait [ce que fait chacun des autres](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md) :

![Ce qu'aiohikvision couvre de chaque projet, en ensembles : chacun est un cercle de la taille de ses fonctions, en entier dans celui d'aiohikvision](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.fr.svg)

[Migrer vers la bibliothèque](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md#migrer-vers-la-bibliothèque) depuis
hikvision ou hikconnect revient à changer l'import.

### Migrer vers la bibliothèque

aiohikvision vise à être la seule bibliothèque dont les projets Hikvision ont besoin.
Pour venir d'une autre bibliothèque, installez l'extra `shim` et changez l'import ; votre code reste le même :

```bash
pip install "aiohikvision[shim]"
```

| Bibliothèque | Avant | Après |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

Chaque remplaçant a toutes les méthodes de l'original, avec les mêmes noms, arguments, réponses et
erreurs, et c'est aiohikvision qui fait le travail. La docstring de chaque module dit en quoi il diffère.
Pour du code nouveau, préférez l'API d'aiohikvision.

## Qualité

Plus de 4 400 tests tiennent la bibliothèque, et rien n'est publié tant que l'un de ces contrôles échoue :

- **100 % de couverture.** C'est le minimum, pas un objectif : à 99,99 %, la CI échoue.
- **mypy strict**, sur la bibliothèque et ses tests.
- **Les avertissements sont des erreurs** : un élément obsolète dans une dépendance fait échouer les tests avant de vous atteindre.

## Développement

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

Les tests n'atteignent jamais un appareil : ils s'exécutent contre des doubles de ceux qui ont été mesurés
(`tests/fakes`), avec des réponses anonymisées. Pour essayer un vrai appareil, copiez `.env.example` vers `.env`
(git l'ignore), renseignez son adresse et son compte, et lancez `uv run pytest -m device -s` :
ces tests ne font que lire (toute requête qui pourrait changer l'appareil échoue avant de partir), et
affichent ce qu'ils ont mesuré. Les exemples ci-dessus lisent les mêmes variables : `set -a; . ./.env; set +a`
les exporte vers votre shell.
