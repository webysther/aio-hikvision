<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · **Português** · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![testes: 4400+](https://img.shields.io/badge/testes-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#qualidade)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

A biblioteca para Hikvision: todos os dispositivos e protocolos, sem concessões.

```sh
pip install "aiohikvision[all]"
```

| Construído sobre ela                                                                                 | No Home Assistant                                                  |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------ |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | Câmeras, gravadores e porteiros                                    |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | Estação interna virtual de um porteiro                             |

Ela também cobre [todos os recursos de mais de 10 projetos](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#por-que-mais-um-projeto).

## Sumário

- [O que ela alcança](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#o-que-ela-alcança)
- [Primeiros passos](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#primeiros-passos)
  - [Uma imagem e um fluxo](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#uma-imagem-e-um-fluxo)
  - [O que ela suporta](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#o-que-ela-suporta)
  - [Seus eventos](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#seus-eventos)
  - [O que ela liga e desliga](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#o-que-ela-liga-e-desliga)
  - [Vídeo ao vivo](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#vídeo-ao-vivo)
- [Porteiros](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#porteiros)
  - [Portas e alto-falante](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#portas-e-alto-falante)
  - [Suas chamadas, por SIP](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#suas-chamadas-por-sip)
- [Ajude a cobrir o seu dispositivo](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#ajude-a-cobrir-o-seu-dispositivo)
- [Quando algo não funciona](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#quando-algo-não-funciona)
- [Indo além](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#indo-além)
  - [Três níveis](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#três-níveis)
  - [Como os dispositivos diferem](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#como-os-dispositivos-diferem)
- [Tudo o que ela faz](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#tudo-o-que-ela-faz)
  - [O dispositivo: `hik`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#o-dispositivo-hik)
  - [Uma câmera: `hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#uma-câmera-hikcamera)
  - [Eventos: `hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#eventos-hikevents)
  - [Um porteiro: `hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#um-porteiro-hikdoor_station)
  - [Uma estação interna: `hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#uma-estação-interna-hikindoor_station)
  - [Uma central de alarme: `hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#uma-central-de-alarme-hikalarm_panel)
  - [Pela nuvem: `[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#pela-nuvem-cloud)
  - [Chamadas por SIP: `[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#chamadas-por-sip-sip)
  - [Vídeo ao vivo: `[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#vídeo-ao-vivo-rtsp)
  - [Nível 2: `hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#nível-2-hikdevice)
  - [Erros](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#erros)
- [Extras](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#extras)
  - [O extra `cgi`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#o-extra-cgi)
  - [O extra `sdk`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#o-extra-sdk)
  - [O extra `cloud`](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#o-extra-cloud)
- [Outros projetos](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#outros-projetos)
  - [Por que mais um projeto?](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#por-que-mais-um-projeto)
  - [Migrando para ela](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#migrando-para-ela)
- [Qualidade](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#qualidade)
- [Desenvolvimento](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#desenvolvimento)

## O que ela alcança

| Dispositivo | | O que você tem |
|---|---|---|
| [Câmeras](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | imagens, vídeo ao vivo, gravações, detecções, PTZ; contagem de pessoas, rostos, placas, temperaturas |
| [Gravadores](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | o mesmo para cada câmera que ele grava, seus discos e as câmeras que alcança |
| [Porteiros](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | portas, chamadas, conversa, pessoas, cartões e senhas, a tela sensível ao toque, o videoporteiro inteiro |
| [Estações internas](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | sua cena, alarme, relés e chamadas; tocar nela e mostrar um aviso na tela |
| [Controle de acesso](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | digitais, rostos, leitores de cartão, os planos semanais de portas e pessoas |
| [Centrais de alarme AX PRO](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | suas partições e zonas, armar, desarmar, anular zonas |

Cada tipo em detalhe, como a biblioteca o reconhece, os relatórios recebidos e o que ainda não se sabe: [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>Dispositivos testados (82)</summary>

| Dispositivo | Modelo | Firmware | Testado |
|---|---|---|---|
| Câmeras | DS-2CD1047G3H-LIU | V5.11.0 | Parcial |
| Câmeras | DS-2CD1343G2-LIU | V5.8.10 | Parcial |
| Câmeras | DS-2CD1643G2-LIZSU | V5.8.10 | Parcial |
| Câmeras | DS-2CD20126G3-IUY | V5.8.3 | Sim |
| Câmeras | DS-2CD2023G2-IU | V5.7.0 | Sim |
| Câmeras | DS-2CD2046G2-IU | V5.7.17 | Parcial |
| Câmeras | DS-2CD2132F-IS | V5.2.5 | Parcial |
| Câmeras | DS-2CD2146G2-ISU | V5.7.17 | Parcial |
| Câmeras | DS-2CD2187G3-LIS2UY | V5.8.40 | Sim |
| Câmeras | DS-2CD2346G2-ISU/SL | V5.7.23 | Sim |
| Câmeras | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | Parcial |
| Câmeras | DS-2CD2347G3-LIY | V5.8.13 | Parcial |
| Câmeras | DS-2CD2366G2-ISU/SL | V5.7.13 | Parcial |
| Câmeras | DS-2CD2386G2-ISU/SL | V5.7.18 | Parcial |
| Câmeras | DS-2CD2387G2P-LSU/SL | V5.7.20 | Sim |
| Câmeras | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Sim |
| Câmeras | DS-2CD2425FWD-IW | V5.5.5 | Parcial |
| Câmeras | DS-2CD2443G0-IW | V5.6.5 | Parcial |
| Câmeras | DS-2CD2532F-IWS | V5.2.0 | Parcial |
| Câmeras | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Sim |
| Câmeras | DS-2CD2T47G1-L | V5.6.820 | Parcial |
| Câmeras | DS-2CD2T87G2-L | V5.7.23 | Sim |
| Câmeras | DS-2CD4A26FWD-IZS/P | V5.4.7 | Parcial |
| Câmeras | DS-I253M(C) | V5.7.3 | Sim |
| Câmeras | DS-2DE3A400BW-DE | V5.8.0 | Parcial |
| Câmeras | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | Sim |
| Câmeras | DS-2SC3Q140MY-TE | V5.7.12 | Parcial |
| Câmeras | DS-2SE4C425MWG-E/26 | V5.8.1 | Parcial |
| Câmeras | PTZ-N4MP-P | V5.8.1 | Parcial |
| Câmeras | DS-2TD1228-2/QA | V5.5.98 | Parcial |
| Gravadores | DS-7104HQHI-K1 | V3.5.37 | Sim |
| Gravadores | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | Parcial |
| Gravadores | DS-7108N-SN/P | V3.0.13 | Parcial |
| Gravadores | DS-7208HQHI-K1 | V4.20.000 | Parcial |
| Gravadores | DS-7208HQHI-K1/E | V4.30.210 | Parcial |
| Gravadores | DS-7608NI-E2/A | V3.4.92 | Parcial |
| Gravadores | DS-7608NI-I2 | V4.31.108 | Parcial |
| Gravadores | DS-7608NI-I2/8P | V4.50.015 | Parcial |
| Gravadores | DS-7608NI-K1/8P | V4.75.206 | Parcial |
| Gravadores | DS-7608NI-K2 | V4.32.115 | Parcial |
| Gravadores | DS-7608NI-Q2/8P | V4.75.200 | Parcial |
| Gravadores | DS-7608NXI-I2/8P/4S | V4.1.18 | Sim |
| Gravadores | DS-7608NXI-I2/8P/S | V5.04.066 | Sim |
| Gravadores | DS-7608NXI-K2/8P | V4.76.015 | Parcial |
| Gravadores | DS-7616NI-E2/16P | V3.4.96 | Parcial |
| Gravadores | DS-7616NI-K2 | V4.74.210 | Parcial |
| Gravadores | DS-7616NI-M2/16P | V4.61.430 | Parcial |
| Gravadores | DS-7616NI-Q2/16P | V4.30.097 | Parcial |
| Gravadores | DS-7616NXI-K2 | V4.76.005 | Parcial |
| Gravadores | DS-7616NXI-K2(D) | V4.84.100 | Parcial |
| Gravadores | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | Parcial |
| Gravadores | DS-7932N-Z4/X(B) | V4.84.000 | Parcial |
| Gravadores | ERI-K104-P4 | V3.4.100 | Parcial |
| Gravadores | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | Parcial |
| Gravadores | HWN-4108MH | V4.32.110 | Parcial |
| Gravadores | iDS-7204HUHI-M1/E | V4.75.011 | Parcial |
| Gravadores | iDS-7204HUHI-M1/FA/A | V4.26.120 | Parcial |
| Gravadores | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | Parcial |
| Gravadores | iDS-7208HUHI-M1/S | V4.26.131 | Parcial |
| Gravadores | N46PCK | V4.30.216 | Parcial |
| Gravadores | NVR-104MH-C/4P | V4.83.006 | Parcial |
| Porteiros | DS-KD-TDM | V1.0.3 | Sim |
| Porteiros | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | Sim |
| Porteiros | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | Sim |
| Porteiros | DS-KV6113-WPE1(C) | V2.2.65 | Sim |
| Porteiros | DS-KV8213-WME1(C) | V2.2.77 | Parcial |
| Porteiros | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | Parcial |
| Porteiros | VDM10-VM-POE-2.0 | V3.7.1 | Parcial |
| Estações internas | DS-KH6320-WTE1 | V2.2.20 | Parcial |
| Estações internas | DS-KH8301-WT | V1.5.1 | Parcial |
| Centrais de alarme AX PRO | DS-PHA20-P | V1.3.2 | Parcial |
| Centrais de alarme AX PRO | DS-PWA32-HG | V1.0.8 | Parcial |
| Centrais de alarme AX PRO | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Parcial |
| Centrais de alarme AX PRO | DS-PWA48-M-WB | V1.2.51 | Parcial |
| Centrais de alarme AX PRO | DS-PWA64-L-WE | V1.2.9 | Parcial |
| Centrais de alarme AX PRO | DS-PWA96-M-WB/12V | V1.2.8 | Parcial |
| Centrais de alarme AX PRO | DS-PWA96-M-WE | V1.2.9 | Parcial |
| Centrais de alarme AX PRO | DS-PWA96-M2H-WE | V1.2.88 | Parcial |
| Controle de acesso | DS-K1T341AM | V3.2.30 | Parcial |
| Controle de acesso | DS-K1T341M | V3.2.30 | Parcial |
| Controle de acesso | DS-K1T342MFWX | V3.16.1 | Parcial |
| Controle de acesso | DS-K1T343MWX | V3.14.0 | Parcial |

De onde vem cada um: [Dispositivos testados](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| Caminho | Extra | Para |
|---|---|---|
| HTTP e HTTPS (ISAPI) | `isapi` | tudo menos as chamadas e o vídeo ao vivo |
| HTTP, com os caminhos de antes da ISAPI (CGI) | `cgi` | câmeras antigas sem ISAPI: vídeo, imagem, PTZ, detecção de movimento e eventos delas |
| RTSP | `rtsp` | vídeo ao vivo para navegadores |
| SIP e RTP | `sip` | as chamadas dos porteiros |
| Porta 8000, a do SDK da Hikvision, sem o SDK | `sdk` | dispositivos que a ISAPI não alcança por HTTP, tocar e avisos |
| Nuvem da Hikvision, com a conta do aplicativo Hik-Connect | `cloud` | dispositivos fora da sua rede |

Ela não fala ONVIF, ISUP (EHome) nem [PSIA](#o-extra-cgi), e não procura dispositivos na rede (SADP). Parte dela nunca foi testada em um dispositivo real: [ajude a cobrir o seu](#ajude-a-cobrir-o-seu-dispositivo).

## Primeiros passos

Conecte e pergunte ao dispositivo o que ele é:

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

`connect` lê o dispositivo uma vez, só com GET: nada nele muda. Tudo o que vem a
seguir parte de `hik`; cada função está listada em
[Tudo o que ela faz](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#tudo-o-que-ela-faz).

### Uma imagem e um fluxo

<details>
<summary>Exemplo</summary>

Toda câmera do dispositivo tira uma foto e informa o endereço RTSP dela:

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

Os dois usam o fluxo principal; `camera.snapshot(StreamKind.SUB)` usa o subfluxo, uma
imagem menor. Uma câmera ou um porteiro tem uma câmera, `hik.camera`; um gravador
tem uma por canal, `hik.cameras`. `await hik.channels()` diz de onde vem cada uma:
a câmera que um gravador alcança (`channel.name`, e `channel.online` agora), ou a
do próprio dispositivo (`channel.local`).

</details>

### O que ela suporta

<details>
<summary>Exemplo</summary>

`hik.kind` diz o que o dispositivo é, e `hik.supports` o que ele sabe fazer:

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

`None` em `Supports` significa que o dispositivo não informou.

</details>

### Seus eventos

<details>
<summary>Exemplo</summary>

`hik.events` diz quais eventos o dispositivo notifica e os acompanha conforme ligam e
desligam:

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

Um evento que o dispositivo para de enviar desliga após 5 segundos: muitos nunca avisam quando
terminam. Uma integração executa `hik.events.run()` como uma tarefa própria e inscreve cada
entidade, `hik.events.subscribe(entity.update, source)`, que então lê
`hik.events.state(source)`. Um dispositivo sem eventos tem `hik.events` None.

Em alguns dispositivos o fluxo de alertas atende um cliente por vez (um porteiro cujo fluxo
um gravador mantém recusa os demais). Um dispositivo assim também pode enviar seus eventos a um
servidor de notificação: `hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))` aponta um
de seus espaços para um servidor e o lê de volta, e o servidor entrega cada envio a
`hik.events.push(body, content_type)`, que muda os mesmos estados e avisa os mesmos
assinantes, com ou sem o fluxo.

</details>

### O que ela liga e desliga

<details>
<summary>Exemplo</summary>

Uma câmera diz quais detecções executa e as liga e desliga; o dispositivo lista suas
entradas de alarme e saídas de relé:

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

`await hik.io_states()` diz quais entradas estão em alarme e quais saídas ligadas,
`await hik.disks()` onde o dispositivo grava, e `await hik.reboot()` o reinicia.
Uma câmera também tem suas gravações (`recorded_days()`, `recordings(start, end)`,
`download()`), os ajustes da imagem conforme suas capacidades os descrevem
(`image()`, `set_image()`), sua máscara de privacidade e PTZ (`presets()`, `goto()`, `move()`,
`stop()`, e `step()` para dar um empurrãozinho).

</details>

### Vídeo ao vivo

<details>
<summary>Exemplo</summary>

`camera.live()` reproduz um fluxo por RTSP (com [PyAV](https://pyav.basswood-io.com/), o
FFmpeg que o Home Assistant já traz) e o repassa, sem decodificar, como os decodificadores
[WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) de um navegador o recebem:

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

Entregue-os ao navegador conforme chegam: um `DecoderConfig` é `decoder.configure({codec})`,
e cada `VideoChunk` um `EncodedVideoChunk` (`type` quadro-chave ou delta, `timestamp` em
microssegundos, `data` em Annex B). Todo codec que uma câmera oferece e que um navegador decodifica
funciona: H.264, H.265 (onde o navegador o decodifica: pergunte a `VideoDecoder.isConfigSupported`) e MJPEG,
cujos pedaços são imagens JPEG (codec `jpeg`). `live(audio=True)` acrescenta o som: um
`AudioConfig`, depois `AudioChunk`s para um `AudioDecoder` (G.711, AAC ou Opus).

Os espectadores de um fluxo compartilham uma sessão RTSP, que termina 10 segundos depois que o último
sai: um dispositivo atende só algumas. Um novo espectador começa de imediato, a partir do último quadro-chave.
`python -m aiohikvision live <address>` reproduz um fluxo por 10 segundos a partir de um terminal e
diz como ele chegou: o codec, quanto tempo levou a primeira imagem, as imagens por segundo.

</details>

## Porteiros

### Portas e alto-falante

Um porteiro tem `hik.door_station`: ele abre as portas, diz o que o porteiro
tem e toca som pelo alto-falante fora de uma chamada:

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

`await door.read_overview()` lê o que a página inicial da sua página web mostra: suas pessoas,
cartões, impressões digitais e entradas do registro de acesso, cada um `Capacity(used, total)`; se a rede
cabeada está conectada e se está online no Hik-Connect; e os porteiros e estações
internas ligados a ele, `LinkedDevices(online, offline)`. O que ele não responde é None.

`door.people` guarda as pessoas que ele deixa entrar e seus cartões: leia-as, adicione ou altere uma pessoa
(suas portas, e quando podem abri-las), dê ou retire um cartão. Nomes, números de cartão e
senhas são dados pessoais: a biblioteca nunca os registra em log e não devolve senha alguma.
`set_door_password()` define uma de suas 16 senhas públicas de porta, que abrem uma fechadura pelo
teclado; uma já definida é removida antes com `remove_door_passwords()`, que o porteiro
só aceita com a senha da conta, como a página web dele pede.

### Suas chamadas, por SIP

Um porteiro chama por SIP (`pip install "aiohikvision[sip]"`): a biblioteca é o
servidor da linha VoIP dele e atende, recusa ou desliga as chamadas
([por que SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)):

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

Durante uma chamada atendida, `call.push(frame)` envia o seu microfone ao porteiro (G.711,
nos pacotes do perfil dele), e `CallServer(on_audio=...)` repassa o som do porteiro
([por quê](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
`rtp_parser` escolhe o que lê o RTP dele: `RtpParser.STDLIB` (o padrão, a biblioteca
padrão) ou `RtpParser.AIORTC` (o parser do aiortc, com o extra `video`). Seus valores são
strings, então um aplicativo pode oferecer a escolha como uma opção.
Para receber nessa chamada a imagem H.264 do porteiro em vez do RTSP, defina
`video=VideoAnswer.RECEIVE` (toda chamada) ou atenda com `answer(call_id,
video=VideoAnswer.RECEIVE)` (essa chamada), e escolha o que a recebe:
`video_source=VideoSource.AIORTC` (o padrão, o extra `video`) ou `VideoSource.PYAV`
(só o PyAV, o extra `rtsp`). Leia-a com `async with call.watch() as view`, como espectador de
um `LiveHub` (`DecoderConfig`, depois `VideoChunk`s a partir do último quadro-chave, terminando com a
chamada), ou receba cada item com `on_video(call, item)`. Um vídeo que não consegue começar deixa a
chamada atendida sem ele (`call.receives_video`).

`CallServer(rtp_ports=range(40000, 40100))` mantém as chamadas nessas portas UDP, para um contêiner
sem a rede do host. `Registrar(passwords={"100": "…"})` pede ao porteiro a senha da linha dele. E
`CallHistory` guarda as chamadas dos últimos dias num arquivo:

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # a mais recente primeiro; as de mais de 30 dias são apagadas
    print(past.started_at, past.caller, past.outcome)  # atendida, rejeitada ou perdida
```

Para uma página ouvir o porteiro e falar com ele por WebRTC, `BrowserSound` (o extra `webrtc`)
responde à oferta dela. O som continua sendo o G.711 do porteiro; nenhum servidor fora da sua rede é
consultado:

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # o SDP do RTCPeerConnection da página, e o que devolver a ela
browser.play(sound)  # cada trecho do on_audio
```

No sentido inverso, o servidor de chamadas pode ser um ramal de outro servidor SIP, cujas chamadas passam
a tocar do mesmo jeito. O porteiro fica como está, e uma estação interna da Hikvision continua tocando também:

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # ramal 5 de uma estação interna
extension = calls.register(ExtensionAccount(server, "200", password))  # do Asterisk, FreePBX, VoIP Stack
```

`extension.state` diz se o servidor o aceitou. As estações internas pedem que você adicione o ramal
nelas antes; isso foi testado com um dublê, ainda não com uma de verdade.

`scripts/door_server.py` executa a biblioteca como servidor de um porteiro real, a partir de
um terminal. O que o porteiro faz, medido, está em
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured):
aponte a linha VoIP dele para o seu servidor e deixe o áudio SIP dele só em G.711.

## Ajude a cobrir o seu dispositivo

Gere o relatório do seu dispositivo e envie para nós:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

Ele pede a senha, mostra o que a biblioteca entende do dispositivo e grava um
arquivo. O arquivo contém as respostas do dispositivo, **anonimizadas** (sem conta, endereço, número
de série ou nomes), e as linhas marcadas com `!` são o que falta à biblioteca para ele. Leia-o,
depois [abra um relatório de dispositivo](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
e anexe-o: ele vira um teste, e o suporte ao seu modelo.

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
diz o que se sabe de cada tipo de dispositivo e no que deu cada relatório.

Para o log de depuração, ligue o logger `aiohikvision`:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

Ele diz uma vez como o dispositivo foi reconhecido, seus fluxos e cada requisição que falha,
e nada sobre as que funcionam.

## Quando algo não funciona

A Hikvision fabrica muito mais dispositivos do que nós temos. Parte do que a aiohikvision escreve
segue a documentação da Hikvision e nunca foi testada em um dispositivo de verdade: o log avisa na
primeira vez que você usa. O resto ainda não foi escrito e lança `NotImplementedYet`, que diz o que
falta. Você pode mudar isso, começando pelo mais fácil:

- **[Envie o relatório do seu dispositivo](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#ajude-a-cobrir-o-seu-dispositivo).** As linhas marcadas com `+` são o que o seu
  dispositivo oferece e a aiohikvision ainda não sabe fazer: diga de quais você precisa.
- **Diga se funcionou** quando o log avisar que algo nunca foi testado: leva um minuto, e o aviso
  some para todo mundo.
- **Teste uma beta.** Nós escrevemos, você nos diz se funcionou.
- **Empreste ou doe um dispositivo**, mesmo antigo ou com uma peça quebrada. Diga isso na issue,
  sem o seu endereço: combinamos em particular como enviar.

## Indo além

### Três níveis

A biblioteca é construída em três níveis, como os constructs do
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). Cada nível é feito do
nível de baixo, responde mais com menos código e é menos flexível; quando um não
basta, desça:

| Nível | O quê | Caminho para baixo |
|---|---|---|
| 3 | `aiohikvision.connect()` → `Hikvision`, `Camera`, `Supports`: as perguntas que uma integração faz | `hik.device` |
| 2 | `Device`: identidade, capacidades, as regras de cada modelo e firmware, um serviço por domínio (`device.streaming`) | `device.link` |
| 1 | `IsapiLink` e os parsers: um documento ISAPI de cada vez, por inteiro | |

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

### Como os dispositivos diferem

Os dispositivos diferem por modelo, e pelo firmware do mesmo modelo: um DS-KD8003 reproduz o som
de uma chamada devagar, a menos que cada pacote RTP leve 40 ms. Cada diferença é um comportamento,
definido por regras de modelo e firmware (`KNOWN_RULES`, cada uma com onde foi vista).

![O que a maioria dos dispositivos Hikvision faz, em linhas, e onde cada firmware as quebra: 7 dispositivos, nenhum igual a outro, três deles com a mesma V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.pt-BR.svg)

Onde cada uma foi vista, sem dispositivo nem extra: esta biblioteca mediu um dos
dispositivos, e outros projetos relataram os demais:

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

Para um dispositivo que a biblioteca ainda não conhece, dê suas próprias regras:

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

`overrides=BehaviourPatch(...)` prevalece sobre todas as regras.

## Tudo o que ela faz

Toda função, por aquilo a que pertence. As marcadas *write* alteram o dispositivo e
leem de volta o que escreveram.

### O dispositivo: `hik`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | Conecta e lê o dispositivo uma vez, só GET; sair do bloco o fecha. Opções: `session=` (uma sessão aiohttp), `port=`, `https=`, `ssl_context=`, `trusted=`, `session_login=`, `allow_basic_over_http=`, `rtsp_port=`, `rules=`, `overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | Quem ele é; `id` é estável, para IDs únicos |
| `hik.kind` | `Kind.CAMERA`, `RECORDER`, `DOOR_STATION`, `INDOOR_STATION` ou `OTHER` |
| `hik.supports` | O que ele sabe fazer: snapshot, streaming, eventos, smart, PTZ, áudio bidirecional, interfone, portas, feriados, entradas, saídas (None onde não informa) |
| `hik.cameras`, `hik.camera` | Suas câmeras, uma por canal; `camera` é a primeira |
| `await hik.channels()` | De onde vem cada câmera: a de um gravador (`name`, `online` agora) ou a própria (`local`) |
| `hik.events` | Seus eventos (abaixo); None quando não tem |
| `hik.ports` | Suas entradas de alarme e saídas de relé, também as das câmeras de um gravador |
| `await hik.io_states()` | Se cada entrada está em alarme e cada saída ligada |
| `await hik.set_output(port, on=)` | Liga ou desliga uma saída de relé (*write*) |
| `await hik.disks()` | Os discos ou NAS em que ele grava: estado, capacidade, espaço livre |
| `await hik.reboot()` | Reinicia-o (*write*): inalcançável por um ou dois minutos |
| `hik.door_station` | Suas portas, ajustes e alto-falante (abaixo), quando é um porteiro |
| `hik.indoor_station` | Sua cena, alarme, relés e chamadas (abaixo), quando é uma estação interna |
| `hik.alarm_panel` | Suas partições e zonas (abaixo), quando é uma central de alarme AX PRO |
| `await hik.report()` | O que ele é e responde, anonimizado, para um relatório de dispositivo |
| `await hik.check()` | Pergunta quem ele é: levanta a falha de um dispositivo que está fora do ar ou recusa a conta |
| `hik.device` | Nível 2 (abaixo) |

</details>

### Uma câmera: `hik.camera`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `await camera.snapshot(stream)` | Um JPEG agora, do fluxo principal, a menos que seja `StreamKind.SUB` ou um id de fluxo |
| `await camera.stream_url(stream, credentials=)` | Seu endereço RTSP, na porta que o dispositivo informa; `credentials=False` para registrá-lo em log |
| `camera.main`, `camera.sub` | Seus fluxos, quando o dispositivo os lista |
| `camera.live(stream, audio=)` | Um espectador do fluxo ao vivo para WebCodecs (`[rtsp]`), compartilhado com os outros espectadores |
| `await camera.detections()` | Cada detecção que ela executa (`Detection.MOTION`, `LINE_CROSSING`, `INTRUSION`, `FACE`, `PIR`…), e se está ligada |
| `await camera.switch(detection, on=)` | Liga ou desliga uma detecção, mantendo seus ajustes (*write*) |
| `await camera.recorded_days(year, month)` | Os dias de um mês com gravações |
| `await camera.recordings(start, end)` | As gravações que se sobrepõem a um período, da mais antiga para a mais nova |
| `camera.download(recording)` | Um arquivo gravado, um pedaço de cada vez (`async for`) |
| `await camera.image()` | Cada ajuste da imagem, com sua faixa ou opções e seu valor |
| `await camera.set_image(setting, value)` | Altera um ajuste da imagem (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | Se a máscara de privacidade está ligada; liga ou desliga (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | Os textos que ela escreve sobre a imagem; muda um, escrevendo só o que muda (*write*) |
| `await camera.presets()`, `goto(preset)` | Suas predefinições PTZ; gira até uma |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | Move até `stop()`, cada velocidade de -100 a 100 |
| `await camera.step(direction)` | Dá um empurrãozinho de um passo: `pan_left`, `tilt_up`, `zoom_in`… |

</details>

### Eventos: `hik.events`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `events.sources` | Os eventos que ele notifica: `EventSource(type, channel)`, e `source.kind` (`motion` para `vmd`) |
| `async for source, state in events.watch()` | Cada evento que liga ou desliga, mantendo o fluxo de alertas em execução |
| `await events.run()` | Mantém o fluxo de alertas aberto até ser cancelado, para os assinantes |
| `events.subscribe(callback, source)` | Chama de volta quando uma fonte (qualquer, se None) muda; devolve o cancelamento da assinatura |
| `events.state(source)` | Como ele está: `active`, `changed`, `count`; um evento que ele para de enviar desliga após 5 s |
| `events.push(body, content_type)` | Recebe uma notificação que o dispositivo enviou a um servidor de notificação, como o fluxo faria |

</details>

### Um porteiro: `hik.door_station`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `door.info` | O que ele tem: `doors`, `locks`, `door_name(door)`, `inputs`, `outputs`, `call_buttons`, `sub_modules`, `talk` |
| `await door.open_door(door)` | Abre uma porta: dá um pulso em sua fechadura (*write*); `NotALock` quando sua saída não aciona nenhuma |
| `await door.hold_door_open(door, held=)` | Mantém uma porta aberta, ou a devolve ao normal (*write*) |
| `await door.read_door_modes()` | Se cada porta segue sua fechadura ou está mantida aberta |
| `await door.call_status()` | Ocioso, tocando ou em chamada |
| `async for ring in door.rings()` | Cada toque quando começa, depois atendido ou perdido, só pelo estado da chamada: para um porteiro que chama outra estação interna |
| `await door.talk(on_end, on_sound=)` | Abre seu alto-falante fora de uma chamada (áudio bidirecional ISAPI): `send()`, `play()`, `close()`; com `on_sound=`, entrega o que o microfone dele ouve enquanto isso |
| `await door.read_settings()`, `read_setting_values(settings)` | Os ajustes que ele oferece (volumes, tempo de abertura e nome da porta, imagem, aviso de voz, fluxos, tela…) e seus valores |
| `await door.write_setting(setting, value)` | Altera um (*write*) |
| `await door.read_inputs()`, `read_outputs()` | O que suas entradas leem e suas saídas acionam |
| `await door.read_access_events()` | O que seu registro de acesso conta desde a última leitura: como as portas abriram, seus alarmes |
| `await door.read_overview()` | O início de sua página web: pessoas, cartões, impressões digitais, entradas do registro (`Capacity`), rede, dispositivos ligados |
| `door.people` | As pessoas que ele deixa entrar e seus cartões: `persons()`, `person(no)`, `cards()`, `card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | Adiciona ou altera uma pessoa, remove uma e seus cartões (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | Os cartões de uma pessoa (*write*) |
| `await door.read_door_passwords()` | Quais de suas senhas de porta estão definidas (nunca quais são) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | Define uma senha pública de porta ainda não definida, remove algumas (*write*) |
| `await door.read_caller()` | O dispositivo da chamada: prédio, unidade, andar, zona, número, tipo |
| `await door.read_clock()` | A hora que ele mantém |
| `await door.read_health()` | Sua CPU, e quantos clientes recebem fluxo dele |
| `await door.read_video_clients()` | Quem ocupa as sessões de vídeo dele: o endereço de cada uma |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | O servidor SIP em que sua linha VoIP se registra; aponta para o seu (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | Se a linha VoIP toca primeiro; faz com que toque (*write*) |
| `await door.read_p2p()` | Se suas linhas VoIP chamam por P2P em vez de se registrar |
| `door.voip` | A conta de cada linha SIP, em qualquer servidor ou PABX: `register(VoipAccount(server=…, number=…, password=…))`, `wait_registered()`, `lines()`, `limits()`; os números que chama por P2P; seus codecs (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | O tom que o visitante ouve enquanto toca, e o que ele pode ser |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | Importa um WAV como esse tom, ou o remove (*write*) |
| `door.screen` | Sua tela sensível ao toque: `pictures()`, `add_picture()`, `remove_picture()`, `program()`, `show()`, `text()`, `set_text()`, `limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | O resto do videoporteiro: seu lugar e vínculos, seus botões de chamada, os números que chama, os elevadores |
| `async with door.alarms() as alarms` | Cada alarme quando acontece, só pela porta 8000 (`[sdk]`) |

</details>

### Uma estação interna: `hik.indoor_station`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `indoor.info` | O que ela tem: suas cenas, relés e comandos de chamada |
| `await indoor.read_scene()`, `set_scene(scene)` | A cena da casa (`Scene.HOME`, `OUT`…); muda a cena (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | Se o alarme está armado; arma ou desarma (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | Seus relés; liga ou desliga um (*write*) |
| `await indoor.call_status()` | Livre, tocando ou em chamada |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | Atende, recusa ou encerra a chamada (*write*) |
| `await indoor.open_door(door)` | Abre uma porta do porteiro dela (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | Toca nela e diz o que os moradores fazem, só pela porta 8000 (`[sdk]`, *write*) |
| `await indoor.notify(title, text, picture=)` | Mostra um aviso na tela, só pela porta 8000 (`[sdk]`, *write*) |

</details>

### Uma central de alarme: `hik.alarm_panel`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `await panel.status()` | Todo o seu estado, com periféricos e baterias |
| `await panel.partitions()` | Cada partição: se está armada, como, e se está em alarme |
| `await panel.zones()` | Cada zona: seu detector, se está armada, anulada ou em alarme |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | Arma uma partição, ou todas, sem ninguém ou com gente dentro (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | Desarma; limpa os alarmes (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | Deixa uma zona fora do armamento; volta a vigiá-la (*write*) |

</details>

### Pela nuvem: `[cloud]`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | Uma conta do aplicativo Hik-Connect; `route=` escolhe outro caminho |
| `await account.devices()` | Seus dispositivos: nome, modelo, número de série, se cada um está online |
| `async with aiohikvision.connect_cloud(account, device) as hik` | O dispositivo, com o mesmo objeto de `connect()` |
| `account.at(device)` | O que a nuvem faz com um dispositivo: `open_door()`, `snapshot()`, `live()`, `talk()`, `read_call()`, `answer_call()`, `reject_call()`, `hang_up()`, `cameras()`, `areas` |
| `async for message in account.messages()` | Os toques, os alarmes e os dispositivos que saíram do ar, quando acontecem |

</details>

### Chamadas por SIP: `[sip]`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | A porta UDP, que ouve só os porteiros que conhece; `on_dropped` recebe o endereço de todo outro datagrama (um porteiro atrás do NAT de um roteador) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | O servidor da linha VoIP do porteiro: toca, e atende, rejeita e desliga sob comando, nas portas que você indicar (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | Escuta; desliga e recusa tudo, e para |
| `await calls.answer(call_id, video=)` | Atende uma chamada que está tocando (200 OK) |
| `await calls.reject(call_id, code)` | Recusa-a; com 486 o porteiro mostra "ocupado" |
| `await calls.hangup(call_id)` | Desliga uma chamada atendida (BYE) |
| `calls.current(door)` | A chamada de um porteiro que não terminou |
| `calls.register(account, on_change=)` | Torna-o um ramal de outro servidor SIP, inclusive de uma estação interna: as chamadas dele tocam aqui; `unregister(extension)` o retira |
| `calls.send_digit(call_id, "#")` | Aperta uma tecla do telefone durante uma chamada atendida: `#` pede a uma estação interna que abra a porta |
| `call.state`, `end_reason` | `CallState.RINGING`, `ANSWERED`, `ENDED`; por que terminou (`EndReason`) |
| `call.push(frame)` | Envia ao porteiro um quadro G.711 de 20 ms do microfone (`[rtp]`) |
| `call.watch()` | Um espectador do vídeo do porteiro na chamada, como o de `camera.live()` |
| `Registrar(passwords=)` | Aceita o REGISTER dos porteiros: `registration(host)`; com `passwords=`, pede a cada linha a senha dela |
| `CallHistory(path, keep=, picture=)` | As chamadas dos últimos dias num arquivo SQLite, com uma foto de cada: `calls()`, `picture(id)`, `remove(id)`, `clear()`; seu `take` é o `on_change` do `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | O som do porteiro num navegador por WebRTC, nos dois sentidos: `answer(offer)`, `play(sound)`, `close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | Como um porteiro quer o seu áudio (pacotes de 40 ms num DS-KD8003) |

</details>

### Vídeo ao vivo: `[rtsp]`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `async with camera.live() as view` | Entra na sessão do fluxo; `async for` dá `DecoderConfig`, depois `VideoChunk`s a partir do último quadro-chave |
| `live(audio=True)` | Acrescenta `AudioConfig` e `AudioChunk`s (G.711, AAC, Opus) |
| `hik.hub`, `LiveHub` | As sessões de um dispositivo, uma sessão RTSP por fluxo, encerrada 10 s depois do último espectador |

</details>

### Nível 2: `hik.device`

<details>
<summary>Funções</summary>

| | O que faz |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | Quem ele é por inteiro; o que diz saber fazer (`support(Domain.PTZ)`); como se comporta onde os dispositivos diferem |
| `device.system` | `clock()`, `holidays()`, `set_holiday()`, `protocols()`, `proxy_channels()`, `reboot()` |
| `device.streaming` | `streams()`, `snapshot(stream, width=, height=)`, `rtsp_url()`, `sessions()` |
| `device.events` | `sources()`, `alarm_servers()`, `set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()`, `states()`, `switch()`, `armed()`, `arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | Um serviço por domínio; None onde o dispositivo não tem |
| `device.areas`, `schedules`, `overlays` | Onde as detecções de uma câmera olham, a semana em que ficam armadas, e a data e o nome sobre a imagem |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | O que uma câmera conta, reconhece e mede: pessoas, filas, rostos, placas de veículos (e cancelas), temperaturas |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | O que é gravado e quando, as câmeras que um gravador alcança, o log do dispositivo, sua rede e suas contas |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | Os planos semanais de portas e pessoas, digitais e rostos, leitores de cartão; como uma central de alarme está configurada |
| `device.link` | Nível 1: `read_xml()`, `read_json()`, `read_text()`, `read_bytes()`, `write_xml()`, `call()` |
| `device.report()`, `summary()` | O relatório anonimizado; como foi reconhecido, para um log |

</details>

### Erros

<details>
<summary>Todos os erros</summary>

Todo erro é um `HikvisionError`:

| | Quando |
|---|---|
| `BadCredentials` | O dispositivo recusou a conta, após um desafio novo |
| `LockedOut` | Ele bloqueou a conta ou o nosso endereço; a biblioteca para antes de chegar lá |
| `Forbidden` | A conta não tem um privilégio |
| `Unreachable` | Sem conexão, ou sem resposta a tempo |
| `SdkPortOnly` | Não responde por HTTP, mas a porta 8000 responde: conecte com `sdk=True`. É um `Unreachable` |
| `Unsupported` | Não existe neste dispositivo ou firmware |
| `DeviceRejected` | Entendeu e recusou (valor inválido, ocupado); `VerifyMismatch` quando lê de volta outro valor, `PictureRefused` para uma imagem de tela, `NoCall` quando diz não ter chamada para atender, recusar ou encerrar |
| `InsecureAuth` | Pede uma autenticação que exporia a senha (Basic sobre HTTP puro) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | Não é um dispositivo ISAPI; não é um porteiro; uma porta cuja saída não aciona fechadura |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | Não foi possível abrir o fluxo; a conta foi recusada; não resta sessão de vídeo; nenhum codec que um navegador decodifique |
| `MissingExtra` | Uma parte usada sem o seu extra (também um `ImportError`) |
| `NotImplementedYet` | O aiohikvision ainda não faz isso; nada foi enviado |
| `CaptchaNeeded`, `VerificationCodeNeeded` | A nuvem pede um captcha (é um `BadCredentials`); o código de verificação de um dispositivo criptografado falta ou está errado |

`CallError` (um comando para uma chamada que não existe, ou não está nesse estado) e
`TalkError` (o alto-falante não pôde abrir) vêm das chamadas e do talk.

`python -m aiohikvision report <address>` e `live <address>` fazem o mesmo a partir de um terminal.

</details>

## Extras

Cada parte é um extra; a instalação padrão não tem dependência, e uma parte usada sem
o seu extra levanta `MissingExtra`, que diz o que instalar.

| Extra | Instala | Para |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | os dispositivos por ISAPI: tudo acima, menos as chamadas |
| `rtsp` | av (PyAV) | vídeo ao vivo (`camera.live()`, `LiveHub`); o vídeo de uma chamada lido com PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | as chamadas dos porteiros |
| `rtp` | audioop-lts | RTP e G.711: o som das chamadas |
| `crypto` | cryptography | fluxos de programa criptografados das gravações |
| `cgi` | `[isapi]` | câmeras antigas que têm o CGI da Hikvision e não têm ISAPI ([leia isto antes](#o-extra-cgi)) |
| `sdk` | cryptography | ISAPI e fotos pela porta 8000, a do SDK da Hikvision: só para o que o ISAPI por HTTP não alcança ([leia isto antes](#o-extra-sdk)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | um dispositivo que a sua rede não alcança, pela nuvem da Hikvision, com o usuário e a senha do aplicativo Hik-Connect ([leia isto antes](#o-extra-cloud)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | o vídeo de uma chamada, recebido com aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` precisa só do PyAV); o parser de RTP do aiortc (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | o som de um porteiro num navegador, nos dois sentidos, por WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | substitutos de hikvision e hikconnect ([como usar](#migrando-para-ela)) |
| `all` | tudo | |

### O extra `cgi`

> [!WARNING]
> - Use `cgi` apenas para uma câmera que não suporta ISAPI.
> - Antes, atualize o firmware da câmera e verifique se ela passou a suportar ISAPI.
> - A Hikvision [encerrou o CGI nas suas câmeras IP em junho de
>   2022](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf):
>   projetos novos devem usar a ISAPI.
> - Uma câmera tão antiga pode aceitar só o login Basic, e por HTTP qualquer um na rede consegue ler
>   a senha. O `connect()` o recusa, a não ser que você passe `allow_basic_over_http=True`.

O CGI é o que a ISAPI era antes de ter o prefixo: os mesmos recursos, sem `/ISAPI` na frente. Não há
nada para escolher: quando uma câmera não tem ISAPI, o `connect()` procura o CGI dela e o usa, e
`hik.device.link.cgi` passa a ser `True`. Ele só foi testado com dispositivos simulados:
[conte para nós](https://github.com/webysther/aio-hikvision/issues) se funcionou na sua câmera.

| Caminho CGI | O que você tem |
|---|---|
| `/System` | quem é a câmera, o relógio, o log e os discos dela: `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | as imagens e o vídeo dela: `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | os ajustes da imagem e o que é escrito sobre ela: `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | a detecção de movimento e onde ela olha: `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | os eventos na hora em que acontecem e quando cada um está armado: `hik.events`, `hik.device.schedules` |
| `/Record` | quando ela grava: `hik.device.recorder` |
| `/PTZCtrl` | mover a câmera, e as posições predefinidas dela: `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | as entradas e saídas de alarme: `hik.ports`, `hik.set_output()` |
| `/Network` | a rede dela: `hik.device.network` |

Não há mais que isso: falta o que a ISAPI trouxe depois, como as detecções inteligentes e a busca de
gravações. Fora o liga e desliga da detecção de movimento, alterar uma câmera por esse caminho
nunca foi testado em uma real: o log diz isso na primeira vez.

![Da PSIA, passando pelo SDK e pelo CGI, à ISAPI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.pt-BR.svg)

Por que dar suporte a algo tão antigo? Uma câmera que ainda funciona não deve virar lixo porque a API
dela envelheceu. É o motivo que o Home Assistant dá para controlar dispositivos por
[infravermelho](https://www.home-assistant.io/blog/2026/04/01/release-20264/) e por
[rádio](https://www.home-assistant.io/blog/2026/05/06/release-20265/): prolongar a vida dos
dispositivos que já existem e reduzir o lixo eletrônico.

> [!NOTE]
> A PSIA, mais antiga ainda, não tem suporte: nenhum dos projetos que a aiohikvision acompanha a usa.
> Se a sua câmera não tem nada mais novo, [abra uma issue](https://github.com/webysther/aio-hikvision/issues) e peça.

### O extra `sdk`

> [!WARNING]
> - Use `sdk` apenas para um dispositivo que não suporta ISAPI por HTTP, ou para algo que só
>   existe pelo SDK (listado abaixo).
> - Antes, atualize o firmware do dispositivo e verifique se ele passou a suportar ISAPI.
> - A Hikvision ainda lança versões do seu SDK, mas não o recomenda mais para projetos novos:
>   ela [recomenda integrar pela sua
>   API](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

`connect(host, username, password, sdk=True)` envia as mesmas requisições ISAPI pela porta
8000: leituras, mudanças e fotos funcionam como por HTTP. O firmware precisa ter ISAPI, mesmo
que não o ofereça por HTTP. Os eventos e a fala usam os canais da própria porta; os downloads e
os arquivos precisam de HTTP. É só Python, sem nenhum arquivo do SDK: o tráfego do SDK foi
lido, e foram escritos testes até a biblioteca enviar o mesmo e receber as mesmas respostas. As
leituras, as fotos, o movimento e os alarmes de um interfone foram conferidos em um DS-KD8003
(V3.7.3) real; o resto ainda não foi testado em um dispositivo real, e o log avisa.

O que só existe pelo SDK, e se o `sdk` já faz:

| Só pelo SDK | Com `sdk` |
|---|---|
| Um dispositivo que responde apenas na porta 8000 | Sim |
| Chamar uma estação interna | Sim, ainda não testado em um dispositivo real: `hik.indoor_station.ring()` |
| Um aviso, com texto e imagem, em uma estação interna | Sim, ainda não testado em um dispositivo real: `hik.indoor_station.notify()` |
| Os alarmes de um interfone na hora em que acontecem: SOS, fechadura inteligente… | Sim: `hik.door_station.alarms()` |
| O movimento de um porteiro sem fluxo de eventos | Sim: `hik.events` |
| Falar por um porteiro sem áudio bidirecional por ISAPI | Sim, ainda não testado em um dispositivo real: `hik.door_station.talk()` |

### O extra `cloud`

> [!WARNING]
> Não se sabe de ninguém que o tenha usado com uma conta real: foi testado apenas com nuvens
> simuladas. A Hikvision não documenta a API do aplicativo Hik-Connect e pode mudá-la a qualquer
> momento, e não lemos o que os termos dela dizem sobre outros programas. Use uma conta criada para
> isto, com os dispositivos compartilhados com ela, e [conte para nós](https://github.com/webysther/aio-hikvision/issues) se funcionou.

Ele alcança um dispositivo que a sua rede não alcança, com o usuário e a senha do aplicativo
Hik-Connect. `connect_cloud()` devolve o mesmo objeto que `connect()`:

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

Leituras, alterações e fotos funcionam assim. O que a própria nuvem faz fica na conta: portas,
chamadas, fotos, vídeo ao vivo, conversa e áreas de alarme com `account.at(device)`, e os toques e
alarmes com `account.messages()`:

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- Mantenha um só `CloudAccount` por conta: ele entra na primeira requisição e renova a sessão. A nuvem
  recusa uma conta que entra vezes demais.
- Quando o login pede um captcha, `CaptchaNeeded` é lançado: mostre a imagem de
  `await account.captcha()` a uma pessoa e passe o que ela leu a `await account.answer_captcha(code)`.
- Um dispositivo com "Criptografia de imagem e vídeo" ligada precisa do código de verificação da
  etiqueta: `connect_cloud(account, device, verification_code=...)`, e o mesmo em `account.at()`.
- Uma conta envia no máximo cinco requisições por segundo, divididas entre os dispositivos dela:
  conectar a um leva alguns segundos.
- Eventos (`hik.events`), downloads e arquivos precisam da rede do dispositivo.

O terceiro argumento de `CloudAccount` escolhe outro caminho. O Hik-Connect for Teams tem uma API
oficial, que usa as chaves da conta dele e só repassa XML e JSON: sem fotos, vídeo, som nem mensagens.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

Para um caminho seu, escreva uma classe que implemente `aiohikvision.CloudRoute`.

O relatório de um dispositivo assim: `python -m aiohikvision report <serial> --cloud --username <user>`,
ou, com uma conta do Teams, `--cloud europe --username <appKey>`.

## Outros projetos

### Por que mais um projeto?

| Biblioteca | O que é | Coberto |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | A biblioteca do [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) do núcleo do Home Assistant | 100% |
| [hikvision](https://github.com/fbradyirl/hikvision) | A detecção de movimento das câmeras antigas do [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) do núcleo do Home Assistant | 100% |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | A central de alarme AX PRO | 100% |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | Dispositivos pela nuvem do aplicativo Hik-Connect | 100% |

| Projeto | O que é | Coberto |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | Porteiros e estações internas: o add-on Hikvision Doorbell | 100% |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Câmeras e gravadores no Home Assistant; sem manutenção, migre para a [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | O fluxo de alertas no Home Assistant; sem manutenção, migre para a [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | Um servidor SIP para porteiros, ligado ao navegador por WebRTC | 100% |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | Fala pelo porteiro e toca arquivos nele; sem mudanças desde novembro de 2025, para falar pelo Home Assistant use a [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100% |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Campainha e portas no Home Assistant, por ISAPI | 100% |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | Interfones de 2 fios no Home Assistant, pelo SDK da Hikvision | 100% |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | O porteiro como campainha com vídeo do Apple HomeKit | 100% |

Nenhum deles basta sozinho:

![Doze projetos para Hikvision em círculos que se cruzam em parte: o maior tem 41 dos 103 recursos, e só juntando 10 projetos se tem todos](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.pt-BR.svg)

Então aconteceu o de sempre:

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="Tirinha: existem 14 padrões concorrentes; alguém cria um que atende todos os casos de uso; logo existem 15 padrões concorrentes"></a>

Com uma diferença: esta faz [o que cada um dos outros faz](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md):

![O que a aiohikvision cobre de cada projeto, em conjuntos: cada um é um círculo do tamanho dos seus recursos, inteiro dentro do da aiohikvision](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.pt-BR.svg)

[Migrar para ela](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md#migrando-para-ela) a partir de
hikvision ou hikconnect é trocar o import.

### Migrando para ela

O aiohikvision quer ser a única biblioteca de que os projetos Hikvision precisam.
Para vir de outra biblioteca, instale o extra `shim` e troque o import; o seu código continua o mesmo:

```bash
pip install "aiohikvision[shim]"
```

| Biblioteca | Antes | Depois |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

Cada substituto tem todos os métodos do original, com os mesmos nomes, argumentos, respostas e erros, e
quem faz o trabalho é o aiohikvision. A docstring de cada módulo diz em que ele difere.
Em código novo, prefira a API do aiohikvision.

## Qualidade

Mais de 4.400 testes seguram a biblioteca no lugar, e nada é lançado enquanto um destes falhar:

- **100% de cobertura.** É o mínimo, não uma meta: com 99,99% o CI falha.
- **mypy strict**, na biblioteca e nos testes dela.
- **Avisos são erros**: algo obsoleto em uma dependência derruba os testes antes de chegar a você.

## Desenvolvimento

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

Os testes nunca alcançam um dispositivo: rodam contra simulações dos medidos
(`tests/fakes`), com respostas anonimizadas. Para tentar um real, copie `.env.example` para `.env`
(o git o ignora), preencha o endereço e a conta dele e execute `uv run pytest -m device -s`:
esses testes só leem (qualquer requisição que poderia alterar o dispositivo falha antes de sair) e
mostram o que mediram. Os exemplos acima leem as mesmas variáveis: `set -a; . ./.env; set +a`
as exporta para o seu shell.
