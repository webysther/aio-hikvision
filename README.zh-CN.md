<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · **中文** · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · [العربية](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md) · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/pypi/l/aiohikvision)](https://github.com/webysther/aio-hikvision/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

面向海康威视（Hikvision）设备的 asyncio 库：通过 ISAPI 访问摄像机、录像机和门口机，并处理可视对讲门口机的 SIP 通话。它有完整的类型标注，不依赖 Home Assistant，只安装你用到的部分。它的目标是成为 Home Assistant 上各个海康威视项目所需的唯一一个库；它的第一个用户是 [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station)。

它接触过的每一台设备之所以能正常工作，都是因为有人发来了那台设备的报告。下一台可以是你的：下面的步骤只需五分钟。

## 你的设备，一步一步来

### 1. 安装

```sh
pip install "aiohikvision[isapi]"
```

需要 Python 3.13 或更高版本。库的每个部分都是一个 extra（可选依赖），默认安装不带任何依赖：

| Extra | 安装内容 | 用途 |
|---|---|---|
| （无） | 无 | 数据模型、设备之间的差异（`behaviours`）、错误类型 |
| `isapi` | aiohttp, yarl, defusedxml | `HikvisionClient`、`Device`、`DoorStation`：设备的 HTTP API |
| `rtp` | audioop-lts | RTP 和 G.711：通话的双向声音 |
| `rtsp` | av (PyAV) | 实时视频（`camera.live()`、`LiveHub`）；用 PyAV 读取的通话视频（`VideoSource.PYAV`） |
| `sip` | `[rtp]`, aiosipua | 门口机的 SIP 通话 |
| `crypto` | `[isapi]`, cryptography | 录像的加密节目流（program stream） |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | 通话视频，由 aiortc 接收（`VideoSource.AIORTC`；`VideoSource.PYAV` 只需要 PyAV）；aiortc 的 RTP 解析器（`RtpParser.AIORTC`） |
| `all` | 全部 | |

在没有安装对应 extra 的情况下使用某个部分，会抛出 `MissingExtra`，它会告诉你需要安装什么。

### 2. 认识你的设备

`aiohikvision.connect(...)` 只读取一次，而且只用 GET 请求，了解设备是谁、能做什么、行为如何。设备上的任何东西都不会被改动。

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

在一台 DS-KD8003 门口机上，它会输出：

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915 · door_station
Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102> rtsp://192.0.2.10:554/Streaming/Channels/101
```

用 `aiohikvision.connect(..., session=session)` 把你应用的 `aiohttp` 会话交给它。`hik.camera` 会列出设备的码流（`camera.streams`），抓拍一张图片（`snapshot()`），并给出每路码流的 RTSP 地址（`stream_url()`）。

## 事件与控制

`hik.events` 列出设备通知的事件并跟踪其状态。设备停止发送事件后，事件会在五秒后关闭；不支持事件的设备其 `hik.events` 为 `None`。摄像机可通过 `detections()` 查询侦测，并用 `switch()` 切换。`hik.ports` 列出报警输入和继电器输出；`io_states()` 读取状态，`set_output()` 控制输出。还可查询磁盘、重启设备、搜索和下载录像、设置图像、配置隐私遮挡及 PTZ。

### 3. 生成设备报告

报告包含库从设备读取的全部内容，以及库从中得出的结论：设备的各项文档（已**匿名化**：不含账号、地址、序列号、MAC，也不含你起的名称）、设备展示的功能域（domains）以及库对每个功能域的支持方式、库采用的行为（behaviours）及其原因，还有库没能识别的内容。在终端中运行：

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

带 `!` 的行就是库对你的设备还缺少的东西：无法识别的值、读取失败的文档，或者还没有适用于你的型号和固件的规则。在你自己的代码中，`await hik.report()` 会返回同样的报告（`report.to_json()`）。

### 4. 发送报告

请先读一遍这个文件：其中不应包含任何关于你家的信息，你也可以删掉任何不想分享的内容。然后[提交一份设备报告](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)，附上该文件，并说明哪些功能正常、哪些不正常。一份报告会变成测试的 fixture、适用于你的型号和固件的规则，以及你的设备所需的服务：库对每一台设备都以同样的方式不断改进。

### 5. 出现问题时

库的调试日志很简短，只说重要的事，而且只说一次：

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

- 设备是如何被识别的：型号和固件、设备展示的功能域及每个功能域的支持方式、非默认的行为以及设定这些行为的规则；
- 设备的码流：首次读取时，以及发生变化时；
- 每个失败的请求：第一次失败时，以及设备重新响应时；成功的请求不会产生任何日志。

把这份日志和报告一起附到 issue 中。在 Home Assistant 中，为该集成打开**启用调试日志**（Enable debug logging）：库的日志也会随之记录。

## 更深入的内容

库分为三个层级：`connect()` 和 `Hikvision` 回答集成最常见的问题；`Device` 及其服务提供带类型的设备能力；`IsapiLink` 和解析器则可完整访问每份 ISAPI 文档。需要更多控制时再向下使用一层。每个更高层只依赖紧邻的下一层。

不同型号及固件可能有不同表现。`Behaviours` 描述这些差异，`KNOWN_RULES` 为已测量的设备应用相应规则。可以将自己的规则传给 `connect(..., rules=...)`；`overrides=BehaviourPatch(...)` 的优先级高于所有规则。代码读取解析后的行为，而不是直接判断型号。

门口机的 `hik.door_station` 提供门、输入、输出、设置和扬声器。SIP 通话由 `CallServer` 接收，应用可以应答、拒绝或挂断；通话中，`call.push(frame)` 发送 G.711 音频，`CallServer(on_audio=...)` 接收门口机的音频。门口机需要 40 ms 的 RTP 音频包，SIP 只应启用 G.711。详见[混合通话设计](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md)、[SIP 通话音频设计](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md)和[实测结果](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md)。

库支持设备识别、摄像机和码流、事件、侦测与 I/O、录像、图像设置、PTZ、录像机及门口机 SIP 通话，也支持实时视频：用 PyAV 读取 RTSP，并以浏览器 WebCodecs 可直接解码的数据块交付（`camera.live()`、`LiveHub`，详见[英文 README](https://github.com/webysther/aio-hikvision/blob/main/README.md#live-video)）。迁移指南：[pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md)、[hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md)和[对讲项目](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md)。

开发检查：`uv sync`、`uv run pytest --cov`、`uv run mypy`、`uv run ruff check .` 和 `uv run ruff format --check .`。测试使用 `tests/fakes` 中的设备模拟，不会连接真实设备。

许可证为 MIT；从 [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) 派生的 ISAPI 层、digest 认证及相关测试和模拟设备保留 [Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE)。Hikvision 是其所有者的商标，本项目与其无关联。其他细节请参阅[英文 README](https://github.com/webysther/aio-hikvision/blob/main/README.md)。
