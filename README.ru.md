<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · **Русский** · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![тесты: 4400+](https://img.shields.io/badge/тесты-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#качество)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

Библиотека для Hikvision: все устройства и протоколы, без компромиссов.

```sh
pip install "aiohikvision[all]"
```

| Что на ней построено                                                                                 | В Home Assistant                                              |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------------- |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | Камеры, регистраторы и вызывные панели                        |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | Виртуальная абонентская панель для вызывной панели            |

Она также покрывает [все функции более чем 10 проектов](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#зачем-ещё-один-проект).

## Содержание

- [До чего она достаёт](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#до-чего-она-достаёт)
- [Первые шаги](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#первые-шаги)
  - [Снимок и поток](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#снимок-и-поток)
  - [Что оно поддерживает](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#что-оно-поддерживает)
  - [Его события](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#его-события)
  - [Что оно переключает](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#что-оно-переключает)
  - [Видео в реальном времени](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#видео-в-реальном-времени)
- [Вызывные панели](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#вызывные-панели)
  - [Двери и динамик](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#двери-и-динамик)
  - [Её вызовы по SIP](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#её-вызовы-по-sip)
- [Помогите нам поддержать ваше устройство](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#помогите-нам-поддержать-ваше-устройство)
- [Когда что-то не работает](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#когда-что-то-не-работает)
- [Углубляемся](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#углубляемся)
  - [Три уровня](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#три-уровня)
  - [Чем различаются устройства](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#чем-различаются-устройства)
- [Всё, что оно умеет](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#всё-что-оно-умеет)
  - [Устройство: `hik`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#устройство-hik)
  - [Камера: `hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#камера-hikcamera)
  - [События: `hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#события-hikevents)
  - [Вызывная панель: `hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#вызывная-панель-hikdoor_station)
  - [Абонентская панель: `hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#абонентская-панель-hikindoor_station)
  - [Охранная панель: `hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#охранная-панель-hikalarm_panel)
  - [Через облако: `[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#через-облако-cloud)
  - [Вызовы по SIP: `[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#вызовы-по-sip-sip)
  - [Видео в реальном времени: `[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#видео-в-реальном-времени-rtsp)
  - [Уровень 2: `hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#уровень-2-hikdevice)
  - [Ошибки](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#ошибки)
- [Extras](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#extras)
  - [Extra `cgi`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#extra-cgi)
  - [Extra `sdk`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#extra-sdk)
  - [Extra `cloud`](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#extra-cloud)
- [Другие проекты](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#другие-проекты)
  - [Зачем ещё один проект?](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#зачем-ещё-один-проект)
  - [Переход на неё](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#переход-на-неё)
- [Качество](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#качество)
- [Разработка](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#разработка)

## До чего она достаёт

| Устройство | | Что вы получаете |
|---|---|---|
| [Камеры](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | снимки, видео в реальном времени, записи, детекторы, PTZ; подсчёт людей, лица, номера машин, температура |
| [Регистраторы](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | то же для каждой записываемой камеры, его диски и камеры, до которых он достаёт |
| [Вызывные панели](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | двери, вызовы, разговор, люди, карты и пароли, сенсорный экран, весь видеодомофон |
| [Абонентские панели](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | её сцена, охрана, реле и вызовы; позвонить на неё и показать сообщение на её экране |
| [Контроль доступа](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | отпечатки, лица, считыватели карт, недельные планы дверей и людей |
| [Охранные панели AX PRO](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | её разделы и зоны, постановка и снятие с охраны, обход зон |

Каждый вид подробно: как библиотека его распознаёт, полученные отчёты и что ещё неизвестно: [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>Протестированные устройства (82)</summary>

| Устройство | Модель | Прошивка | Протестировано |
|---|---|---|---|
| Камеры | DS-2CD1047G3H-LIU | V5.11.0 | Частично |
| Камеры | DS-2CD1343G2-LIU | V5.8.10 | Частично |
| Камеры | DS-2CD1643G2-LIZSU | V5.8.10 | Частично |
| Камеры | DS-2CD20126G3-IUY | V5.8.3 | Да |
| Камеры | DS-2CD2023G2-IU | V5.7.0 | Да |
| Камеры | DS-2CD2046G2-IU | V5.7.17 | Частично |
| Камеры | DS-2CD2132F-IS | V5.2.5 | Частично |
| Камеры | DS-2CD2146G2-ISU | V5.7.17 | Частично |
| Камеры | DS-2CD2187G3-LIS2UY | V5.8.40 | Да |
| Камеры | DS-2CD2346G2-ISU/SL | V5.7.23 | Да |
| Камеры | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | Частично |
| Камеры | DS-2CD2347G3-LIY | V5.8.13 | Частично |
| Камеры | DS-2CD2366G2-ISU/SL | V5.7.13 | Частично |
| Камеры | DS-2CD2386G2-ISU/SL | V5.7.18 | Частично |
| Камеры | DS-2CD2387G2P-LSU/SL | V5.7.20 | Да |
| Камеры | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Да |
| Камеры | DS-2CD2425FWD-IW | V5.5.5 | Частично |
| Камеры | DS-2CD2443G0-IW | V5.6.5 | Частично |
| Камеры | DS-2CD2532F-IWS | V5.2.0 | Частично |
| Камеры | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Да |
| Камеры | DS-2CD2T47G1-L | V5.6.820 | Частично |
| Камеры | DS-2CD2T87G2-L | V5.7.23 | Да |
| Камеры | DS-2CD4A26FWD-IZS/P | V5.4.7 | Частично |
| Камеры | DS-I253M(C) | V5.7.3 | Да |
| Камеры | DS-2DE3A400BW-DE | V5.8.0 | Частично |
| Камеры | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | Да |
| Камеры | DS-2SC3Q140MY-TE | V5.7.12 | Частично |
| Камеры | DS-2SE4C425MWG-E/26 | V5.8.1 | Частично |
| Камеры | PTZ-N4MP-P | V5.8.1 | Частично |
| Камеры | DS-2TD1228-2/QA | V5.5.98 | Частично |
| Регистраторы | DS-7104HQHI-K1 | V3.5.37 | Да |
| Регистраторы | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | Частично |
| Регистраторы | DS-7108N-SN/P | V3.0.13 | Частично |
| Регистраторы | DS-7208HQHI-K1 | V4.20.000 | Частично |
| Регистраторы | DS-7208HQHI-K1/E | V4.30.210 | Частично |
| Регистраторы | DS-7608NI-E2/A | V3.4.92 | Частично |
| Регистраторы | DS-7608NI-I2 | V4.31.108 | Частично |
| Регистраторы | DS-7608NI-I2/8P | V4.50.015 | Частично |
| Регистраторы | DS-7608NI-K1/8P | V4.75.206 | Частично |
| Регистраторы | DS-7608NI-K2 | V4.32.115 | Частично |
| Регистраторы | DS-7608NI-Q2/8P | V4.75.200 | Частично |
| Регистраторы | DS-7608NXI-I2/8P/4S | V4.1.18 | Да |
| Регистраторы | DS-7608NXI-I2/8P/S | V5.04.066 | Да |
| Регистраторы | DS-7608NXI-K2/8P | V4.76.015 | Частично |
| Регистраторы | DS-7616NI-E2/16P | V3.4.96 | Частично |
| Регистраторы | DS-7616NI-K2 | V4.74.210 | Частично |
| Регистраторы | DS-7616NI-M2/16P | V4.61.430 | Частично |
| Регистраторы | DS-7616NI-Q2/16P | V4.30.097 | Частично |
| Регистраторы | DS-7616NXI-K2 | V4.76.005 | Частично |
| Регистраторы | DS-7616NXI-K2(D) | V4.84.100 | Частично |
| Регистраторы | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | Частично |
| Регистраторы | DS-7932N-Z4/X(B) | V4.84.000 | Частично |
| Регистраторы | ERI-K104-P4 | V3.4.100 | Частично |
| Регистраторы | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | Частично |
| Регистраторы | HWN-4108MH | V4.32.110 | Частично |
| Регистраторы | iDS-7204HUHI-M1/E | V4.75.011 | Частично |
| Регистраторы | iDS-7204HUHI-M1/FA/A | V4.26.120 | Частично |
| Регистраторы | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | Частично |
| Регистраторы | iDS-7208HUHI-M1/S | V4.26.131 | Частично |
| Регистраторы | N46PCK | V4.30.216 | Частично |
| Регистраторы | NVR-104MH-C/4P | V4.83.006 | Частично |
| Вызывные панели | DS-KD-TDM | V1.0.3 | Да |
| Вызывные панели | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | Да |
| Вызывные панели | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | Да |
| Вызывные панели | DS-KV6113-WPE1(C) | V2.2.65 | Да |
| Вызывные панели | DS-KV8213-WME1(C) | V2.2.77 | Частично |
| Вызывные панели | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | Частично |
| Вызывные панели | VDM10-VM-POE-2.0 | V3.7.1 | Частично |
| Абонентские панели | DS-KH6320-WTE1 | V2.2.20 | Частично |
| Абонентские панели | DS-KH8301-WT | V1.5.1 | Частично |
| Охранные панели AX PRO | DS-PHA20-P | V1.3.2 | Частично |
| Охранные панели AX PRO | DS-PWA32-HG | V1.0.8 | Частично |
| Охранные панели AX PRO | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | Частично |
| Охранные панели AX PRO | DS-PWA48-M-WB | V1.2.51 | Частично |
| Охранные панели AX PRO | DS-PWA64-L-WE | V1.2.9 | Частично |
| Охранные панели AX PRO | DS-PWA96-M-WB/12V | V1.2.8 | Частично |
| Охранные панели AX PRO | DS-PWA96-M-WE | V1.2.9 | Частично |
| Охранные панели AX PRO | DS-PWA96-M2H-WE | V1.2.88 | Частично |
| Контроль доступа | DS-K1T341AM | V3.2.30 | Частично |
| Контроль доступа | DS-K1T341M | V3.2.30 | Частично |
| Контроль доступа | DS-K1T342MFWX | V3.16.1 | Частично |
| Контроль доступа | DS-K1T343MWX | V3.14.0 | Частично |

Откуда каждое: [Протестированные устройства](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| Путь | Extra | Для чего |
|---|---|---|
| HTTP и HTTPS (ISAPI) | `isapi` | всё, кроме вызовов и видео в реальном времени |
| HTTP с путями, которые были до ISAPI (CGI) | `cgi` | старые камеры без ISAPI: видео, изображение, PTZ, детектор движения и события |
| RTSP | `rtsp` | видео в реальном времени для браузеров |
| SIP и RTP | `sip` | вызовы вызывных панелей |
| Порт 8000, порт SDK Hikvision, без самого SDK | `sdk` | устройства, до которых ISAPI не достаёт по HTTP, звонки и сообщения |
| Облако Hikvision, с учётной записью приложения Hik-Connect | `cloud` | устройства вне вашей сети |

Она не поддерживает ONVIF, ISUP (EHome) и [PSIA](#extra-cgi) и не ищет устройства в сети (SADP). Часть её никогда не проверялась на настоящем устройстве: [помогите нам поддержать ваше](#помогите-нам-поддержать-ваше-устройство).

## Первые шаги

Подключитесь и спросите устройство, что оно такое:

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

`connect` один раз читает устройство, только запросами GET: на нём ничего не меняется.
Всё дальнейшее начинается с `hik`; каждая функция перечислена в
[Everything it does](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#всё-что-оно-умеет).

### Снимок и поток

<details>
<summary>Пример</summary>

Каждая камера устройства делает снимок и выдаёт свой RTSP-адрес:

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

Оба берут основной поток; `camera.snapshot(StreamKind.SUB)` берёт дополнительный поток,
снимок меньшего размера. У камеры или вызывной панели одна камера, `hik.camera`; у
регистратора по одной на канал, `hik.cameras`. `await hik.channels()` говорит, откуда
берётся каждая: камера, до которой дотягивается регистратор (`channel.name`, а
`channel.online` сейчас), или собственная камера устройства (`channel.local`).

</details>

### Что оно поддерживает

<details>
<summary>Пример</summary>

`hik.kind` говорит, чем является устройство, а `hik.supports` что оно умеет:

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

`None` в `Supports` означает, что устройство этого не сообщило.

</details>

### Его события

<details>
<summary>Пример</summary>

`hik.events` говорит, о каких событиях уведомляет устройство, и следит за ними, пока они
включаются и выключаются:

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

Событие, которое устройство перестаёт присылать, выключается через 5 секунд: многие
вообще не сообщают, когда заканчиваются. Интеграция запускает `hik.events.run()` отдельной
задачей и подписывает каждую сущность, `hik.events.subscribe(entity.update, source)`,
которая затем читает `hik.events.state(source)`. У устройства без событий `hik.events`
равно None.

На некоторых устройствах поток тревог обслуживает одного клиента за раз (вызывная панель,
поток которой занят регистратором, отказывает остальным). Такое устройство может также
отправлять свои события на хост уведомлений:
`hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))` направляет один из
его слотов на сервер и считывает его обратно, а сервер передаёт каждое сообщение в
`hik.events.push(body, content_type)`, который меняет те же состояния и уведомляет тех же
подписчиков, с потоком или без него.

</details>

### Что оно переключает

<details>
<summary>Пример</summary>

Камера сообщает, какие детекции она выполняет, и переключает их; устройство перечисляет
свои тревожные входы и релейные выходы:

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

`await hik.io_states()` говорит, какие входы в тревоге и какие выходы включены,
`await hik.disks()` на что устройство записывает, а `await hik.reboot()` перезапускает его.
У камеры есть также записи (`recorded_days()`, `recordings(start, end)`,
`download()`), настройки изображения в том виде, как их описывают её возможности
(`image()`, `set_image()`), маска приватности и PTZ (`presets()`, `goto()`, `move()`,
`stop()`, а `step()` чтобы слегка подвинуть).

</details>

### Видео в реальном времени

<details>
<summary>Пример</summary>

`camera.live()` воспроизводит поток по RTSP (с помощью [PyAV](https://pyav.basswood-io.com/),
того FFmpeg, который Home Assistant уже поставляет) и передаёт его дальше недекодированным,
в том виде, в каком его принимают декодеры
[WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) браузера:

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

Передавайте их браузеру по мере поступления: `DecoderConfig` это
`decoder.configure({codec})`, а каждый `VideoChunk` это `EncodedVideoChunk` (`type`
ключевой или разностный, `timestamp` в микросекундах, `data` в Annex B). Воспроизводится
любой кодек камеры, который декодирует браузер: H.264, H.265 (там, где браузер его
декодирует: спросите `VideoDecoder.isConfigSupported`) и MJPEG, чьи фрагменты это
JPEG-картинки (кодек `jpeg`). `live(audio=True)` добавляет звук: `AudioConfig`, затем
`AudioChunk` для `AudioDecoder` (G.711, AAC или Opus).

Зрители потока делят одну RTSP-сессию, которая заканчивается через 10 секунд после ухода
последнего: устройство обслуживает лишь несколько. Новый зритель начинает сразу, с
последней ключевой картинки.
`python -m aiohikvision live <address>` воспроизводит поток 10 секунд из терминала и
сообщает, как он пришёл: его кодек, сколько ждали первую картинку, число картинок в секунду.

</details>

## Вызывные панели

### Двери и динамик

У вызывной панели есть `hik.door_station`: он открывает двери, сообщает, что есть у
панели, и воспроизводит звук через её динамик вне вызова:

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

`await door.read_overview()` читает то, что показывает главная страница её веб-интерфейса:
её персон, карты, отпечатки пальцев и записи журнала доступа, каждое как
`Capacity(used, total)`; подключена ли её проводная сеть и в сети ли она в Hik-Connect; а
также связанные с ней вызывные и абонентские панели, `LinkedDevices(online, offline)`.
То, на что она не отвечает, равно None.

`door.people` хранит персон, которых она пропускает, и их карты: читайте их, добавляйте
или меняйте персону (её двери и когда она может их открывать), выдавайте или забирайте
карту. Имена, номера карт и пароли это персональные данные: библиотека никогда не
записывает их в журнал и не возвращает пароль. `set_door_password()` задаёт один из её 16
общих паролей дверей, которые открывают замок с её клавиатуры; уже заданный пароль
сначала удаляется через `remove_door_passwords()`, которую вызывная панель принимает
только с паролем учётной записи, как этого требует её веб-страница.

### Её вызовы по SIP

Вызывная панель звонит по SIP (`pip install "aiohikvision[sip]"`): библиотека это
сервер её VoIP-линии и отвечает на вызовы, отклоняет их или завершает
([почему SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)):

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

Во время отвеченного вызова `call.push(frame)` отправляет ваш микрофон на панель (G.711, в
пакетах её профиля), а `CallServer(on_audio=...)` передаёт дальше звук панели
([почему](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
`rtp_parser` выбирает, чем читать её RTP: `RtpParser.STDLIB` (по умолчанию, стандартная
библиотека) или `RtpParser.AIORTC` (парсер aiortc, с extra `video`). Их значения это
строки, так что приложение может предложить выбор как опцию.
Чтобы получать H.264-картинку панели по этому вызову вместо RTSP, задайте
`video=VideoAnswer.RECEIVE` (каждый вызов) или отвечайте через `answer(call_id,
video=VideoAnswer.RECEIVE)` (этот вызов) и выберите, чем её принимать:
`video_source=VideoSource.AIORTC` (по умолчанию, extra `video`) или `VideoSource.PYAV`
(только PyAV, extra `rtsp`). Читайте её через `async with call.watch() as view`, как
зритель `LiveHub` (`DecoderConfig`, затем `VideoChunk` с последней ключевой картинки, с
завершением вместе с вызовом), или забирайте каждый элемент через `on_video(call, item)`.
Видео, которое не удалось запустить, оставляет вызов отвеченным без него
(`call.receives_video`).

`CallServer(rtp_ports=range(40000, 40100))` держит вызовы на этих портах UDP, для контейнера без сети
хоста. `Registrar(passwords={"100": "…"})` спрашивает у вызывной панели пароль её линии. А `CallHistory`
хранит вызовы последних дней в файле:

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # сначала последний; старше 30 дней удаляются
    print(past.started_at, past.caller, past.outcome)  # отвечен, отклонён или пропущен
```

Чтобы страница слышала панель и говорила с ней через WebRTC, `BrowserSound` (extra `webrtc`) отвечает на
её предложение. Звук остаётся G.711 панели; ни один сервер вне вашей сети не опрашивается:

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # SDP из RTCPeerConnection страницы и то, что вернуть ей
browser.play(sound)  # каждый фрагмент из on_audio
```

И наоборот, сервер вызовов может быть внутренним номером другого SIP-сервера, и вызовы оттуда звонят
так же. Вызывная панель остаётся как есть, а абонентская панель Hikvision тоже продолжает звонить:

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # номер 5 абонентской панели
extension = calls.register(ExtensionAccount(server, "200", password))  # Asterisk, FreePBX, VoIP Stack
```

`extension.state` говорит, принял ли его сервер. Абонентские панели требуют сначала добавить на них
этот номер; проверено на имитации, на настоящей панели ещё нет.

`scripts/door_server.py` запускает библиотеку как сервер настоящей вызывной панели, из
терминала. Что делает вызывная панель, по измерениям, описано в
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured):
направьте её VoIP-линию на ваш сервер и задайте для её SIP-звука только G.711.

## Помогите нам поддержать ваше устройство

Составьте отчёт о вашем устройстве и пришлите его нам:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

Он спрашивает пароль, выводит, что библиотека понимает про устройство, и записывает
файл. В файле ответы устройства, **анонимизированные** (без учётной записи, адреса,
серийного номера и имён), а строки, помеченные `!`, это то, чего библиотеке для него не
хватает. Прочитайте его,
затем [откройте отчёт об устройстве](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
и приложите файл: он станет тестом и поддержкой вашей модели.

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
рассказывает, что известно о каждом виде устройств и к чему привёл каждый отчёт.

Чтобы получить журнал отладки, включите логгер `aiohikvision`:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

Он один раз сообщает, как устройство было распознано, его потоки и каждый запрос,
который не удался, и ничего о запросах, которые прошли.

## Когда что-то не работает

Hikvision выпускает гораздо больше устройств, чем есть у нас. Часть того, что aiohikvision
записывает, следует документации Hikvision и ни разу не проверялась на настоящем устройстве: журнал
сообщает об этом при первом использовании. Остальное ещё не написано и вызывает `NotImplementedYet`,
где сказано, чего не хватает. Вы можете это изменить, начиная с самого простого:

- **[Пришлите отчёт о вашем устройстве](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#помогите-нам-поддержать-ваше-устройство).** Строки, помеченные `+`, это то, что ваше
  устройство предлагает, а aiohikvision пока не умеет: скажите, какие из них вам нужны.
- **Скажите, сработало ли**, когда журнал сообщает, что что-то ни разу не проверялось: это минута, и
  предупреждение исчезнет для всех.
- **Проверьте бета-версию.** Мы её пишем, вы говорите, заработала ли она.
- **Одолжите или подарите устройство**, пусть даже старое или с неисправной деталью. Напишите об
  этом в issue, без вашего адреса: как его отправить, договоримся лично.

## Углубляемся

### Три уровня

Библиотека построена на трёх уровнях, как конструкции
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). Каждый уровень состоит
из нижнего, отвечает на больше вопросов меньшим кодом и менее гибок; когда одного
уровня не хватает, спускайтесь вниз:

| Уровень | Что | Путь вниз |
|---|---|---|
| 3 | `aiohikvision.connect()` → `Hikvision`, `Camera`, `Supports`: вопросы, которые задаёт интеграция | `hik.device` |
| 2 | `Device`: идентичность, возможности, правила каждой модели и прошивки, по одному сервису на домен (`device.streaming`) | `device.link` |
| 1 | `IsapiLink` и парсеры: по одному документу ISAPI, целиком | |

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

### Чем различаются устройства

Устройства различаются по модели и по прошивке одной и той же модели: DS-KD8003
воспроизводит звук вызова замедленно, если каждый RTP-пакет не несёт 40 мс. Каждое
различие это поведение, заданное правилами модели и прошивки (`KNOWN_RULES`, у каждого
указано, где оно встретилось).

![Что делает большинство устройств Hikvision, в виде линий, и где каждая прошивка их разрывает: 7 устройств, все разные, три из них с одной и той же V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.ru.svg)

Где замечено каждое, без устройства и без extra: одно из устройств измерила эта
библиотека, об остальных сообщили другие проекты:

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

Для устройства, которого библиотека ещё не знает,
задайте свои правила:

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

`overrides=BehaviourPatch(...)` главнее любого правила.

## Всё, что оно умеет

Каждая функция, по тому, к чему она относится. Помеченные *write* меняют устройство и
считывают записанное обратно.

### Устройство: `hik`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | Подключается и один раз читает устройство, только GET; выход из блока закрывает его. Параметры: `session=` (сессия aiohttp), `port=`, `https=`, `ssl_context=`, `trusted=`, `session_login=`, `allow_basic_over_http=`, `rtsp_port=`, `rules=`, `overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | Кто это; `id` стабилен, для уникальных ID |
| `hik.kind` | `Kind.CAMERA`, `RECORDER`, `DOOR_STATION`, `INDOOR_STATION` или `OTHER` |
| `hik.supports` | Что оно умеет: снимок, потоковая передача, события, умные функции, PTZ, двусторонний звук, домофон, двери, праздники, входы, выходы (None там, где оно не сообщает) |
| `hik.cameras`, `hik.camera` | Его камеры, по одной на канал; `camera` первая |
| `await hik.channels()` | Откуда берётся каждая камера: у регистратора (`name`, `online` сейчас) или собственная (`local`) |
| `hik.events` | Его события (ниже); None, если их нет |
| `hik.ports` | Его тревожные входы и релейные выходы, а также камер регистратора |
| `await hik.io_states()` | Находится ли каждый вход в тревоге и включён ли каждый выход |
| `await hik.set_output(port, on=)` | Включает или выключает релейный выход (*write*) |
| `await hik.disks()` | Диски или NAS, на которые оно записывает: состояние, ёмкость, свободное место |
| `await hik.reboot()` | Перезапускает его (*write*): недоступно минуту-две |
| `hik.door_station` | Его двери, настройки и динамик (ниже), если это вызывная панель |
| `hik.indoor_station` | Её сцена, охрана, реле и вызовы (ниже), если это абонентская панель |
| `hik.alarm_panel` | Её разделы и зоны (ниже), если это охранная панель AX PRO |
| `await hik.report()` | Что это и что оно отвечает, анонимизированно, для отчёта об устройстве |
| `await hik.check()` | Спрашивает, кто это: выбрасывает ошибку устройства, которое не работает или отвергает учётную запись |
| `hik.device` | Уровень 2 (ниже) |

</details>

### Камера: `hik.camera`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `await camera.snapshot(stream)` | JPEG сейчас, основного потока, если не `StreamKind.SUB` или id потока |
| `await camera.stream_url(stream, credentials=)` | Её RTSP-адрес, на порту, который сообщает устройство; `credentials=False`, чтобы записать его в журнал |
| `camera.main`, `camera.sub` | Её потоки, если устройство их перечисляет |
| `camera.live(stream, audio=)` | Зритель живого потока для WebCodecs (`[rtsp]`), общий с другими зрителями |
| `await camera.detections()` | Каждая детекция, которую она выполняет (`Detection.MOTION`, `LINE_CROSSING`, `INTRUSION`, `FACE`, `PIR`…), и включена ли она |
| `await camera.switch(detection, on=)` | Включает или выключает детекцию, сохраняя её настройки (*write*) |
| `await camera.recorded_days(year, month)` | Дни месяца с записями |
| `await camera.recordings(start, end)` | Записи, пересекающиеся с периодом, самые старые первыми |
| `camera.download(recording)` | Записанный файл, по частям (`async for`) |
| `await camera.image()` | Каждая настройка её изображения, с диапазоном или вариантами и значением |
| `await camera.set_image(setting, value)` | Меняет одну настройку изображения (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | Включена ли её маска приватности; включает или выключает её (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | Тексты, которые она пишет поверх изображения; меняет один, записывая только то, что изменилось (*write*) |
| `await camera.presets()`, `goto(preset)` | Её пресеты PTZ; поворачивает к одному из них |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | Движется до `stop()`, каждая скорость от -100 до 100 |
| `await camera.step(direction)` | Сдвигает на один шаг: `pan_left`, `tilt_up`, `zoom_in`… |

</details>

### События: `hik.events`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `events.sources` | События, о которых оно уведомляет: `EventSource(type, channel)` и `source.kind` (`motion` для `vmd`) |
| `async for source, state in events.watch()` | Каждое событие, которое включается или выключается, пока работает поток тревог |
| `await events.run()` | Держит поток тревог открытым до отмены, для подписчиков |
| `events.subscribe(callback, source)` | Вызывает, когда меняется источник (любой, если None); возвращает отписку |
| `events.state(source)` | Как обстоят дела: `active`, `changed`, `count`; событие, которое оно перестаёт присылать, выключается через 5 с |
| `events.push(body, content_type)` | Принимает уведомление, которое устройство отправило на хост уведомлений, как это сделал бы поток |

</details>

### Вызывная панель: `hik.door_station`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `door.info` | Что у неё есть: `doors`, `locks`, `door_name(door)`, `inputs`, `outputs`, `call_buttons`, `sub_modules`, `talk` |
| `await door.open_door(door)` | Открывает дверь: импульс на её замок (*write*); `NotALock`, если её выход ничего не приводит в действие |
| `await door.hold_door_open(door, held=)` | Удерживает дверь открытой или возвращает её в обычный режим (*write*) |
| `await door.read_door_modes()` | Следует ли каждая дверь за своим замком или удерживается |
| `await door.call_status()` | Свободна, звонит или в вызове |
| `async for ring in door.rings()` | Каждый звонок, когда он начинается, затем принят он или пропущен, только по состоянию вызова: для вызывной панели, которая звонит на другую абонентскую панель |
| `await door.talk(on_end, on_sound=)` | Открывает её динамик вне вызова (двусторонний звук ISAPI): `send()`, `play()`, `close()`; с `on_sound=` передаёт то, что тем временем слышит её микрофон |
| `await door.read_settings()`, `read_setting_values(settings)` | Настройки, которые она предлагает (громкость, время открытия двери и имя, изображение, голосовая подсказка, потоки, экран…), и их значения |
| `await door.write_setting(setting, value)` | Меняет одну из них (*write*) |
| `await door.read_inputs()`, `read_outputs()` | Что считывают её входы и что приводят в действие её выходы |
| `await door.read_access_events()` | Что рассказывает её журнал доступа с последнего чтения: как открывались двери, её тревоги |
| `await door.read_overview()` | Главная страница её веб-интерфейса: персоны, карты, отпечатки пальцев, записи журнала (`Capacity`), сеть, связанные устройства |
| `door.people` | Персоны, которых она пропускает, и их карты: `persons()`, `person(no)`, `cards()`, `card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | Добавляет или меняет персону, удаляет одну вместе с её картами (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | Карты персоны (*write*) |
| `await door.read_door_passwords()` | Какие из её паролей дверей заданы (но не каковы они) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | Задаёт ещё не заданный общий пароль двери, удаляет некоторые (*write*) |
| `await door.read_caller()` | Устройство вызова: здание, блок, этаж, зона, номер, тип |
| `await door.read_clock()` | Время, которое оно хранит |
| `await door.read_health()` | Её CPU и сколько клиентов получают от неё поток |
| `await door.read_video_clients()` | Кто занимает её видеосеансы: адрес каждого |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | SIP-сервер, на котором регистрируется её VoIP-линия; направляет её на ваш (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | Звонит ли VoIP-линия первой; делает так, чтобы звонила (*write*) |
| `await door.read_p2p()` | Звонят ли её VoIP-линии по P2P вместо регистрации |
| `door.voip` | Учётная запись каждой SIP-линии, на любом сервере или АТС: `register(VoipAccount(server=…, number=…, password=…))`, `wait_registered()`, `lines()`, `limits()`; номера, на которые она звонит по P2P; её кодеки (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | Тон, который слышит посетитель, пока идёт вызов, и каким он может быть |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | Импортирует WAV как этот тон или удаляет его (*write*) |
| `door.screen` | Её сенсорный экран: `pictures()`, `add_picture()`, `remove_picture()`, `program()`, `show()`, `text()`, `set_text()`, `limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | Остальное в видеодомофоне: её место и связи, кнопки вызова, номера, на которые она звонит, лифты |
| `async with door.alarms() as alarms` | Каждая тревога, когда она происходит, только через порт 8000 (`[sdk]`) |

</details>

### Абонентская панель: `hik.indoor_station`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `indoor.info` | Что у неё есть: сцены, реле и команды вызова |
| `await indoor.read_scene()`, `set_scene(scene)` | Сцена дома (`Scene.HOME`, `OUT`…); меняет её (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | Включена ли её охрана; включает или выключает (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | Её реле; переключает одно (*write*) |
| `await indoor.call_status()` | Свободна, звонит или в разговоре |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | Отвечает на её вызов, отклоняет или завершает его (*write*) |
| `await indoor.open_door(door)` | Открывает дверь её вызывной панели (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | Звонит на неё и сообщает, что делают в доме, только через порт 8000 (`[sdk]`, *write*) |
| `await indoor.notify(title, text, picture=)` | Показывает сообщение на её экране, только через порт 8000 (`[sdk]`, *write*) |

</details>

### Охранная панель: `hik.alarm_panel`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `await panel.status()` | Всё её состояние, с периферией и батареями |
| `await panel.partitions()` | Каждый раздел: на охране ли он, как, и есть ли тревога |
| `await panel.zones()` | Каждая зона: её датчик, на охране ли она, в обходе или в тревоге |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | Ставит на охрану раздел или все, без людей или с людьми внутри (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | Снимает с охраны; сбрасывает тревоги (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | Исключает зону из постановки; снова следит за ней (*write*) |

</details>

### Через облако: `[cloud]`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | Учётная запись приложения Hik-Connect; `route=` выбирает другой путь |
| `await account.devices()` | Её устройства: имя, модель, серийный номер, в сети ли каждое |
| `async with aiohikvision.connect_cloud(account, device) as hik` | Устройство, с тем же объектом, что и `connect()` |
| `account.at(device)` | Что облако делает с устройством: `open_door()`, `snapshot()`, `live()`, `talk()`, `read_call()`, `answer_call()`, `reject_call()`, `hang_up()`, `cameras()`, `areas` |
| `async for message in account.messages()` | Звонки, тревоги и пропавшие из сети устройства, когда это происходит |

</details>

### Вызовы по SIP: `[sip]`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | UDP-порт, слышащий только известные ему вызывные панели; `on_dropped` получает адрес каждой другой датаграммы (панель за NAT роутера) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | Сервер VoIP-линии вызывной панели: принимает звонки, отвечает, отклоняет и завершает по команде, на указанных вами портах (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | Слушает; завершает и отклоняет всё и останавливается |
| `await calls.answer(call_id, video=)` | Отвечает на звонящий вызов (200 OK) |
| `await calls.reject(call_id, code)` | Отклоняет его; с 486 панель показывает «занято» |
| `await calls.hangup(call_id)` | Завершает отвеченный вызов (BYE) |
| `calls.current(door)` | Незавершённый вызов вызывной панели |
| `calls.register(account, on_change=)` | Делает его внутренним номером другого SIP-сервера, в том числе абонентской панели: её вызовы звонят здесь; `unregister(extension)` снимает регистрацию |
| `calls.send_digit(call_id, "#")` | Нажимает клавишу телефона во время отвеченного вызова: `#` просит абонентскую панель открыть дверь |
| `call.state`, `end_reason` | `CallState.RINGING`, `ANSWERED`, `ENDED`; почему он завершился (`EndReason`) |
| `call.push(frame)` | Отправляет на панель 20-мс кадр G.711 с микрофона (`[rtp]`) |
| `call.watch()` | Зритель видео панели по вызову, как у `camera.live()` |
| `Registrar(passwords=)` | Принимает REGISTER вызывных панелей: `registration(host)`; с `passwords=` спрашивает у каждой линии её пароль |
| `CallHistory(path, keep=, picture=)` | Вызовы последних дней в файле SQLite, со снимком каждого: `calls()`, `picture(id)`, `remove(id)`, `clear()`; его `take` служит `on_change` для `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | Звук панели в браузере через WebRTC, в обе стороны: `answer(offer)`, `play(sound)`, `close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | Как вызывной панели нужен её звук (40-мс пакеты на DS-KD8003) |

</details>

### Видео в реальном времени: `[rtsp]`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `async with camera.live() as view` | Присоединяется к сессии потока; `async for` выдаёт `DecoderConfig`, затем `VideoChunk` с последней ключевой картинки |
| `live(audio=True)` | Добавляет `AudioConfig` и `AudioChunk` (G.711, AAC, Opus) |
| `hik.hub`, `LiveHub` | Сессии устройства, одна RTSP-сессия на поток, заканчивается через 10 с после последнего зрителя |

</details>

### Уровень 2: `hik.device`

<details>
<summary>Функции</summary>

| | Что делает |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | Кто это полностью; что оно говорит, что умеет (`support(Domain.PTZ)`); как оно ведёт себя там, где устройства различаются |
| `device.system` | `clock()`, `holidays()`, `set_holiday()`, `protocols()`, `proxy_channels()`, `reboot()` |
| `device.streaming` | `streams()`, `snapshot(stream, width=, height=)`, `rtsp_url()`, `sessions()` |
| `device.events` | `sources()`, `alarm_servers()`, `set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()`, `states()`, `switch()`, `armed()`, `arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | По одному сервису на домен; None там, где у устройства его нет |
| `device.areas`, `schedules`, `overlays` | Куда смотрят детекторы камеры, в какие часы недели они включены, и дата и имя поверх изображения |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | Что камера считает, распознаёт и измеряет: людей, очереди, лица, номера машин (и шлагбаумы), температуру |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | Что и когда записывается, камеры, до которых достаёт регистратор, журнал устройства, его сеть и учётные записи |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | Недельные планы дверей и людей, отпечатки и лица, считыватели карт; как настроена охранная панель |
| `device.link` | Уровень 1: `read_xml()`, `read_json()`, `read_text()`, `read_bytes()`, `write_xml()`, `call()` |
| `device.report()`, `summary()` | Анонимизированный отчёт; как оно было распознано, для журнала |

</details>

### Ошибки

<details>
<summary>Все ошибки</summary>

Каждая ошибка это `HikvisionError`:

| | Когда |
|---|---|
| `BadCredentials` | Устройство отвергло учётную запись после нового запроса аутентификации |
| `LockedOut` | Оно заблокировало учётную запись или наш адрес; библиотека останавливается, не доходя до этого |
| `Forbidden` | У учётной записи нет привилегии |
| `Unreachable` | Нет соединения или нет ответа вовремя |
| `SdkPortOnly` | Не отвечает по HTTP, но порт 8000 отвечает: подключайтесь с `sdk=True`. Это `Unreachable` |
| `Unsupported` | Нет на этом устройстве или прошивке |
| `DeviceRejected` | Оно поняло и отказало (неверное значение, занято); `VerifyMismatch`, когда при чтении обратно значение другое, `PictureRefused` для картинки экрана, `NoCall`, когда оно сообщает, что у него нет вызова, чтобы ответить, отклонить или завершить его |
| `InsecureAuth` | Оно требует аутентификацию, которая раскрыла бы пароль (Basic по обычному HTTP) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | Не устройство ISAPI; не вызывная панель; дверь, выход которой не приводит в действие замок |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | Поток не удалось открыть; учётная запись отвергнута; не осталось видеосессий; нет кодека, который декодирует браузер |
| `MissingExtra` | Часть используется без своего extra (также `ImportError`) |
| `NotImplementedYet` | aiohikvision этого пока не умеет; ничего не отправлено |
| `CaptchaNeeded`, `VerificationCodeNeeded` | Облако просит капчу (это `BadCredentials`); код проверки зашифрованного устройства не указан или неверен |

`CallError` (команда для вызова, которого нет или который не в том состоянии) и
`TalkError` (динамик не удалось открыть) приходят от вызовов и разговора.

`python -m aiohikvision report <address>` и `live <address>` делают то же из терминала.

</details>

## Extras

Каждая часть это extra; установка по умолчанию не имеет зависимостей, а часть, используемая
без своего extra, выбрасывает `MissingExtra`, где сказано, что установить.

| Extra | Устанавливает | Для чего |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | устройства по ISAPI: всё выше, кроме вызовов |
| `rtsp` | av (PyAV) | видео в реальном времени (`camera.live()`, `LiveHub`); видео вызова, читаемое через PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | вызовы вызывных панелей |
| `rtp` | audioop-lts | RTP и G.711: звук вызовов |
| `crypto` | cryptography | зашифрованные программные потоки записей |
| `cgi` | `[isapi]` | старые камеры, у которых есть CGI Hikvision и нет ISAPI ([сначала прочитайте это](#extra-cgi)) |
| `sdk` | cryptography | ISAPI и снимки через порт 8000, порт SDK Hikvision: только для того, чего не достаёт ISAPI по HTTP ([сначала прочитайте это](#extra-sdk)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | устройство, до которого не достаёт ваша сеть, через облако Hikvision, с именем и паролем приложения Hik-Connect ([сначала прочитайте это](#extra-cloud)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | видео вызова, принимаемое через aiortc (`VideoSource.AIORTC`; `VideoSource.PYAV` нужен только PyAV); RTP-парсер aiortc (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | звук вызывной панели в браузере, в обе стороны, через WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | замены для hikvision и hikconnect ([как ими пользоваться](#переход-на-неё)) |
| `all` | всё | |

### Extra `cgi`

> [!WARNING]
> - Используйте `cgi` только для камеры, которая не поддерживает ISAPI.
> - Сначала обновите прошивку камеры и проверьте, не поддерживает ли она теперь ISAPI.
> - Hikvision [отказалась от CGI в своих IP-камерах в июне 2022
>   года](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf):
>   новым проектам следует использовать ISAPI.
> - Такая старая камера может принимать только вход Basic, а по HTTP пароль прочитает любой в сети.
>   `connect()` отказывается от такого входа, если не передать `allow_basic_over_http=True`.

CGI — это то, чем был ISAPI, пока у него не появился префикс: те же ресурсы, но без `/ISAPI` в начале.
Выбирать ничего не нужно: если у камеры нет ISAPI, `connect()` ищет её CGI и использует его, и тогда
`hik.device.link.cgi` равно `True`. Он проверен только на имитациях устройств:
[сообщите нам](https://github.com/webysther/aio-hikvision/issues), работает ли он с вашей камерой.

| Путь CGI | Что вы получаете |
|---|---|
| `/System` | сведения о камере, её часы, журнал и диски: `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | её снимки и видео: `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | настройки изображения и то, что пишется поверх него: `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | её детектор движения и области, за которыми он следит: `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | события в момент, когда они происходят, и расписание каждого из них: `hik.events`, `hik.device.schedules` |
| `/Record` | расписание записи: `hik.device.recorder` |
| `/PTZCtrl` | поворот камеры и её предустановки: `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | её тревожные входы и выходы: `hik.ports`, `hik.set_output()` |
| `/Network` | её сеть: `hik.device.network` |

Больше в нём ничего нет: того, что появилось в ISAPI позже, например интеллектуальных детекторов и
поиска записей, не хватает. Кроме включения и выключения детектора движения, изменение камеры таким
способом ни разу не проверялось на настоящей: журнал сообщает об этом в первый раз.

![От PSIA через SDK и CGI к ISAPI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.ru.svg)

Зачем поддерживать такое старое? Камера, которая ещё работает, не должна становиться мусором из-за того,
что устарел её API. Так же объясняет Home Assistant управление устройствами по
[инфракрасному каналу](https://www.home-assistant.io/blog/2026/04/01/release-20264/) и по
[радио](https://www.home-assistant.io/blog/2026/05/06/release-20265/): продлить жизнь имеющимся
устройствам и сократить электронные отходы.

> [!NOTE]
> Ещё более старый PSIA не поддерживается: его не использует ни один из проектов, за которыми следит
> aiohikvision. Если у вашей камеры нет ничего новее, [откройте issue](https://github.com/webysther/aio-hikvision/issues)
> и попросите его добавить.

### Extra `sdk`

> [!WARNING]
> - Используйте `sdk` только для устройства, которое не поддерживает ISAPI по HTTP, или для
>   того, что есть только в SDK (список ниже).
> - Сначала обновите прошивку устройства и проверьте, не поддерживает ли оно теперь ISAPI.
> - Hikvision всё ещё выпускает свой SDK, но больше не рекомендует его для новых проектов: она
>   [рекомендует интеграцию через свой
>   API](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

`connect(host, username, password, sdk=True)` отправляет те же запросы ISAPI через порт 8000:
чтение, изменения и снимки работают как по HTTP. В прошивке должен быть ISAPI, даже если по
HTTP он недоступен. События и голос идут по собственным каналам порта; загрузкам и файлам нужен
HTTP. Это только Python, без единого файла SDK: трафик SDK был прочитан, и тесты писались до
тех пор, пока библиотека не стала отправлять то же самое и получать те же ответы. Чтение,
снимки, движение и тревоги домофона проверены на настоящем DS-KD8003 (V3.7.3); остальное на
настоящем устройстве ещё не пробовали, и журнал об этом сообщает.

Что есть только в SDK, и умеет ли это `sdk`:

| Только через SDK | С `sdk` |
|---|---|
| Устройство, которое отвечает только на порту 8000 | Да |
| Вызов абонентской панели | Да, на настоящем устройстве ещё не пробовали: `hik.indoor_station.ring()` |
| Уведомление с текстом и картинкой на абонентской панели | Да, на настоящем устройстве ещё не пробовали: `hik.indoor_station.notify()` |
| Тревоги домофона в момент события: SOS, умный замок… | Да: `hik.door_station.alarms()` |
| Движение вызывной панели без потока событий | Да: `hik.events` |
| Говорить через вызывную панель без двусторонней аудиосвязи по ISAPI | Да, на настоящем устройстве ещё не пробовали: `hik.door_station.talk()` |

### Extra `cloud`

> [!WARNING]
> Насколько известно, с настоящей учётной записью его никто не использовал: он проверен только на
> имитациях облака. Hikvision не документирует API приложения Hik-Connect и может изменить его в любой
> момент, а что его условия говорят о других программах, мы не читали. Используйте отдельную учётную
> запись, которой открыт доступ к устройствам, и [сообщите нам](https://github.com/webysther/aio-hikvision/issues), заработало ли.

Он достаёт до устройства, до которого не достаёт ваша сеть, с именем и паролем приложения
Hik-Connect. `connect_cloud()` возвращает тот же объект, что и `connect()`:

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

Так работают чтение, изменения и снимки. То, что умеет само облако, находится в учётной записи:
двери, вызовы, снимки, видео в реальном времени, разговор и зоны охраны через `account.at(device)`,
звонки и тревоги через `account.messages()`:

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- Держите один `CloudAccount` на учётную запись: он входит при первом запросе и сам продлевает сеанс.
  Облако отказывает записи, которая входит слишком часто.
- Если при входе нужна капча, возникает `CaptchaNeeded`: покажите человеку картинку из
  `await account.captcha()` и передайте прочитанное в `await account.answer_captcha(code)`.
- Устройству с включённым шифрованием изображений и видео нужен код проверки с его этикетки:
  `connect_cloud(account, device, verification_code=...)`, и так же в `account.at()`.
- Учётная запись отправляет не больше пяти запросов в секунду на все свои устройства: подключение к
  одному занимает несколько секунд.
- Событиям (`hik.events`), загрузкам и файлам нужна сеть устройства.

Третий аргумент `CloudAccount` выбирает другой путь. У Hik-Connect for Teams есть официальный API: ему
нужны ключи своей учётной записи, и он передаёт только XML и JSON, без снимков, видео, звука и сообщений.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

Для собственного пути напишите класс, реализующий `aiohikvision.CloudRoute`.

Отчёт о таком устройстве: `python -m aiohikvision report <serial> --cloud --username <user>`,
или, с учётной записью Teams, `--cloud europe --username <appKey>`.

## Другие проекты

### Зачем ещё один проект?

| Библиотека | Что это | Покрыто |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | Библиотека интеграции [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) из ядра Home Assistant | 100 % |
| [hikvision](https://github.com/fbradyirl/hikvision) | Детекция движения старых камер для [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) из ядра Home Assistant | 100 % |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | Охранная панель AX PRO | 100 % |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | Устройства через облако приложения Hik-Connect | 100 % |

| Проект | Что это | Покрыто |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | Вызывные и абонентские панели: дополнение Hikvision Doorbell | 100 % |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Камеры и видеорегистраторы в Home Assistant; не поддерживается, переходите на [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100 % |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | Поток тревог в Home Assistant; не поддерживается, переходите на [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100 % |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | SIP-сервер для вызывных панелей, связанный с браузером через WebRTC | 100 % |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | Говорит через вызывную панель и проигрывает на ней файлы; без изменений с ноября 2025 года, для разговора из Home Assistant используйте [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100 % |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Звонок и двери в Home Assistant, через ISAPI | 100 % |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | 2-проводные домофоны в Home Assistant, через SDK Hikvision | 100 % |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | Вызывная панель как видеозвонок Apple HomeKit | 100 % |

Ни одного из них недостаточно:

![Двенадцать проектов для Hikvision в виде частично пересекающихся кругов: у самого большого 41 из 103 функций, а чтобы собрать все, нужно 10 проектов](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.ru.svg)

И случилось то, что случается всегда:

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="Комикс: есть 14 конкурирующих стандартов; кто-то создаёт один, который подходит всем; вскоре конкурирующих стандартов уже 15"></a>

С одним отличием: эта библиотека умеет [то, что умеет каждый из остальных](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md):

![Что aiohikvision покрывает из каждого проекта, в виде множеств: каждый — круг размером с его функции, целиком внутри круга aiohikvision](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.ru.svg)

[Переход на неё](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md#переход-на-неё) с hikvision
или hikconnect сводится к замене импорта.

### Переход на неё

aiohikvision стремится стать единственной библиотекой, которая нужна проектам Hikvision.
Чтобы перейти с другой библиотеки, установите extra `shim` и замените
импорт; ваш код останется прежним:

```bash
pip install "aiohikvision[shim]"
```

| Библиотека | До | После |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

У каждой замены есть все методы оригинала, с теми же именами, аргументами, ответами и ошибками, а работу
выполняет aiohikvision. В чём она отличается, сказано в docstring каждого модуля.
Для нового кода лучше собственный API aiohikvision.

## Качество

Библиотеку держат более 4400 тестов, и ничего не выпускается, пока не проходит хоть одна из этих проверок:

- **Покрытие 100 %.** Это минимум, а не цель: при 99,99 % CI не проходит.
- **mypy strict** для библиотеки и её тестов.
- **Предупреждения считаются ошибками**: устаревшее в зависимости роняет тесты раньше, чем дойдёт до вас.

## Разработка

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

Тесты никогда не обращаются к устройству: они работают с двойниками измеренных
устройств (`tests/fakes`), с анонимизированными ответами. Чтобы попробовать настоящее,
скопируйте `.env.example` в `.env` (git его игнорирует), укажите его адрес и учётную
запись и выполните `uv run pytest -m device -s`: эти тесты только читают (любой запрос,
который мог бы изменить устройство, завершается ошибкой до отправки) и выводят то, что
измерили. Примеры выше читают те же переменные: `set -a; . ./.env; set +a`
экспортирует их в вашу оболочку.
