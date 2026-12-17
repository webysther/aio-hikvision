<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · **中文** · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![测试: 4400+](https://img.shields.io/badge/测试-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#质量)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

面向海康威视的库：所有设备和协议，毫不妥协。

```sh
pip install "aiohikvision[all]"
```

| 基于它的项目                                                                                         | 在 Home Assistant 中                                   |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)                                   | 摄像机、录像机和门口机                                 |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 门口机的虚拟室内机                                    |

它还涵盖了 [10 多个项目的全部功能](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#为什么又一个项目)。

## 目录

- [它能访问什么](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#它能访问什么)
- [第一步](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#第一步)
  - [图片和视频流](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#图片和视频流)
  - [它支持什么](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#它支持什么)
  - [它的事件](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#它的事件)
  - [它能切换什么](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#它能切换什么)
  - [实时视频](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#实时视频)
- [门口机](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#门口机)
  - [门和扬声器](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#门和扬声器)
  - [它的通话，经由 SIP](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#它的通话经由-sip)
- [帮助我们支持你的设备](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#帮助我们支持你的设备)
- [出了问题怎么办](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#出了问题怎么办)
- [进阶](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#进阶)
  - [三个层级](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#三个层级)
  - [设备的差异](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#设备的差异)
- [它能做的一切](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#它能做的一切)
  - [设备：`hik`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#设备hik)
  - [摄像机：`hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#摄像机hikcamera)
  - [事件：`hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#事件hikevents)
  - [门口机：`hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#门口机hikdoor_station)
  - [室内机：`hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#室内机hikindoor_station)
  - [报警主机：`hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#报警主机hikalarm_panel)
  - [通过云：`[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#通过云cloud)
  - [经由 SIP 的通话：`[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#经由-sip-的通话sip)
  - [实时视频：`[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#实时视频rtsp)
  - [第 2 层：`hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#第-2-层hikdevice)
  - [错误](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#错误)
- [Extras](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#extras)
  - [`cgi` extra](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#cgi-extra)
  - [`sdk` extra](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#sdk-extra)
  - [`cloud` extra](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#cloud-extra)
- [其他项目](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#其他项目)
  - [为什么又一个项目？](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#为什么又一个项目)
  - [迁移到它](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#迁移到它)
- [质量](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#质量)
- [开发](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#开发)

## 它能访问什么

| 设备 | | 你能得到什么 |
|---|---|---|
| [摄像机](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | 图片、实时视频、录像、侦测、PTZ；人数统计、人脸、车牌、温度 |
| [录像机](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | 它录制的每台摄像机的同样功能、它的硬盘和它接入的摄像机 |
| [门口机](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | 门、呼叫、对讲、人员、卡和密码、触摸屏，以及整个可视对讲 |
| [室内机](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | 它的场景、报警、继电器和通话；让它响铃，在其屏幕上显示通知 |
| [门禁](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | 指纹、人脸、读卡器、门和人员的周计划 |
| [AX PRO 报警主机](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | 它的分区和防区、布防、撤防、旁路 |

每类设备的详情（库如何识别它、收到的报告以及仍未知的内容）见 [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)。

<!-- device_tables.py: tested devices -->

<details>
<summary>已测试的设备（82）</summary>

| 设备 | 型号 | 固件 | 已测试 |
|---|---|---|---|
| 摄像机 | DS-2CD1047G3H-LIU | V5.11.0 | 部分 |
| 摄像机 | DS-2CD1343G2-LIU | V5.8.10 | 部分 |
| 摄像机 | DS-2CD1643G2-LIZSU | V5.8.10 | 部分 |
| 摄像机 | DS-2CD20126G3-IUY | V5.8.3 | 是 |
| 摄像机 | DS-2CD2023G2-IU | V5.7.0 | 是 |
| 摄像机 | DS-2CD2046G2-IU | V5.7.17 | 部分 |
| 摄像机 | DS-2CD2132F-IS | V5.2.5 | 部分 |
| 摄像机 | DS-2CD2146G2-ISU | V5.7.17 | 部分 |
| 摄像机 | DS-2CD2187G3-LIS2UY | V5.8.40 | 是 |
| 摄像机 | DS-2CD2346G2-ISU/SL | V5.7.23 | 是 |
| 摄像机 | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | 部分 |
| 摄像机 | DS-2CD2347G3-LIY | V5.8.13 | 部分 |
| 摄像机 | DS-2CD2366G2-ISU/SL | V5.7.13 | 部分 |
| 摄像机 | DS-2CD2386G2-ISU/SL | V5.7.18 | 部分 |
| 摄像机 | DS-2CD2387G2P-LSU/SL | V5.7.20 | 是 |
| 摄像机 | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | 是 |
| 摄像机 | DS-2CD2425FWD-IW | V5.5.5 | 部分 |
| 摄像机 | DS-2CD2443G0-IW | V5.6.5 | 部分 |
| 摄像机 | DS-2CD2532F-IWS | V5.2.0 | 部分 |
| 摄像机 | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | 是 |
| 摄像机 | DS-2CD2T47G1-L | V5.6.820 | 部分 |
| 摄像机 | DS-2CD2T87G2-L | V5.7.23 | 是 |
| 摄像机 | DS-2CD4A26FWD-IZS/P | V5.4.7 | 部分 |
| 摄像机 | DS-I253M(C) | V5.7.3 | 是 |
| 摄像机 | DS-2DE3A400BW-DE | V5.8.0 | 部分 |
| 摄像机 | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | 是 |
| 摄像机 | DS-2SC3Q140MY-TE | V5.7.12 | 部分 |
| 摄像机 | DS-2SE4C425MWG-E/26 | V5.8.1 | 部分 |
| 摄像机 | PTZ-N4MP-P | V5.8.1 | 部分 |
| 摄像机 | DS-2TD1228-2/QA | V5.5.98 | 部分 |
| 录像机 | DS-7104HQHI-K1 | V3.5.37 | 是 |
| 录像机 | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | 部分 |
| 录像机 | DS-7108N-SN/P | V3.0.13 | 部分 |
| 录像机 | DS-7208HQHI-K1 | V4.20.000 | 部分 |
| 录像机 | DS-7208HQHI-K1/E | V4.30.210 | 部分 |
| 录像机 | DS-7608NI-E2/A | V3.4.92 | 部分 |
| 录像机 | DS-7608NI-I2 | V4.31.108 | 部分 |
| 录像机 | DS-7608NI-I2/8P | V4.50.015 | 部分 |
| 录像机 | DS-7608NI-K1/8P | V4.75.206 | 部分 |
| 录像机 | DS-7608NI-K2 | V4.32.115 | 部分 |
| 录像机 | DS-7608NI-Q2/8P | V4.75.200 | 部分 |
| 录像机 | DS-7608NXI-I2/8P/4S | V4.1.18 | 是 |
| 录像机 | DS-7608NXI-I2/8P/S | V5.04.066 | 是 |
| 录像机 | DS-7608NXI-K2/8P | V4.76.015 | 部分 |
| 录像机 | DS-7616NI-E2/16P | V3.4.96 | 部分 |
| 录像机 | DS-7616NI-K2 | V4.74.210 | 部分 |
| 录像机 | DS-7616NI-M2/16P | V4.61.430 | 部分 |
| 录像机 | DS-7616NI-Q2/16P | V4.30.097 | 部分 |
| 录像机 | DS-7616NXI-K2 | V4.76.005 | 部分 |
| 录像机 | DS-7616NXI-K2(D) | V4.84.100 | 部分 |
| 录像机 | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | 部分 |
| 录像机 | DS-7932N-Z4/X(B) | V4.84.000 | 部分 |
| 录像机 | ERI-K104-P4 | V3.4.100 | 部分 |
| 录像机 | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | 部分 |
| 录像机 | HWN-4108MH | V4.32.110 | 部分 |
| 录像机 | iDS-7204HUHI-M1/E | V4.75.011 | 部分 |
| 录像机 | iDS-7204HUHI-M1/FA/A | V4.26.120 | 部分 |
| 录像机 | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | 部分 |
| 录像机 | iDS-7208HUHI-M1/S | V4.26.131 | 部分 |
| 录像机 | N46PCK | V4.30.216 | 部分 |
| 录像机 | NVR-104MH-C/4P | V4.83.006 | 部分 |
| 门口机 | DS-KD-TDM | V1.0.3 | 是 |
| 门口机 | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | 是 |
| 门口机 | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | 是 |
| 门口机 | DS-KV6113-WPE1(C) | V2.2.65 | 是 |
| 门口机 | DS-KV8213-WME1(C) | V2.2.77 | 部分 |
| 门口机 | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | 部分 |
| 门口机 | VDM10-VM-POE-2.0 | V3.7.1 | 部分 |
| 室内机 | DS-KH6320-WTE1 | V2.2.20 | 部分 |
| 室内机 | DS-KH8301-WT | V1.5.1 | 部分 |
| AX PRO 报警主机 | DS-PHA20-P | V1.3.2 | 部分 |
| AX PRO 报警主机 | DS-PWA32-HG | V1.0.8 | 部分 |
| AX PRO 报警主机 | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | 部分 |
| AX PRO 报警主机 | DS-PWA48-M-WB | V1.2.51 | 部分 |
| AX PRO 报警主机 | DS-PWA64-L-WE | V1.2.9 | 部分 |
| AX PRO 报警主机 | DS-PWA96-M-WB/12V | V1.2.8 | 部分 |
| AX PRO 报警主机 | DS-PWA96-M-WE | V1.2.9 | 部分 |
| AX PRO 报警主机 | DS-PWA96-M2H-WE | V1.2.88 | 部分 |
| 门禁 | DS-K1T341AM | V3.2.30 | 部分 |
| 门禁 | DS-K1T341M | V3.2.30 | 部分 |
| 门禁 | DS-K1T342MFWX | V3.16.1 | 部分 |
| 门禁 | DS-K1T343MWX | V3.14.0 | 部分 |

每台设备的来源：[已测试的设备](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices)。

</details>

<!-- /device_tables.py -->

| 途径 | Extra | 用途 |
|---|---|---|
| HTTP 和 HTTPS（ISAPI） | `isapi` | 除呼叫和实时视频外的一切 |
| HTTP，使用 ISAPI 之前的路径（CGI） | `cgi` | 没有 ISAPI 的旧摄像机：视频、图像、云台、移动侦测和事件 |
| RTSP | `rtsp` | 面向浏览器的实时视频 |
| SIP 和 RTP | `sip` | 门口机的呼叫 |
| 8000 端口，即海康威视 SDK 的端口，无需 SDK | `sdk` | ISAPI 无法经 HTTP 到达的设备、响铃和通知 |
| 海康威视的云，使用 Hik-Connect 应用的账户 | `cloud` | 你网络之外的设备 |

它不支持 ONVIF、ISUP（EHome）和 [PSIA](#cgi-extra)，也不会在网络中搜索设备（SADP）。其中一部分从未在真实设备上试过：[帮助我们支持你的设备](#帮助我们支持你的设备)。

## 第一步

连接设备，问问它是什么：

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

`connect` 只读取一次设备，且只用 GET：设备上不会有任何改动。之后的一切都从 `hik` 开始；所有函数都列在
[它能做的一切](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#它能做的一切)中。

### 图片和视频流

<details>
<summary>示例</summary>

设备的每个摄像头都能抓拍图片，并给出它的 RTSP 地址：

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

两者默认取主码流；`camera.snapshot(StreamKind.SUB)` 取子码流，图片更小。摄像机或门口机只有一个摄像头，即 `hik.camera`；录像机每个通道一个，即 `hik.cameras`。`await hik.channels()` 会说明每个摄像头的来源：录像机接入的摄像机（`channel.name`，以及当前的 `channel.online`），或设备自带的摄像头（`channel.local`）。

</details>

### 它支持什么

<details>
<summary>示例</summary>

`hik.kind` 说明设备是什么，`hik.supports` 说明它能做什么：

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

`Supports` 中的 `None` 表示设备没有说明。

</details>

### 它的事件

<details>
<summary>示例</summary>

`hik.events` 说明设备会通知哪些事件，并在事件开启和关闭时跟踪它们：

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

设备停止推送的事件会在 5 秒后关闭：许多事件从不说明何时结束。集成可以把 `hik.events.run()` 作为独立任务运行，并为每个实体订阅 `hik.events.subscribe(entity.update, source)`，实体随后读取 `hik.events.state(source)`。没有事件的设备，其 `hik.events` 为 None。

在某些设备上，告警流一次只服务一个客户端（流已被录像机占用的门口机会拒绝其他客户端）。这类设备也可以把事件推送到通知主机：`hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))` 把它的一个槽位指向某个服务器并读回设置，服务器再把收到的每次推送交给 `hik.events.push(body, content_type)`，它会改变相同的状态并通知相同的订阅者，无论有没有告警流。

</details>

### 它能切换什么

<details>
<summary>示例</summary>

摄像机会说明它运行哪些检测，并能切换它们；设备会列出它的报警输入和继电器输出：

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

`await hik.io_states()` 说明哪些输入处于报警、哪些输出已开启，`await hik.disks()` 说明设备录像存放在哪里，`await hik.reboot()` 重启设备。摄像机还有它的录像（`recorded_days()`、`recordings(start, end)`、`download()`）、按其能力描述提供的画面设置（`image()`、`set_image()`）、隐私遮蔽，以及云台 PTZ（`presets()`、`goto()`、`move()`、`stop()`，以及微调用的 `step()`）。

</details>

### 实时视频

<details>
<summary>示例</summary>

`camera.live()` 通过 RTSP 播放视频流（使用 [PyAV](https://pyav.basswood-io.com/)，即 Home Assistant 已自带的 FFmpeg），并以浏览器 [WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) 解码器接受的方式，不经解码直接交出：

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

把它们按到达顺序交给浏览器：`DecoderConfig` 对应 `decoder.configure({codec})`，每个 `VideoChunk` 对应一个 `EncodedVideoChunk`（`type` 为关键帧或差分帧，`timestamp` 以微秒计，`data` 为 Annex B 格式）。摄像机提供、且浏览器能解码的每种编码都能播放：H.264、H.265（在浏览器能解码的情况下：用 `VideoDecoder.isConfigSupported` 查询），以及 MJPEG，其数据块是 JPEG 图片（编码 `jpeg`）。`live(audio=True)` 加上声音：先是一个 `AudioConfig`，然后是给 `AudioDecoder` 的 `AudioChunk`（G.711、AAC 或 Opus）。

同一个流的各个观看者共享一个 RTSP 会话，最后一个观看者离开 10 秒后会话结束：一台设备只能同时提供少量会话。新的观看者立即开始，从最近的关键帧画面起。
`python -m aiohikvision live <address>` 在终端中播放一个流 10 秒，并说明它的情况：编码、第一张画面花了多久、每秒多少帧。

</details>

## 门口机

### 门和扬声器

门口机有 `hik.door_station`：它能开门，说明门口机有什么，并在通话之外通过它的扬声器播放声音：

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

`await door.read_overview()` 读取它网页首页显示的内容：人员、卡片、指纹和门禁日志条目，各为 `Capacity(used, total)`；有线网络是否已连接、是否已在线接入 Hik-Connect；以及与它关联的门口机和室内机，`LinkedDevices(online, offline)`。它没有回答的项为 None。

`door.people` 保存它放行的人员及其卡片：可以读取、添加或修改人员（他们的门，以及何时可以开门），发放或收回卡片。姓名、卡号和密码属于个人数据：库从不记录它们，也不返回密码。`set_door_password()` 设置它 16 个公共门密码之一，这些密码可在其键盘上开锁；已设置的密码要先用 `remove_door_passwords()` 删除，门口机只在提供账号密码时才接受该操作，和它的网页的要求一样。

### 它的通话，经由 SIP

门口机通过 SIP 通话（`pip install "aiohikvision[sip]"`）：库是它 VoIP 线路的服务器，并应答、拒绝或挂断它的通话
（[为什么用 SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)）：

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

通话接通后，`call.push(frame)` 把你的麦克风声音发给门口机（G.711，按其配置文件规定的包长），`CallServer(on_audio=...)` 把门口机的声音交出来
（[原因](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)）。
`rtp_parser` 选择由谁读取它的 RTP：`RtpParser.STDLIB`（默认，标准库）或 `RtpParser.AIORTC`（aiortc 的解析器，需要 `video` extra）。它们的值是字符串，所以应用可以把这个选择作为选项提供出来。
若要通过该通话而不是 RTSP 接收门口机的 H.264 画面，请设置 `video=VideoAnswer.RECEIVE`（每次通话），或用 `answer(call_id,
video=VideoAnswer.RECEIVE)` 应答（仅那一次通话），并选择由谁接收：`video_source=VideoSource.AIORTC`（默认，`video` extra）或 `VideoSource.PYAV`（只需 PyAV，`rtsp` extra）。用 `async with call.watch() as view` 读取，它是 `LiveHub` 的一个观看者（先是 `DecoderConfig`，然后是从最近关键帧起的 `VideoChunk`，随通话结束而结束），或者用 `on_video(call, item)` 接收每一项。无法启动的视频会让通话在没有视频的情况下被应答（`call.receives_video`）。

`CallServer(rtp_ports=range(40000, 40100))` 让通话只使用这些 UDP 端口，适合没有宿主机网络的容器。`Registrar(passwords={"100": "…"})` 向门口机索要其线路的密码。`CallHistory` 则把最近几天的通话保存在文件中：

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # 最新的在前；超过 30 天的会被删除
    print(past.started_at, past.caller, past.outcome)  # 已接听、已拒绝或未接
```

要让网页通过 WebRTC 听到门口机并与它对讲，`BrowserSound`（`webrtc` extra）会应答网页的 offer。声音始终是门口机的 G.711；不会询问你网络之外的任何服务器：

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # 网页 RTCPeerConnection 的 SDP，以及要返回给它的内容
browser.play(sound)  # on_audio 的每一段声音
```

反过来，通话服务器也可以作为另一台 SIP 服务器的分机，打给它的呼叫会以同样的方式振铃。门口机保持原样，海康威视室内机也照常振铃：

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # 室内机的 5 号分机
extension = calls.register(ExtensionAccount(server, "200", password))  # Asterisk、FreePBX、VoIP Stack 的分机
```

`extension.state` 说明服务器是否接受了它。室内机要求你先在其上添加该分机；这只用模拟服务器测试过，尚未在真实室内机上试过。

`scripts/door_server.py` 在终端中把库作为真实门口机的服务器运行。门口机的行为及其实测结果见
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured)：
把它的 VoIP 线路指向你的服务器，并把它的 SIP 音频设为只用 G.711。

## 帮助我们支持你的设备

生成你设备的报告，并发给我们：

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

它会询问密码，打印库对该设备的理解，并写出一个文件。文件包含设备的各项回答，已**匿名化**（不含账号、地址、序列号或名称），以 `!` 标记的行是库对该设备还缺少的部分。读一读它，然后[提交设备报告](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)并附上文件：它会变成一个测试，也就是对你这个型号的支持。

[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)记录了每一类设备的已知情况，以及每份报告带来的结果。

要查看调试日志，请打开 `aiohikvision` 日志记录器：

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

它会说明一次设备是如何被识别的、它的各个流，以及每个失败的请求，成功的请求则不记录。

## 出了问题怎么办

海康威视生产的设备远比我们手上的多。aiohikvision 的一部分写入操作依照海康威视的文档实现，从未在真实设备上试过：第一次使用时日志会说明。其余的尚未编写，会抛出 `NotImplementedYet`，说明缺少什么。你可以改变这一点，从最简单的开始：

- **[发送你设备的报告](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#帮助我们支持你的设备)**。其中以 `+` 标记的行是你的设备提供、而 aiohikvision 还做不到的功能：告诉我们你需要哪些。
- **告诉我们是否有效**：当日志提示某个功能从未试过时，只需一分钟，这条提示就会对所有人消失。
- **测试 beta 版本。** 我们来写，你告诉我们是否有效。
- **借出或捐赠一台设备**，旧的或有部件损坏的也可以。请在 issue 中说明，但不要写你的地址：寄送方式我们私下商定。

## 进阶

### 三个层级

库分为三个层级，就像 [AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html) 的构造（construct）。每一层由下一层构成，用更少的代码回答更多的问题，也更不灵活；一层不够用时，就往下一层：

| 层级 | 内容                                                                                                      | 向下的入口      |
| ---- | --------------------------------------------------------------------------------------------------------- | --------------- |
| 3    | `aiohikvision.connect()` → `Hikvision`、`Camera`、`Supports`：集成会问的那些问题                          | `hik.device`    |
| 2    | `Device`：身份、能力、每个型号和固件的规则、每个领域一个服务（`device.streaming`）                        | `device.link`   |
| 1    | `IsapiLink` 和解析器：一次一份完整的 ISAPI 文档                                                           |                 |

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

### 设备的差异

设备因型号而异，同一型号也因固件而异：DS-KD8003 除非每个 RTP 包都带 40 ms，否则播放通话声音会变慢。每个差异都是一种行为（behaviour），由型号和固件的规则（`KNOWN_RULES`，每条都注明了在哪里见到）设定。

![大多数海康威视设备的做法以线条表示，以及每个固件在哪里将其打断：7 台设备，没有两台相同，其中三台都是 V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.zh-CN.svg)

每条规则在哪里见到，无需设备，也无需 extra：其中一台设备由本库实测，其余来自其他项目的报告：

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

对于库还不认识的设备，可以给出你自己的规则：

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

`overrides=BehaviourPatch(...)` 的优先级高于所有规则。

## 它能做的一切

每个函数，按所属对象分类。标有 *write* 的会改变设备，并读回写入的内容。

### 设备：`hik`

<details>
<summary>函数</summary>

|                                                                  | 作用                                                                                                                                                         |
| ---------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `async with aiohikvision.connect(host, username, password) as hik` | 连接并读取设备一次，只用 GET；离开该代码块即关闭连接。选项：`session=`（aiohttp 会话）、`port=`、`https=`、`ssl_context=`、`trusted=`、`session_login=`、`allow_basic_over_http=`、`rtsp_port=`、`rules=`、`overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware`                  | 它是谁；`id` 稳定，可用作唯一 ID                                                                                                                             |
| `hik.kind`                                                       | `Kind.CAMERA`、`RECORDER`、`DOOR_STATION`、`INDOOR_STATION` 或 `OTHER`                                                                                                         |
| `hik.supports`                                                   | 它能做什么：抓拍、串流、事件、智能、PTZ、双向语音、对讲、门、节假日、输入、输出（设备没有说明的为 None）                                                      |
| `hik.cameras`, `hik.camera`                                      | 它的摄像头，每个通道一个；`camera` 是第一个                                                                                                                  |
| `await hik.channels()`                                           | 每个摄像头的来源：录像机接入的（`name`，当前的 `online`），或设备自带的（`local`）                                                                           |
| `hik.events`                                                     | 它的事件（见下文）；没有事件时为 None                                                                                                                        |
| `hik.ports`                                                      | 它的报警输入和继电器输出，也包括录像机所接摄像机的                                                                                                           |
| `await hik.io_states()`                                          | 每个输入是否处于报警、每个输出是否开启                                                                                                                       |
| `await hik.set_output(port, on=)`                                | 打开或关闭一个继电器输出（*write*）                                                                                                                          |
| `await hik.disks()`                                              | 它录像所用的磁盘或 NAS：状态、容量、剩余空间                                                                                                                 |
| `await hik.reboot()`                                             | 重启设备（*write*）：一两分钟内无法访问                                                                                                                      |
| `hik.door_station`                                               | 当它是门口机时，它的门、设置和扬声器（见下文）                                                                                                               |
| `hik.indoor_station` | 当它是室内机时，它的场景、报警、继电器和通话（见下文） |
| `hik.alarm_panel` | 当它是 AX PRO 报警主机时，它的分区和防区（见下文） |
| `await hik.report()`                                             | 它是什么、它的回答，已匿名化，用于设备报告                                                                                                                   |
| `await hik.check()`                                              | 询问它是谁：设备宕机或拒绝该账号时抛出相应错误                                                                                                               |
| `hik.device`                                                     | 第 2 层（见下文）                                                                                                                                            |

</details>

### 摄像机：`hik.camera`

<details>
<summary>函数</summary>

|                                                          | 作用                                                                                          |
| -------------------------------------------------------- | --------------------------------------------------------------------------------------------- |
| `await camera.snapshot(stream)`                          | 当前的 JPEG 图片，默认取主码流，除非指定 `StreamKind.SUB` 或某个流 id                         |
| `await camera.stream_url(stream, credentials=)`          | 它的 RTSP 地址，使用设备报告的端口；`credentials=False` 用于写入日志                          |
| `camera.main`, `camera.sub`                              | 它的码流，当设备列出它们时                                                                    |
| `camera.live(stream, audio=)`                            | 给 WebCodecs 用的实时流观看者（`[rtsp]`），与其他观看者共享                                   |
| `await camera.detections()`                              | 它运行的每种检测（`Detection.MOTION`、`LINE_CROSSING`、`INTRUSION`、`FACE`、`PIR`……），及其是否开启 |
| `await camera.switch(detection, on=)`                    | 开启或关闭一种检测，保留它的设置（*write*）                                                   |
| `await camera.recorded_days(year, month)`                | 某个月中有录像的日子                                                                          |
| `await camera.recordings(start, end)`                    | 与某个时间段重叠的录像，最早的在前                                                            |
| `camera.download(recording)`                             | 一个录像文件，一次一块（`async for`）                                                         |
| `await camera.image()`                                   | 它画面的每项设置，含范围或可选项及当前值                                                      |
| `await camera.set_image(setting, value)`                 | 修改画面的一项设置（*write*）                                                                 |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)`   | 它的隐私遮蔽是否开启；开启或关闭它（*write*）                                                 |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | 它写在画面上的文字；修改其中一条，只写入改变的部分（*write*） |
| `await camera.presets()`, `goto(preset)`                 | 它的 PTZ 预置位；转到其中一个                                                                 |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()`        | 持续移动，直到 `stop()`，各项速度从 -100 到 100                                               |
| `await camera.step(direction)`                           | 微调一步：`pan_left`、`tilt_up`、`zoom_in`……                                                  |

</details>

### 事件：`hik.events`

<details>
<summary>函数</summary>

|                                              | 作用                                                                              |
| -------------------------------------------- | --------------------------------------------------------------------------------- |
| `events.sources`                             | 它通知的事件：`EventSource(type, channel)`，以及 `source.kind`（`vmd` 对应 `motion`） |
| `async for source, state in events.watch()`  | 每个开启或关闭的事件，期间保持告警流运行                                          |
| `await events.run()`                         | 为订阅者保持告警流打开，直到被取消                                                |
| `events.subscribe(callback, source)`         | 某个来源（为 None 则任意来源）变化时回调；返回取消订阅的函数                      |
| `events.state(source)`                       | 当前状态：`active`、`changed`、`count`；停止推送的事件在 5 秒后关闭               |
| `events.push(body, content_type)`            | 接收设备推送到通知主机的通知，效果与告警流相同                                    |

</details>

### 门口机：`hik.door_station`

<details>
<summary>函数</summary>

|                                                                                  | 作用                                                                                                           |
| -------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------- |
| `door.info`                                                                      | 它有什么：`doors`、`locks`、`door_name(door)`、`inputs`、`outputs`、`call_buttons`、`sub_modules`、`talk`      |
| `await door.open_door(door)`                                                     | 开门：给门锁一个脉冲（*write*）；它的输出不驱动任何锁时抛出 `NotALock`                                         |
| `await door.hold_door_open(door, held=)`                                         | 让门保持常开，或恢复正常（*write*）                                                                            |
| `await door.read_door_modes()`                                                   | 每个门是跟随其锁还是处于常开                                                                                   |
| `await door.call_status()`                                                       | 空闲、振铃或通话中                                                                                             |
| `async for ring in door.rings()` | 每次响铃开始时给出，然后是已接听或未接，仅凭通话状态判断：适用于呼叫其他室内机的门口机 |
| `await door.talk(on_end, on_sound=)`                                                        | 在通话之外打开它的扬声器（ISAPI 双向语音）：`send()`、`play()`、`close()`；加上 `on_sound=`，同时给出它的麦克风听到的声音 |
| `await door.read_settings()`, `read_setting_values(settings)`                    | 它提供的设置（音量、开门时间和名称、画面、语音提示、码流、屏幕……）及其值                                       |
| `await door.write_setting(setting, value)`                                       | 修改其中一项（*write*）                                                                                        |
| `await door.read_inputs()`, `read_outputs()`                                     | 它的输入读到什么，以及它的输出驱动什么                                                                         |
| `await door.read_access_events()`                                                | 自上次读取以来它的门禁日志所记录的：门是怎么打开的、它的报警                                                   |
| `await door.read_overview()`                                                     | 它网页的首页：人员、卡片、指纹、日志条目（`Capacity`）、网络、关联设备                                         |
| `door.people`                                                                    | 它放行的人员及其卡片：`persons()`、`person(no)`、`cards()`、`card(no)`                                         |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)`       | 添加或修改人员，删除人员及其卡片（*write*）                                                                    |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)`        | 一个人员的卡片（*write*）                                                                                      |
| `await door.read_door_passwords()`                                               | 它的哪些门密码已设置（绝不返回密码内容）                                                                       |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | 设置一个尚未设置的公共门密码，删除若干密码（*write*）                                                |
| `await door.read_caller()`                                                       | 通话的设备：楼栋、单元、楼层、区域、编号、类型                                                                 |
| `await door.read_clock()`                                                        | 它所保持的时间                                                                                                 |
| `await door.read_health()`                                                       | 它的 CPU，以及有多少客户端正在从它取流                                                                         |
| `await door.read_video_clients()` | 谁占用了它的视频会话：每个会话的地址 |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)`               | 它的 VoIP 线路注册到的 SIP 服务器；把它指向你的服务器（*write*）                                               |
| `await door.read_voip_first()`, `ring_voip_first()`                              | VoIP 线路是否最先振铃；让它最先振铃（*write*）                                                                 |
| `await door.read_p2p()`                                                          | 它的 VoIP 线路是用 P2P 呼叫而不是注册                                                                          |
| `door.voip` | 每条 SIP 线路的账户，可用于任何服务器或电话交换机：`register(VoipAccount(server=…, number=…, password=…))`、`wait_registered()`、`lines()`、`limits()`；它通过 P2P 呼叫的号码；它的编解码器（*write*） |
| `await door.read_ringback()`, `read_ringback_limits()`                           | 访客在振铃期间听到的提示音，以及它可以是什么                                                                   |
| `await door.set_ringback(name, wav)`, `remove_ringback()`                        | 导入一个 WAV 作为该提示音，或删除它（*write*）                                                                 |
| `door.screen`                                                                    | 它的触摸屏：`pictures()`、`add_picture()`、`remove_picture()`、`program()`、`show()`、`text()`、`set_text()`、`limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | 可视对讲的其余部分：它的位置和关联、呼叫按钮、它呼叫的号码、电梯 |
| `async with door.alarms() as alarms` | 每个报警，发生时即告知，仅通过 8000 端口（`[sdk]`） |

</details>

### 室内机：`hik.indoor_station`

<details>
<summary>函数</summary>

| | 作用 |
|---|---|
| `indoor.info` | 它具备什么：场景、继电器和通话命令 |
| `await indoor.read_scene()`, `set_scene(scene)` | 家中的场景（`Scene.HOME`、`OUT`…）；更改场景（*write*） |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | 报警是否已布防；布防或撤防（*write*） |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | 它的继电器；切换其中一个（*write*） |
| `await indoor.call_status()` | 空闲、响铃或通话中 |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | 接听、拒接或结束它的通话（*write*） |
| `await indoor.open_door(door)` | 打开其门口机的一扇门（*write*） |
| `async with indoor.ring() as ring`, `ring.wait()` | 让它响铃，并告知住户的操作，仅通过 8000 端口（`[sdk]`，*write*） |
| `await indoor.notify(title, text, picture=)` | 在其屏幕上显示通知，仅通过 8000 端口（`[sdk]`，*write*） |

</details>

### 报警主机：`hik.alarm_panel`

<details>
<summary>函数</summary>

| | 作用 |
|---|---|
| `await panel.status()` | 它的完整状态，包括外设和电池 |
| `await panel.partitions()` | 每个分区：是否布防、以何种方式，以及是否报警 |
| `await panel.zones()` | 每个防区：其探测器，是否布防、旁路或报警 |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | 对一个或全部分区布防，无人或有人在内（*write*） |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | 撤防；清除报警（*write*） |
| `await panel.bypass(zone)`, `end_bypass(zone)` | 布防时旁路一个防区；重新监视它（*write*） |

</details>

### 通过云：`[cloud]`

<details>
<summary>函数</summary>

| | 作用 |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | Hik-Connect 应用的账户；`route=` 选择另一种途径 |
| `await account.devices()` | 它的设备：名称、型号、序列号，以及是否在线 |
| `async with aiohikvision.connect_cloud(account, device) as hik` | 设备，返回与 `connect()` 相同的对象 |
| `account.at(device)` | 云对设备的操作：`open_door()`、`snapshot()`、`live()`、`talk()`、`read_call()`、`answer_call()`、`reject_call()`、`hang_up()`、`cameras()`、`areas` |
| `async for message in account.messages()` | 响铃、报警和设备离线，发生时即告知 |

</details>

### 经由 SIP 的通话：`[sip]`

<details>
<summary>函数</summary>

|                                                                    | 作用                                                                                                              |
| ------------------------------------------------------------------ | ----------------------------------------------------------------------------------------------------------------- |
| `Transport(local_addr, allowed_hosts=, on_dropped=)`               | UDP 端口，只接收它认识的门口机；`on_dropped` 得到其他每个数据报的地址（位于路由器 NAT 之后的门口机）               |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | 门口机 VoIP 线路的服务器：振铃，并按命令应答、拒绝和挂断，并只用你指定的端口（`rtp_ports=range(…)`） |
| `await calls.start()`, `stop()`                                    | 开始监听；挂断并拒绝一切，然后停止                                                                                |
| `await calls.answer(call_id, video=)`                              | 应答一个正在振铃的通话（200 OK）                                                                                  |
| `await calls.reject(call_id, code)`                                | 拒绝它；用 486 时门口机显示“忙线”                                                                                 |
| `await calls.hangup(call_id)`                                      | 挂断一个已应答的通话（BYE）                                                                                       |
| `calls.current(door)`                                              | 某个门口机尚未结束的通话                                                                                          |
| `calls.register(account, on_change=)` | 使其成为另一台 SIP 服务器（包括室内机）的分机：打给它的呼叫在这里振铃；`unregister(extension)` 退出 |
| `calls.send_digit(call_id, "#")` | 在已接通的通话中按下电话键：`#` 请求室内机开门 |
| `call.state`, `end_reason`                                         | `CallState.RINGING`、`ANSWERED`、`ENDED`；结束的原因（`EndReason`）                                               |
| `call.push(frame)`                                                 | 把麦克风的一帧 20 ms G.711 发给门口机（`[rtp]`）                                                                  |
| `call.watch()`                                                     | 通话中门口机视频的观看者，与 `camera.live()` 的一样                                                               |
| `Registrar(passwords=)`                                                      | 接受门口机的 REGISTER：`registration(host)`；加上 `passwords=`，则向每条线路索要它的密码 |
| `CallHistory(path, keep=, picture=)` | 把最近几天的通话存进 SQLite 文件，每次通话附一张图片：`calls()`、`picture(id)`、`remove(id)`、`clear()`；它的 `take` 就是 `CallServer` 的 `on_change` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | 通过 WebRTC 在浏览器中双向传送门口机的声音：`answer(offer)`、`play(sound)`、`close()`（`[webrtc]`） |
| `SipPeerProfile.of(behaviours)`                                    | 门口机想要的音频方式（DS-KD8003 上为 40 ms 包）                                                                   |

</details>

### 实时视频：`[rtsp]`

<details>
<summary>函数</summary>

|                                       | 作用                                                                              |
| ------------------------------------- | --------------------------------------------------------------------------------- |
| `async with camera.live() as view`    | 加入该流的会话；`async for` 先给出 `DecoderConfig`，再给出从最近关键帧起的 `VideoChunk` |
| `live(audio=True)`                    | 加上 `AudioConfig` 和 `AudioChunk`（G.711、AAC、Opus）                            |
| `hik.hub`, `LiveHub`                  | 设备的各个会话，每个流一个 RTSP 会话，在最后一个观看者离开 10 秒后结束            |

</details>

### 第 2 层：`hik.device`

<details>
<summary>函数</summary>

|                                                                              | 作用                                                                                     |
| ---------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------- |
| `device.identity`, `capabilities`, `behaviours`                              | 完整的身份；它自称能做什么（`support(Domain.PTZ)`）；在设备各异之处它的行为              |
| `device.system`                                                              | `clock()`、`holidays()`、`set_holiday()`、`protocols()`、`proxy_channels()`、`reboot()`  |
| `device.streaming`                                                           | `streams()`、`snapshot(stream, width=, height=)`、`rtsp_url()`、`sessions()`             |
| `device.events`                                                              | `sources()`、`alarm_servers()`、`set_alarm_server(AlarmServer(...))`                     |
| `device.io`                                                                  | `ports()`、`states()`、`switch()`、`armed()`、`arm()`                                    |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | 每个领域一个服务；设备没有的为 None                                               |
| `device.areas`, `schedules`, `overlays` | 摄像机的侦测看向哪里、每周何时布防，以及画面上的日期和名称 |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | 摄像机统计、识别和测量的内容：人数、排队、人脸、车牌（及道闸）、温度 |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | 录制的内容和时间、录像机可连接的摄像机、设备日志、网络和账户 |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | 门和人员的周计划、指纹和人脸、读卡器；报警主机的配置 |
| `device.link`                                                                | 第 1 层：`read_xml()`、`read_json()`、`read_text()`、`read_bytes()`、`write_xml()`、`call()` |
| `device.report()`, `summary()`                                               | 匿名化的报告；它是如何被识别的，用于日志                                                 |

</details>

### 错误

<details>
<summary>所有错误</summary>

每个错误都是 `HikvisionError`：

|                                                                           | 何时                                                                                       |
| ------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| `BadCredentials`                                                          | 设备在重新质询后仍拒绝该账号                                                               |
| `LockedOut`                                                               | 它锁定了账号或我们的地址；库会在到达那一步之前停下                                         |
| `Forbidden`                                                               | 账号缺少某项权限                                                                           |
| `Unreachable`                                                             | 无法连接，或在规定时间内没有应答                                                           |
| `SdkPortOnly` | HTTP 没有应答，但 8000 端口有：用 `sdk=True` 连接。它是一种 `Unreachable` |
| `Unsupported`                                                             | 此设备或固件上没有                                                                         |
| `DeviceRejected`                                                          | 它理解了但拒绝（值错误、设备忙）；读回的是另一个值时为 `VerifyMismatch`，屏幕图片被拒绝时为 `PictureRefused`，设备称没有可接听、拒绝或结束的通话时为 `NoCall` |
| `InsecureAuth`                                                            | 它要求一种会暴露密码的认证（明文 HTTP 上的 Basic）                                         |
| `NotIsapi`, `NotADoorStation`, `NotALock`                                 | 不是 ISAPI 设备；不是门口机；输出不驱动任何锁的门                                          |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec`    | 无法打开流；账号被拒绝；没有剩余的视频会话；没有浏览器能解码的编码                         |
| `MissingExtra`                                                            | 使用了某个部分却没有安装它的 extra（同时也是 `ImportError`）                               |
| `NotImplementedYet` | aiohikvision 还不支持；没有发送任何内容 |
| `CaptchaNeeded`, `VerificationCodeNeeded` | 云要求输入验证码图片（属于 `BadCredentials`）；加密设备的验证码缺失或有误 |

`CallError`（对不存在或状态不符的通话发出的命令）和 `TalkError`（扬声器无法打开）来自通话和对讲。

`python -m aiohikvision report <address>` 和 `live <address>` 在终端中做同样的事。

</details>

## Extras

每个部分都是一个 extra；默认安装不带任何依赖，在没有安装对应 extra 的情况下使用某个部分会抛出 `MissingExtra`，它会告诉你需要安装什么。

| Extra    | 安装内容                    | 用途                                                                                                                                      |
| -------- | --------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------- |
| `isapi`  | aiohttp, yarl, defusedxml   | 通过 ISAPI 访问设备：除通话之外的上述一切                                                                                                 |
| `rtsp`   | av (PyAV)                   | 实时视频（`camera.live()`、`LiveHub`）；用 PyAV 读取的通话视频（`VideoSource.PYAV`）                                                      |
| `sip`    | aiosipua                    | 门口机的通话                                                                                                                              |
| `rtp`    | audioop-lts                 | RTP 和 G.711：通话的声音                                                                                                                  |
| `crypto` | cryptography                | 录像的加密节目流                                                                                                                          |
| `cgi` | `[isapi]` | 有海康威视 CGI 而没有 ISAPI 的旧摄像机（[请先阅读](#cgi-extra)） |
| `sdk` | cryptography | 通过 8000 端口（海康威视 SDK 的端口）使用 ISAPI 和快照：仅用于通过 HTTP 的 ISAPI 无法实现的情况（[请先阅读](#sdk-extra)） |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | 您的网络无法到达的设备：通过海康威视的云，使用 Hik-Connect 应用的用户名和密码（[请先阅读](#cloud-extra)） |
| `video`  | `[rtp,rtsp]`, aiortc 1.17.2 | 通话视频，由 aiortc 接收（`VideoSource.AIORTC`；`VideoSource.PYAV` 只需要 PyAV）；aiortc 的 RTP 解析器（`RtpParser.AIORTC`）              |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | 通过 WebRTC 在浏览器中双向传送门口机的声音（`BrowserSound`） |
| `shim` | `[isapi,cloud]` | hikvision 和 hikconnect 的替代模块（[用法](#迁移到它)） |
| `all`    | 全部                        |                                                                                                                                           |

### `cgi` extra

> [!WARNING]
> - 仅在摄像机不支持 ISAPI 时才使用 `cgi`。
> - 请先更新摄像机固件，并检查它是否已支持 ISAPI。
> - 海康威视[已于 2022 年 6 月在其网络摄像机中停用 CGI](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf)：新项目应使用 ISAPI。
> - 这么旧的摄像机可能只接受 Basic 登录，而通过 HTTP 时，网络中的任何人都能读到密码。除非传入 `allow_basic_over_http=True`，否则 `connect()` 会拒绝这种登录。

CGI 就是加上前缀之前的 ISAPI：同样的资源，只是前面没有 `/ISAPI`。无需做任何选择：当摄像机没有 ISAPI 时，`connect()` 会查找并使用它的 CGI，此时 `hik.device.link.cgi` 为 `True`。它只在模拟设备上测试过：如果在你的摄像机上能用，请[告诉我们](https://github.com/webysther/aio-hikvision/issues)。

| CGI 路径 | 你能得到什么 |
|---|---|
| `/System` | 设备信息、时钟、日志和硬盘：`hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | 图片和视频：`hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | 图像设置，以及叠加在画面上的内容：`hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | 移动侦测及其检测区域：`hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | 实时发生的事件，以及每种事件的布防时间：`hik.events`, `hik.device.schedules` |
| `/Record` | 录像计划：`hik.device.recorder` |
| `/PTZCtrl` | 转动摄像机及其预置点：`hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | 报警输入和输出：`hik.ports`, `hik.set_output()` |
| `/Network` | 网络：`hik.device.network` |

仅此而已：ISAPI 后来增加的功能（例如智能侦测和录像搜索）都没有。除移动侦测的开关外，以这种方式修改摄像机尚未在真实设备上试过：第一次修改时日志会说明这一点。

![从 PSIA，经由 SDK 和 CGI，到 ISAPI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.zh-CN.svg)

为什么要支持这么旧的东西？一台仍能工作的摄像机，不应仅仅因为它的 API 过时就变成垃圾。Home Assistant 支持通过[红外](https://www.home-assistant.io/blog/2026/04/01/release-20264/)和[射频](https://www.home-assistant.io/blog/2026/05/06/release-20265/)控制设备，也是出于同样的理由：延长现有设备的寿命，减少电子垃圾。

> [!NOTE]
> 更早的 PSIA 不受支持：aiohikvision 关注的项目都没有使用它。如果你的摄像机没有更新的接口，请[提交 issue](https://github.com/webysther/aio-hikvision/issues)提出需求。

### `sdk` extra

> [!WARNING]
> - 仅在设备不支持通过 HTTP 使用 ISAPI，或需要只有 SDK 才有的功能（见下表）时才使用 `sdk`。
> - 请先更新设备固件，并检查设备是否已支持 ISAPI。
> - 海康威视仍在发布其 SDK，但不再推荐新项目使用它：它[建议通过其 API 集成](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/)。

`connect(host, username, password, sdk=True)` 通过 8000 端口发送同样的 ISAPI 请求：读取、修改和快照与通过 HTTP 时一样。固件必须具备 ISAPI，即使它不通过 HTTP 提供。事件和语音使用该端口自己的通道；下载和文件需要 HTTP。它只用 Python 编写，不含 SDK 的任何文件：我们读取了 SDK 的流量，并编写测试，直到本库发送的内容和得到的回答与之相同。读取、快照、移动侦测和对讲设备的报警已在真实的 DS-KD8003（V3.7.3）上核对；其余功能尚未在真实设备上试过，日志会说明这一点。

只有 SDK 才有的功能，以及 `sdk` 是否已支持：

| 只有 SDK 才有 | 使用 `sdk` |
|---|---|
| 只在 8000 端口应答的设备 | 是 |
| 呼叫室内机 | 是，尚未在真实设备上试过：`hik.indoor_station.ring()` |
| 在室内机上显示带文字和图片的通知 | 是，尚未在真实设备上试过：`hik.indoor_station.notify()` |
| 对讲设备的实时报警：SOS、智能锁…… | 是：`hik.door_station.alarms()` |
| 没有事件流的门口机的移动侦测 | 是：`hik.events` |
| 通过没有 ISAPI 双向音频的门口机讲话 | 是，尚未在真实设备上试过：`hik.door_station.talk()` |

### `cloud` extra

> [!WARNING]
> 据我们所知，还没有人用真实账户使用过它：它只用模拟的云测试过。海康威视没有公开 Hik-Connect 应用的 API 文档，随时可能更改它；我们也没有读过其条款对其他程序的规定。请使用专门创建的账户，把设备共享给它，并[告诉我们](https://github.com/webysther/aio-hikvision/issues)它是否有效。

它用 Hik-Connect 应用的用户名和密码访问您的网络无法到达的设备。`connect_cloud()` 返回与 `connect()` 相同的对象：

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

读取、更改和快照都可以这样使用。云自身提供的功能在账户上：用 `account.at(device)` 开门、处理呼叫、获取快照、实时视频、对讲和管理报警区域，用 `account.messages()` 接收响铃和报警：

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- 每个账户只保留一个 `CloudAccount`：它在第一次请求时登录，并自动续期会话。登录过于频繁的账户会被云拒绝。
- 登录要求验证码图片时会抛出 `CaptchaNeeded`：把 `await account.captcha()` 的图片给人看，再把读到的内容交给 `await account.answer_captcha(code)`。
- 开启了图像和视频加密的设备需要其标签上的验证码：`connect_cloud(account, device, verification_code=...)`，`account.at()` 也一样。
- 每个账户每秒最多发送五个请求，由其所有设备共享：连接一台设备需要几秒钟。
- 事件（`hik.events`）、下载和文件需要设备所在的网络。

`CloudAccount` 的第三个参数用来选择另一种途径。Hik-Connect for Teams 有官方 API，它使用该账户的密钥，并且只转发 XML 和 JSON：没有快照、视频、声音和消息。

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

如需自己的途径，请编写一个实现 `aiohikvision.CloudRoute` 的类。

此类设备的报告： `python -m aiohikvision report <serial> --cloud --username <user>`；使用 Teams 账户时则为 `--cloud europe --username <appKey>`。

## 其他项目

### 为什么又一个项目？

| 库 | 是什么 | 覆盖率 |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | Home Assistant 核心 [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) 集成所用的库 | 100% |
| [hikvision](https://github.com/fbradyirl/hikvision) | Home Assistant 核心 [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) 中旧款摄像机的移动侦测 | 100% |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | AX PRO 报警主机 | 100% |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | 通过 Hik-Connect 应用的云访问设备 | 100% |

| 项目 | 是什么 | 覆盖率 |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | 门口机和室内机：Hikvision Doorbell 加载项 | 100% |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | Home Assistant 中的摄像机和录像机；已不再维护，请迁移到 [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | Home Assistant 中的报警事件流；已不再维护，请迁移到 [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | 面向门口机的 SIP 服务器，通过 WebRTC 连接浏览器 | 100% |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | 通过门口机讲话，并在其上播放文件；自 2025 年 11 月起没有变化，要在 Home Assistant 中讲话请使用 [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100% |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | Home Assistant 中的门铃和门，通过 ISAPI | 100% |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | Home Assistant 中的二线制对讲，通过 Hikvision 的 SDK | 100% |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | 把门口机变成 Apple HomeKit 可视门铃 | 100% |

没有一个单独就够用：

![十二个海康威视项目，以部分重叠的圆表示：最大的有 103 项功能中的 41 项，要凑齐全部需要 10 个项目](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.zh-CN.svg)

于是发生了总会发生的事：

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="漫画：现有 14 个互相竞争的标准；有人做了一个涵盖所有人需求的标准；很快就有了 15 个互相竞争的标准"></a>

但有一点不同：[其他每个项目能做的](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md)，本库都能做：

![以集合表示 aiohikvision 对各项目的覆盖：每个项目是一个圆，功能越多圆越大，全部完整位于 aiohikvision 的圆内](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.zh-CN.svg)

从 hikvision 或 hikconnect [迁移到它](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md#迁移到它)，只需更改导入。

### 迁移到它

aiohikvision 的目标是成为各个海康威视项目所需的唯一一个库。
要从其他库迁移过来，请安装 `shim` extra 并更改导入；您的代码保持不变：

```bash
pip install "aiohikvision[shim]"
```

| 库 | 之前 | 之后 |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

每个替代模块都具有原库的全部方法，名称、参数、返回值和错误都相同，实际工作由 aiohikvision 完成。
各模块的 docstring 说明了与原库的不同之处。
新代码请直接使用 aiohikvision 自己的 API。

## 质量

4400 多个测试守护着这个库，只要下面任何一项失败，就不会发布：

- **100% 覆盖率**。这是最低要求，不是目标：99.99% 时 CI 就会失败。
- **mypy strict**，覆盖库及其测试。
- **警告即错误**：依赖项中的弃用内容会先让测试失败，而不是先影响到你。

## 开发

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

测试从不接触真实设备：它们针对实测设备的替身（`tests/fakes`）运行，回答均已匿名化。要试用真实设备，把 `.env.example` 复制为 `.env`（git 会忽略它），填入设备的地址和账号，然后运行 `uv run pytest -m device -s`：这些测试只读取（任何可能改变设备的请求都会在发出之前失败），并打印它们测得的结果。上面的示例读取相同的变量：`set -a; . ./.env; set +a` 会把它们导出到你的 shell。
