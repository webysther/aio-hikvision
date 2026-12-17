<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · **العربية** · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![tests: 4400+](https://img.shields.io/badge/tests-4400%2B-brightgreen)](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الجودة)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

<div dir="rtl">

المكتبة لأجهزة Hikvision: كل الأجهزة والبروتوكولات، بلا تنازلات.

```sh
pip install "aiohikvision[all]"
```

| مبني عليها | في Home Assistant |
| ---------------------------------------------------------------------------------------------------- | ------------------------------------------------------ |
| [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | الكاميرات وأجهزة التسجيل وأجهزة الباب |
| [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | محطة داخلية افتراضية لجهاز الباب |

وهي تغطي أيضًا [كل ميزات أكثر من 10 مشاريع](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#لماذا-مشروع-آخر).

## المحتويات

- [ما الذي تصل إليه](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#ما-الذي-تصل-إليه)
- [الخطوات الأولى](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الخطوات-الأولى)
  - [صورة وتدفق](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#صورة-وتدفق)
  - [ما الذي يدعمه](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#ما-الذي-يدعمه)
  - [أحداثه](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#أحداثه)
  - [ما الذي تبدّله](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#ما-الذي-تبدّله)
  - [الفيديو المباشر](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الفيديو-المباشر)
- [أجهزة الباب](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#أجهزة-الباب)
  - [الأبواب ومكبر الصوت](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الأبواب-ومكبر-الصوت)
  - [مكالماته عبر SIP](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#مكالماته-عبر-sip)
- [ساعدنا على دعم جهازك](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#ساعدنا-على-دعم-جهازك)
- [عندما لا يعمل شيء](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#عندما-لا-يعمل-شيء)
- [للمتقدمين](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#للمتقدمين)
  - [ثلاثة مستويات](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#ثلاثة-مستويات)
  - [كيف تختلف الأجهزة](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#كيف-تختلف-الأجهزة)
- [كل ما تفعله](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#كل-ما-تفعله)
  - [الجهاز: `hik`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الجهاز-hik)
  - [الكاميرا: `hik.camera`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الكاميرا-hikcamera)
  - [الأحداث: `hik.events`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الأحداث-hikevents)
  - [جهاز الباب: `hik.door_station`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#جهاز-الباب-hikdoor_station)
  - [محطة داخلية: `hik.indoor_station`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#محطة-داخلية-hikindoor_station)
  - [لوحة إنذار: `hik.alarm_panel`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#لوحة-إنذار-hikalarm_panel)
  - [عبر السحابة: `[cloud]`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#عبر-السحابة-cloud)
  - [المكالمات عبر SIP: `[sip]`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#المكالمات-عبر-sip-sip)
  - [الفيديو المباشر: `[rtsp]`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الفيديو-المباشر-rtsp)
  - [المستوى 2: `hik.device`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#المستوى-2-hikdevice)
  - [الأخطاء](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الأخطاء)
- [الإضافات الاختيارية (Extras)](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الإضافات-الاختيارية-extras)
  - [الـ extra ‏`cgi`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الـ-extra-cgi)
  - [الـ extra ‏`sdk`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الـ-extra-sdk)
  - [الـ extra ‏`cloud`](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الـ-extra-cloud)
- [مشاريع أخرى](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#مشاريع-أخرى)
  - [لماذا مشروع آخر؟](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#لماذا-مشروع-آخر)
  - [الترحيل إليها](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الترحيل-إليها)
- [الجودة](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الجودة)
- [التطوير](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#التطوير)

## ما الذي تصل إليه

| الجهاز | | ما تحصل عليه |
|---|---|---|
| [الكاميرات](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#cameras) | `hik.camera` | الصور والفيديو المباشر والتسجيلات والاكتشافات وPTZ؛ وعدّ الأشخاص والوجوه ولوحات السيارات ودرجات الحرارة |
| [أجهزة التسجيل](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#recorders) | `hik.cameras` | الأمر نفسه لكل كاميرا يسجّلها، وأقراصه والكاميرات التي يصل إليها |
| [أجهزة الباب](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations) | `hik.door_station` | الأبواب والمكالمات والتحدث والأشخاص والبطاقات وكلمات المرور وشاشة اللمس، والاتصال الداخلي المرئي كله |
| [المحطات الداخلية](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#indoor-stations) | `hik.indoor_station` | مشهدها وإنذارها ومرحّلاتها ومكالماتها؛ والرنين عليها وعرض إشعار على شاشتها |
| [التحكم في الدخول](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.device` | بصمات الأصابع والوجوه وقارئات البطاقات، والخطط الأسبوعية للأبواب والأشخاص |
| [لوحات الإنذار AX PRO](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#other-devices) | `hik.alarm_panel` | أقسامها ومناطقها، والتفعيل والإيقاف وتجاوز المناطق |

كل نوع بالتفصيل، وكيف تتعرّف عليه المكتبة، والتقارير الواردة وما لا يزال مجهولًا: [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md).

<!-- device_tables.py: tested devices -->

<details>
<summary>الأجهزة المُختبَرة (82)</summary>

| الجهاز | الطراز | البرنامج الثابت | مُختبَر |
|---|---|---|---|
| الكاميرات | DS-2CD1047G3H-LIU | V5.11.0 | جزئيًا |
| الكاميرات | DS-2CD1343G2-LIU | V5.8.10 | جزئيًا |
| الكاميرات | DS-2CD1643G2-LIZSU | V5.8.10 | جزئيًا |
| الكاميرات | DS-2CD20126G3-IUY | V5.8.3 | نعم |
| الكاميرات | DS-2CD2023G2-IU | V5.7.0 | نعم |
| الكاميرات | DS-2CD2046G2-IU | V5.7.17 | جزئيًا |
| الكاميرات | DS-2CD2132F-IS | V5.2.5 | جزئيًا |
| الكاميرات | DS-2CD2146G2-ISU | V5.7.17 | جزئيًا |
| الكاميرات | DS-2CD2187G3-LIS2UY | V5.8.40 | نعم |
| الكاميرات | DS-2CD2346G2-ISU/SL | V5.7.23 | نعم |
| الكاميرات | DS-2CD2347G3-LIS2UY/SL | V5.8.13 \| V5.11.1 | جزئيًا |
| الكاميرات | DS-2CD2347G3-LIY | V5.8.13 | جزئيًا |
| الكاميرات | DS-2CD2366G2-ISU/SL | V5.7.13 | جزئيًا |
| الكاميرات | DS-2CD2386G2-ISU/SL | V5.7.18 | جزئيًا |
| الكاميرات | DS-2CD2387G2P-LSU/SL | V5.7.20 | نعم |
| الكاميرات | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | نعم |
| الكاميرات | DS-2CD2425FWD-IW | V5.5.5 | جزئيًا |
| الكاميرات | DS-2CD2443G0-IW | V5.6.5 | جزئيًا |
| الكاميرات | DS-2CD2532F-IWS | V5.2.0 | جزئيًا |
| الكاميرات | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | نعم |
| الكاميرات | DS-2CD2T47G1-L | V5.6.820 | جزئيًا |
| الكاميرات | DS-2CD2T87G2-L | V5.7.23 | نعم |
| الكاميرات | DS-2CD4A26FWD-IZS/P | V5.4.7 | جزئيًا |
| الكاميرات | DS-I253M(C) | V5.7.3 | نعم |
| الكاميرات | DS-2DE3A400BW-DE | V5.8.0 | جزئيًا |
| الكاميرات | DS-2DE5425IW-AE(T5)(B) | V5.8.13 | نعم |
| الكاميرات | DS-2SC3Q140MY-TE | V5.7.12 | جزئيًا |
| الكاميرات | DS-2SE4C425MWG-E/26 | V5.8.1 | جزئيًا |
| الكاميرات | PTZ-N4MP-P | V5.8.1 | جزئيًا |
| الكاميرات | DS-2TD1228-2/QA | V5.5.98 | جزئيًا |
| أجهزة التسجيل | DS-7104HQHI-K1 | V3.5.37 | نعم |
| أجهزة التسجيل | DS-7108HQHI-K1 | V4.20.000 \| V4.30.301 | جزئيًا |
| أجهزة التسجيل | DS-7108N-SN/P | V3.0.13 | جزئيًا |
| أجهزة التسجيل | DS-7208HQHI-K1 | V4.20.000 | جزئيًا |
| أجهزة التسجيل | DS-7208HQHI-K1/E | V4.30.210 | جزئيًا |
| أجهزة التسجيل | DS-7608NI-E2/A | V3.4.92 | جزئيًا |
| أجهزة التسجيل | DS-7608NI-I2 | V4.31.108 | جزئيًا |
| أجهزة التسجيل | DS-7608NI-I2/8P | V4.50.015 | جزئيًا |
| أجهزة التسجيل | DS-7608NI-K1/8P | V4.75.206 | جزئيًا |
| أجهزة التسجيل | DS-7608NI-K2 | V4.32.115 | جزئيًا |
| أجهزة التسجيل | DS-7608NI-Q2/8P | V4.75.200 | جزئيًا |
| أجهزة التسجيل | DS-7608NXI-I2/8P/4S | V4.1.18 | نعم |
| أجهزة التسجيل | DS-7608NXI-I2/8P/S | V5.04.066 | نعم |
| أجهزة التسجيل | DS-7608NXI-K2/8P | V4.76.015 | جزئيًا |
| أجهزة التسجيل | DS-7616NI-E2/16P | V3.4.96 | جزئيًا |
| أجهزة التسجيل | DS-7616NI-K2 | V4.74.210 | جزئيًا |
| أجهزة التسجيل | DS-7616NI-M2/16P | V4.61.430 | جزئيًا |
| أجهزة التسجيل | DS-7616NI-Q2/16P | V4.30.097 | جزئيًا |
| أجهزة التسجيل | DS-7616NXI-K2 | V4.76.005 | جزئيًا |
| أجهزة التسجيل | DS-7616NXI-K2(D) | V4.84.100 | جزئيًا |
| أجهزة التسجيل | DS-7732NI-M4 | V5.03.010 \| V5.03.020 | جزئيًا |
| أجهزة التسجيل | DS-7932N-Z4/X(B) | V4.84.000 | جزئيًا |
| أجهزة التسجيل | ERI-K104-P4 | V3.4.100 | جزئيًا |
| أجهزة التسجيل | HWN-2108MH-8P | V4.30.300 \| V4.74.115 | جزئيًا |
| أجهزة التسجيل | HWN-4108MH | V4.32.110 | جزئيًا |
| أجهزة التسجيل | iDS-7204HUHI-M1/E | V4.75.011 | جزئيًا |
| أجهزة التسجيل | iDS-7204HUHI-M1/FA/A | V4.26.120 | جزئيًا |
| أجهزة التسجيل | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 | جزئيًا |
| أجهزة التسجيل | iDS-7208HUHI-M1/S | V4.26.131 | جزئيًا |
| أجهزة التسجيل | N46PCK | V4.30.216 | جزئيًا |
| أجهزة التسجيل | NVR-104MH-C/4P | V4.83.006 | جزئيًا |
| أجهزة الباب | DS-KD-TDM | V1.0.3 | نعم |
| أجهزة الباب | DS-KD8003-IME1(B) | V3.7.1 \| V3.7.3 | نعم |
| أجهزة الباب | DS-KV6113-PE1(C) | V2.2.57 \| V3.7.0 | نعم |
| أجهزة الباب | DS-KV6113-WPE1(C) | V2.2.65 | نعم |
| أجهزة الباب | DS-KV8213-WME1(C) | V2.2.77 | جزئيًا |
| أجهزة الباب | DS-KV9503-WBE1 | V2.3.5 \| V2.3.13 | جزئيًا |
| أجهزة الباب | VDM10-VM-POE-2.0 | V3.7.1 | جزئيًا |
| المحطات الداخلية | DS-KH6320-WTE1 | V2.2.20 | جزئيًا |
| المحطات الداخلية | DS-KH8301-WT | V1.5.1 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PHA20-P | V1.3.2 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PWA32-HG | V1.0.8 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PWA48-E-WB | V1.2.9 \| V1.3.0 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PWA48-M-WB | V1.2.51 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PWA64-L-WE | V1.2.9 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PWA96-M-WB/12V | V1.2.8 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PWA96-M-WE | V1.2.9 | جزئيًا |
| لوحات الإنذار AX PRO | DS-PWA96-M2H-WE | V1.2.88 | جزئيًا |
| التحكم في الدخول | DS-K1T341AM | V3.2.30 | جزئيًا |
| التحكم في الدخول | DS-K1T341M | V3.2.30 | جزئيًا |
| التحكم في الدخول | DS-K1T342MFWX | V3.16.1 | جزئيًا |
| التحكم في الدخول | DS-K1T343MWX | V3.14.0 | جزئيًا |

من أين جاء كل منها: [الأجهزة المُختبَرة](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#tested-devices).

</details>

<!-- /device_tables.py -->

| الطريق | Extra | لأجل |
|---|---|---|
| HTTP وHTTPS ‏(ISAPI) | `isapi` | كل شيء عدا المكالمات والفيديو المباشر |
| HTTP، بمسارات ما قبل ISAPI ‏(CGI) | `cgi` | الكاميرات القديمة من دون ISAPI: الفيديو والصورة وPTZ واكتشاف الحركة والأحداث |
| RTSP | `rtsp` | الفيديو المباشر للمتصفحات |
| SIP وRTP | `sip` | مكالمات أجهزة الباب |
| المنفذ 8000، منفذ SDK الخاص بـ Hikvision، من دون الـ SDK | `sdk` | الأجهزة التي لا تصل إليها ISAPI عبر HTTP، والرنين والإشعارات |
| سحابة Hikvision، بحساب تطبيق Hik-Connect | `cloud` | الأجهزة خارج شبكتك |

لا تدعم ONVIF ولا ISUP ‏(EHome) ولا [PSIA](#الـ-extra-cgi)، ولا تبحث عن الأجهزة في الشبكة (SADP). لم يُجرَّب جزء منها قط على جهاز حقيقي: [ساعدنا على دعم جهازك](#ساعدنا-على-دعم-جهازك).

## الخطوات الأولى

اتصل، واسأل الجهاز عن هويته:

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

يقرأ `connect` الجهاز مرة واحدة، بطلبات GET فقط: لا يتغير شيء عليه. وكل ما يلي ينطلق
من `hik`؛ وكل دالة مدرجة في
[كل ما تفعله](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#كل-ما-تفعله).

### صورة وتدفق

<details>
<summary>مثال</summary>

كل كاميرا في الجهاز تلتقط صورة وتعطي عنوان RTSP الخاص بها:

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

كلاهما يأخذ التدفق الرئيسي؛ أما `camera.snapshot(StreamKind.SUB)` فتأخذ التدفق الفرعي،
وهو صورة أصغر. للكاميرا أو لجهاز الباب كاميرا واحدة، `hik.camera`؛ ولجهاز التسجيل كاميرا
لكل قناة، `hik.cameras`. تقول `await hik.channels()` من أين تأتي كل واحدة:
الكاميرا التي يصل إليها جهاز التسجيل (`channel.name`، و`channel.online` الآن)، أو كاميرا
الجهاز نفسه (`channel.local`).

</details>

### ما الذي يدعمه

<details>
<summary>مثال</summary>

يقول `hik.kind` ما هو الجهاز، ويقول `hik.supports` ما يستطيع فعله:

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

القيمة `None` في `Supports` تعني أن الجهاز لم يُفصح.

</details>

### أحداثه

<details>
<summary>مثال</summary>

يقول `hik.events` أي الأحداث يرسل الجهاز إشعارات بها، ويتابعها أثناء تشغيلها
وإطفائها:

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

الحدث الذي يتوقف الجهاز عن إرساله يُطفأ بعد 5 ثوانٍ: كثير منها لا يقول متى ينتهي. يشغّل
التكامل `hik.events.run()` مهمةً مستقلة، ويشترك لكل كيان
`hik.events.subscribe(entity.update, source)`، فيقرأ الكيان بعدها
`hik.events.state(source)`. والجهاز الذي بلا أحداث تكون قيمة `hik.events` فيه None.

يخدم تدفق التنبيهات عميلًا واحدًا في كل مرة في بعض الأجهزة (جهاز باب يمسك تدفقه جهاز
تسجيل يرفض الباقين). ويمكن لجهاز كهذا أن يرسل أحداثه إلى مضيف إشعارات: تُوجّه
`hik.device.events.set_alarm_server(AlarmServer(id, host, port, path))` إحدى خاناته إلى
خادم وتقرأها من جديد، ويسلّم الخادم كل رسالة مُرسَلة إلى
`hik.events.push(body, content_type)`، التي تغيّر الحالات نفسها وتُعلم المشتركين أنفسهم،
مع التدفق أو بدونه.

</details>

### ما الذي تبدّله

<details>
<summary>مثال</summary>

تقول الكاميرا أي عمليات الكشف تشغّلها، وتبدّلها؛ ويسرد الجهاز مدخلات الإنذار
ومخرجات المرحّل:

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

تقول `await hik.io_states()` أي المدخلات في حالة إنذار وأي المخرجات قيد التشغيل،
وتقول `await hik.disks()` على ماذا يسجّل الجهاز، وتعيد `await hik.reboot()` تشغيله.
وللكاميرا أيضًا تسجيلاتها (`recorded_days()` و`recordings(start, end)` و
`download()`)، وإعدادات صورتها كما تصفها قدراتها
(`image()` و`set_image()`)، وقناع الخصوصية، وPTZ (`presets()` و`goto()` و`move()` و
`stop()`، و`step()` لتحريكها خطوة).

</details>

### الفيديو المباشر

<details>
<summary>مثال</summary>

تشغّل `camera.live()` تدفقًا عبر RTSP (باستخدام [PyAV](https://pyav.basswood-io.com/)، أي
FFmpeg الذي يأتي مع Home Assistant أصلًا) وتمرّره دون فك ترميزه، كما تأخذه فاكّات ترميز
[WebCodecs](https://developer.mozilla.org/docs/Web/API/WebCodecs_API) في المتصفح:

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

مرّرها إلى المتصفح كما تصل: `DecoderConfig` هي `decoder.configure({codec})`،
وكل `VideoChunk` هو `EncodedVideoChunk` (`type` مفتاحي أو فرقي، و`timestamp` بالميكروثانية،
و`data` بصيغة Annex B). كل ترميز تعرضه الكاميرا ويفك المتصفح ترميزه يعمل:
H.264 وH.265 (حيث يفك المتصفح ترميزه: اسأل `VideoDecoder.isConfigSupported`)، وMJPEG
التي أجزاؤها صور JPEG (الترميز `jpeg`). وتضيف `live(audio=True)` الصوت:
`AudioConfig`، ثم `AudioChunk`s لـ `AudioDecoder` (G.711 أو AAC أو Opus).

يتشارك مشاهدو التدفق جلسة RTSP واحدة، تنتهي بعد 10 ثوانٍ من مغادرة آخرهم: فالجهاز لا
يخدم إلا عددًا قليلًا منها. ويبدأ المشاهد الجديد فورًا، من آخر صورة مفتاحية.
تشغّل `python -m aiohikvision live <address>` تدفقًا لمدة 10 ثوانٍ من الطرفية، وتقول
كيف وصل: ترميزه، والوقت الذي استغرقته الصورة الأولى، وعدد الصور في الثانية.

</details>

## أجهزة الباب

### الأبواب ومكبر الصوت

لجهاز الباب `hik.door_station`: يفتح الأبواب، ويقول ما لدى جهاز الباب،
ويشغّل الصوت عبر مكبر صوته خارج المكالمة:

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

تقرأ `await door.read_overview()` ما تعرضه الصفحة الرئيسية في صفحة الويب الخاصة به:
الأشخاص والبطاقات وبصمات الأصابع وإدخالات سجل الدخول، لكل منها `Capacity(used, total)`؛
وهل شبكته السلكية متصلة وهل هو متصل بـ Hik-Connect؛ وأجهزة الباب والمحطات
الداخلية المرتبطة به، `LinkedDevices(online, offline)`. وما لا يجيب عنه يكون None.

تضم `door.people` الأشخاص الذين يسمح لهم بالدخول وبطاقاتهم: اقرأهم، وأضف شخصًا أو غيّره
(أبوابه، ومتى يجوز له فتحها)، وأعطِ بطاقة أو خذها. الأسماء وأرقام البطاقات
وكلمات المرور بيانات شخصية: لا تسجلها المكتبة أبدًا، ولا تعيد أي كلمة مرور.
تضبط `set_door_password()` إحدى كلمات مرور الأبواب العامة الـ 16، التي تفتح قفلًا من
لوحة المفاتيح؛ وما كان مضبوطًا منها تُزال أولًا بـ `remove_door_passwords()`، التي
لا يقبلها جهاز الباب إلا بكلمة مرور الحساب، كما تطلبها صفحة الويب الخاصة به.

### مكالماته عبر SIP

يتصل جهاز الباب عبر SIP (`pip install "aiohikvision[sip]"`): المكتبة هي
خادم خط VoIP الخاص به، وترد على مكالماته أو ترفضها أو تنهيها
([لماذا SIP](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)):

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

أثناء مكالمة تم الرد عليها، ترسل `call.push(frame)` ميكروفونك إلى الباب (G.711،
في حزم ملفه التعريفي)، وتمرّر `CallServer(on_audio=...)` صوت الباب
([لماذا](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip)).
يختار `rtp_parser` ما يقرأ RTP الخاص به: `RtpParser.STDLIB` (الافتراضي، المكتبة
القياسية) أو `RtpParser.AIORTC` (محلل aiortc، مع الـ extra `video`). وقيمهما
سلاسل نصية، فيمكن للتطبيق أن يعرض الاختيار على شكل خيار.
لاستقبال صورة H.264 من الباب عبر تلك المكالمة بدلًا من RTSP، اضبط
`video=VideoAnswer.RECEIVE` (كل مكالمة) أو أجب بـ `answer(call_id,
video=VideoAnswer.RECEIVE)` (تلك المكالمة)، واختر ما يستقبلها:
`video_source=VideoSource.AIORTC` (الافتراضي، الـ extra `video`) أو `VideoSource.PYAV`
(PyAV فقط، الـ extra `rtsp`). اقرأها بـ `async with call.watch() as view`، كمشاهد في
`LiveHub` (`DecoderConfig`، ثم `VideoChunk`s من آخر صورة مفتاحية، وتنتهي مع
المكالمة)، أو خذ كل عنصر بـ `on_video(call, item)`. والفيديو الذي لا يمكن أن يبدأ يترك
المكالمة مجابًا عليها بدونه (`call.receives_video`).

`CallServer(rtp_ports=range(40000, 40100))` يُبقي المكالمات على منافذ UDP هذه، لحاوية لا تستخدم شبكة
المضيف. و`Registrar(passwords={"100": "…"})` يطلب من جهاز الباب كلمة مرور خطه. و`CallHistory` يحفظ
مكالمات الأيام الماضية في ملف:

```python
from pathlib import Path

from aiohikvision import CallHistory

history = CallHistory(Path("calls.db"), picture=lambda call: camera.snapshot())
await history.open()
calls = CallServer(transport, advertise=my_ip, on_change=history.take)
for past in await history.calls():  # الأحدث أولًا؛ وتُحذف ما تجاوزت 30 يومًا
    print(past.started_at, past.caller, past.outcome)  # أُجيبت أو رُفضت أو فاتت
```

لتسمع صفحة ويب الباب وتتحدث إليه عبر WebRTC، يجيب `BrowserSound` (الـ extra `webrtc`) عن عرضها. يبقى
الصوت G.711 الخاص بالباب؛ ولا يُسأل أي خادم خارج شبكتك:

```python
from aiohikvision import BrowserSound

browser = BrowserSound(call.microphone.codec, on_sound=call.push)
answer = await browser.answer(offer)  # الـ SDP من RTCPeerConnection في الصفحة، وما يُعاد إليها
browser.play(sound)  # كل مقطع من on_audio
```

وبالعكس، يمكن لخادم المكالمات أن يكون تحويلة لدى خادم SIP آخر، فترنّ مكالماته
بالطريقة نفسها. يبقى جهاز الباب كما هو، وتظل المحطة الداخلية من Hikvision ترنّ أيضًا:

```python
from aiohikvision import ExtensionAccount, indoor_extension

extension = calls.register(indoor_extension(indoor_ip, password))  # extension 5 of an indoor station
extension = calls.register(ExtensionAccount(server, "200", password))  # of Asterisk, FreePBX, VoIP Stack
```

يبيّن `extension.state` هل قبلها الخادم. وتطلب المحطات الداخلية أن تضيف التحويلة
إليها أولًا؛ وقد اختُبر هذا مع بديل، ولم يُجرَّب بعد على محطة حقيقية.

يشغّل `scripts/door_server.py` المكتبة بوصفها خادم جهاز باب حقيقي، من
الطرفية. وما يفعله جهاز الباب، مقيسًا، موجود في
[DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-measured):
وجّه خط VoIP الخاص به إلى خادمك، واضبط صوت SIP فيه على G.711 فقط.

## ساعدنا على دعم جهازك

أنشئ تقرير جهازك وأرسله إلينا:

```sh
python -m aiohikvision report 192.0.2.10 --username admin
```

يطلب كلمة المرور، ويطبع ما تفهمه المكتبة عن الجهاز، ويكتب ملفًا. يحتوي الملف على
إجابات الجهاز، **مجهَّلة الهوية** (بلا حساب أو عنوان أو رقم تسلسلي أو أسماء)، والأسطر
المعلَّمة بـ `!` هي ما تفتقده المكتبة لأجله. اقرأه، ثم
[افتح تقرير جهاز](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)
وأرفقه: فيتحول إلى اختبار، وإلى دعم لطرازك.

يعرض [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md)
ما نعرفه عن كل نوع من الأجهزة، وما الذي أسفر عنه كل تقرير.

لسجل التصحيح، فعّل المسجِّل `aiohikvision`:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

يقول مرة واحدة كيف تم التعرف على الجهاز، وتدفقاته، وكل طلب يفشل،
ولا يقول شيئًا عن الطلبات التي تنجح.

## عندما لا يعمل شيء

تصنع Hikvision أجهزة أكثر بكثير مما لدينا. بعض ما تكتبه aiohikvision على الأجهزة يتبع وثائق
Hikvision ولم يُجرَّب قط على جهاز حقيقي: يقول السجل ذلك عند أول استخدام. أما الباقي فلم يُكتب بعد
ويرفع `NotImplementedYet` الذي يقول ما الناقص. يمكنك تغيير ذلك، بدءًا من الأسهل:

- **[أرسل تقرير جهازك](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#ساعدنا-على-دعم-جهازك).** الأسطر المعلَّمة بـ `+` فيه هي ما يقدمه جهازك
  ولا تستطيع aiohikvision فعله بعد: قل أيها تحتاج.
- **أخبرنا هل نجح الأمر** عندما يقول السجل إن شيئًا لم يُجرَّب قط: يستغرق ذلك دقيقة، ويختفي
  التنبيه للجميع.
- **جرّب نسخة تجريبية.** نحن نكتبها، وأنت تخبرنا هل عملت.
- **أعِر جهازًا أو تبرع به**، حتى لو كان قديمًا أو فيه جزء معطّل. اذكر ذلك في الـ issue،
  دون عنوانك: نتفق على انفراد على طريقة إرساله.

## للمتقدمين

### ثلاثة مستويات

بُنيت المكتبة على ثلاثة مستويات، مثل constructs في
[AWS CDK](https://docs.aws.amazon.com/cdk/v2/guide/constructs.html). كل مستوى مصنوع من
المستوى الذي تحته، ويجيب بشيفرة أقل، وهو أقل مرونة؛ وحين لا
يكفي واحد، انزل إلى الذي تحته:

| المستوى | ماذا | طريق النزول |
|---|---|---|
| 3 | `aiohikvision.connect()` ← `Hikvision` و`Camera` و`Supports`: الأسئلة التي يطرحها أي تكامل | `hik.device` |
| 2 | `Device`: الهوية، والقدرات، وقواعد كل طراز وبرنامج ثابت، وخدمة لكل مجال (`device.streaming`) | `device.link` |
| 1 | `IsapiLink` والمحللات: مستند ISAPI واحد في كل مرة، كاملًا | |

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

### كيف تختلف الأجهزة

تختلف الأجهزة بحسب الطراز، وبحسب البرنامج الثابت للطراز نفسه: يشغّل DS-KD8003 صوت
المكالمة ببطء ما لم تحمل كل حزمة RTP مدة 40 ms. كل اختلاف هو سلوك (behaviour)،
تحدده قواعد الطراز والبرنامج الثابت (`KNOWN_RULES`، ومعها مكان رؤية كل واحدة).

![ما تفعله معظم أجهزة Hikvision على شكل خطوط، وأين يكسرها كل برنامج ثابت: 7 أجهزة لا يتشابه منها اثنان، ثلاثة منها بالإصدار نفسه V2.2.53](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/firmware.ar.svg)

أين شوهدت كل واحدة، من دون جهاز ولا extra: قاست هذه المكتبة أحد الأجهزة،
وأبلغت مشاريع أخرى عن البقية:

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

وللجهاز الذي لا تعرفه المكتبة بعد، قدّم قواعدك:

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

تتغلب `overrides=BehaviourPatch(...)` على كل قاعدة.

## كل ما تفعله

كل دالة، بحسب ما تنتمي إليه. التي عليها علامة *write* تغيّر الجهاز، وتقرأ
ما كتبته من جديد.

### الجهاز: `hik`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `async with aiohikvision.connect(host, username, password) as hik` | يتصل ويقرأ الجهاز مرة واحدة، بطلبات GET فقط؛ والخروج من الكتلة يغلقه. الخيارات: `session=` (جلسة aiohttp)، و`port=`، و`https=`، و`ssl_context=`، و`trusted=`، و`session_login=`، و`allow_basic_over_http=`، و`rtsp_port=`، و`rules=`، و`overrides=` |
| `hik.id`, `name`, `model`, `serial`, `firmware` | من هو؛ و`id` ثابت، للمعرّفات الفريدة |
| `hik.kind` | `Kind.CAMERA` أو `RECORDER` أو `DOOR_STATION` أو `INDOOR_STATION` أو `OTHER` |
| `hik.supports` | ما يستطيع فعله: لقطة، وتدفق، وأحداث، وذكاء، وPTZ، وصوت في الاتجاهين، وإنترفون، وأبواب، وعطلات، ومدخلات، ومخرجات (None حيث لا يقول) |
| `hik.cameras`, `hik.camera` | كاميراته، واحدة لكل قناة؛ و`camera` هي الأولى |
| `await hik.channels()` | من أين تأتي كل كاميرا: من جهاز تسجيل (`name`، و`online` الآن) أو من الجهاز نفسه (`local`) |
| `hik.events` | أحداثه (أدناه)؛ وNone عندما لا يكون له أحداث |
| `hik.ports` | مدخلات الإنذار ومخرجات المرحّل، وتلك الخاصة بكاميرات جهاز التسجيل أيضًا |
| `await hik.io_states()` | هل كل مدخل في حالة إنذار وكل مخرج قيد التشغيل |
| `await hik.set_output(port, on=)` | يشغّل مخرج مرحّل أو يطفئه (*write*) |
| `await hik.disks()` | الأقراص أو NAS التي يسجّل عليها: الحالة والسعة والمساحة الفارغة |
| `await hik.reboot()` | يعيد تشغيله (*write*): لا يمكن الوصول إليه لدقيقة أو دقيقتين |
| `hik.door_station` | أبوابه وإعداداته ومكبر صوته (أدناه)، عندما يكون جهاز باب |
| `hik.indoor_station` | مشهدها وإنذارها ومرحّلاتها ومكالماتها (أدناه)، عندما يكون محطة داخلية |
| `hik.alarm_panel` | أقسامها ومناطقها (أدناه)، عندما يكون لوحة إنذار AX PRO |
| `await hik.report()` | ما هو وما يجيب به، مجهَّل الهوية، لتقرير جهاز |
| `await hik.check()` | يسأل من هو: يطلق خطأ الجهاز المتوقف أو الذي يرفض الحساب |
| `hik.device` | المستوى 2 (أدناه) |

</details>

### الكاميرا: `hik.camera`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `await camera.snapshot(stream)` | صورة JPEG الآن، من التدفق الرئيسي ما لم يكن `StreamKind.SUB` أو معرّف تدفق |
| `await camera.stream_url(stream, credentials=)` | عنوان RTSP الخاص بها، على المنفذ الذي يبلّغ عنه الجهاز؛ و`credentials=False` لتسجيله في السجل |
| `camera.main`, `camera.sub` | تدفقاتها، عندما يسردها الجهاز |
| `camera.live(stream, audio=)` | مشاهد للتدفق المباشر لـ WebCodecs (`[rtsp]`)، مشترك مع المشاهدين الآخرين |
| `await camera.detections()` | كل عملية كشف تشغّلها (`Detection.MOTION` و`LINE_CROSSING` و`INTRUSION` و`FACE` و`PIR`…)، وهل هي قيد التشغيل |
| `await camera.switch(detection, on=)` | يشغّل عملية كشف أو يطفئها مع الإبقاء على إعداداتها (*write*) |
| `await camera.recorded_days(year, month)` | أيام الشهر التي فيها تسجيلات |
| `await camera.recordings(start, end)` | التسجيلات التي تتقاطع مع فترة، الأقدم أولًا |
| `camera.download(recording)` | ملف مسجَّل، قطعة قطعة (`async for`) |
| `await camera.image()` | كل إعداد من إعدادات صورتها، مع مداه أو خياراته وقيمته |
| `await camera.set_image(setting, value)` | يغيّر إعدادًا واحدًا من إعدادات الصورة (*write*) |
| `await camera.privacy_mask()`, `set_privacy_mask(on=)` | هل قناع الخصوصية مفعّل؛ ويشغّله أو يطفئه (*write*) |
| `await camera.text_overlays()`, `set_text_overlay(overlay, text=, enabled=)` | النصوص التي تكتبها فوق صورتها؛ ويغيّر أحدها، ولا يكتب إلا ما تغيّر (*write*) |
| `await camera.presets()`, `goto(preset)` | الإعدادات المسبقة لـ PTZ؛ ويتجه إلى أحدها |
| `await camera.move(pan=, tilt=, zoom=)`, `stop()` | يتحرك حتى `stop()`، وكل سرعة من -100 إلى 100 |
| `await camera.step(direction)` | يحرّكها خطوة واحدة: `pan_left` و`tilt_up` و`zoom_in`… |

</details>

### الأحداث: `hik.events`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `events.sources` | الأحداث التي يرسل بها إشعارات: `EventSource(type, channel)`، و`source.kind` (`motion` لـ `vmd`) |
| `async for source, state in events.watch()` | كل حدث يُشغَّل أو يُطفأ، مع إبقاء تدفق التنبيهات يعمل خلال ذلك |
| `await events.run()` | يُبقي تدفق التنبيهات مفتوحًا حتى الإلغاء، للمشتركين |
| `events.subscribe(callback, source)` | يستدعي الدالة عندما يتغير مصدر (أي مصدر، إن كان None)؛ ويعيد دالة إلغاء الاشتراك |
| `events.state(source)` | حالته: `active` و`changed` و`count`؛ والحدث الذي يتوقف عن إرساله يُطفأ بعد 5 s |
| `events.push(body, content_type)` | يأخذ إشعارًا أرسله الجهاز إلى مضيف إشعارات، كما يفعل التدفق |

</details>

### جهاز الباب: `hik.door_station`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `door.info` | ما لديه: `doors` و`locks` و`door_name(door)` و`inputs` و`outputs` و`call_buttons` و`sub_modules` و`talk` |
| `await door.open_door(door)` | يفتح بابًا: ينبّض قفله (*write*)؛ و`NotALock` عندما لا يقود مخرجه أي قفل |
| `await door.hold_door_open(door, held=)` | يُبقي بابًا مفتوحًا، أو يعيده إلى وضعه العادي (*write*) |
| `await door.read_door_modes()` | هل كل باب يتبع قفله أم مُبقى مفتوحًا |
| `await door.call_status()` | خامل أو يرن أو في مكالمة |
| `async for ring in door.rings()` | كل رنّة عند بدئها، ثم هل أُجيبت أم فاتت، من حالة المكالمة وحدها: لجهاز باب يتصل بمحطة داخلية أخرى |
| `await door.talk(on_end, on_sound=)` | يفتح مكبر صوته خارج المكالمة (صوت ISAPI في الاتجاهين): `send()` و`play()` و`close()`؛ ومع `on_sound=` يعطي ما يسمعه ميكروفونه في الأثناء |
| `await door.read_settings()`, `read_setting_values(settings)` | الإعدادات التي يعرضها (مستويات الصوت، ومدة فتح الباب واسمه، والصورة، والتنبيه الصوتي، والتدفقات، والشاشة…) وقيمها |
| `await door.write_setting(setting, value)` | يغيّر واحدًا منها (*write*) |
| `await door.read_inputs()`, `read_outputs()` | ما تقرؤه مدخلاته وما تقوده مخرجاته |
| `await door.read_access_events()` | ما يقوله سجل الدخول منذ آخر قراءة: كيف فُتحت الأبواب، وإنذاراته |
| `await door.read_overview()` | الصفحة الرئيسية في صفحة الويب الخاصة به: الأشخاص والبطاقات وبصمات الأصابع وإدخالات السجل (`Capacity`)، والشبكة، والأجهزة المرتبطة |
| `door.people` | الأشخاص الذين يسمح لهم بالدخول وبطاقاتهم: `persons()` و`person(no)` و`cards()` و`card(no)` |
| `door.people.set_person(no, name, doors=, validity=)`, `remove_person(no)` | يضيف شخصًا أو يغيّره، ويزيل شخصًا وبطاقاته (*write*) |
| `door.people.add_card(no, card)`, `remove_card(card)`, `remove_cards(no)` | بطاقات شخص (*write*) |
| `await door.read_door_passwords()` | أي كلمات مرور أبوابه مضبوطة (وليس ما هي أبدًا) |
| `await door.set_door_password(name, code, lock=, alias=)`, `remove_door_passwords(*names)` | يضبط كلمة مرور باب عامة لم تُضبط بعد، ويزيل بعضها (*write*) |
| `await door.read_caller()` | جهاز المكالمة: المبنى والوحدة والطابق والمنطقة والرقم والنوع |
| `await door.read_clock()` | الوقت الذي يحتفظ به |
| `await door.read_health()` | المعالج، وكم عميلًا يبثّ منه |
| `await door.read_video_clients()` | من يشغل جلسات الفيديو لديه: عنوان كل جلسة |
| `await door.read_voip_line(line)`, `point_voip_line(server, port)` | خادم SIP الذي يسجّل خط VoIP الخاص به معه؛ ويوجّهه إلى خادمك (*write*) |
| `await door.read_voip_first()`, `ring_voip_first()` | هل خط VoIP يرن أولًا؛ ويجعله كذلك (*write*) |
| `await door.read_p2p()` | هل تتصل خطوط VoIP الخاصة به عبر P2P بدلًا من التسجيل |
| `door.voip` | حساب كل خط SIP، لدى أي خادم أو مقسم هاتفي: `register(VoipAccount(server=…, number=…, password=…))` و`wait_registered()` و`lines()` و`limits()`؛ والأرقام التي يتصل بها عبر P2P؛ وبرامج ترميزه (*write*) |
| `await door.read_ringback()`, `read_ringback_limits()` | النغمة التي يسمعها الزائر أثناء الرنين، وما يمكن أن تكون |
| `await door.set_ringback(name, wav)`, `remove_ringback()` | يستورد ملف WAV نغمةً لذلك، أو يزيلها (*write*) |
| `door.screen` | شاشته التي تعمل باللمس: `pictures()` و`add_picture()` و`remove_picture()` و`program()` و`show()` و`text()` و`set_text()` و`limits()` |
| `door.station`, `buttons`, `phone_book`, `lifts` | بقية الاتصال الداخلي المرئي: موقعه وروابطه، وأزرار الاتصال، والأرقام التي يتصل بها، والمصاعد |
| `async with door.alarms() as alarms` | كل إنذار فور حدوثه، عبر المنفذ 8000 فقط (`[sdk]`) |

</details>

### محطة داخلية: `hik.indoor_station`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `indoor.info` | ما لديها: مشاهدها ومرحّلاتها وأوامر المكالمات |
| `await indoor.read_scene()`, `set_scene(scene)` | مشهد المنزل (`Scene.HOME` و`OUT`…)؛ ويغيّره (*write*) |
| `await indoor.read_alarm()`, `set_alarm(armed=)` | هل إنذارها مفعّل؛ ويفعّله أو يوقفه (*write*) |
| `await indoor.read_relays()`, `set_relay(relay, on=)` | مرحّلاتها؛ ويبدّل واحدًا منها (*write*) |
| `await indoor.call_status()` | خاملة أو ترنّ أو في مكالمة |
| `await indoor.answer_call()`, `reject_call()`, `hang_up()` | يجيب عن مكالمتها أو يرفضها أو ينهيها (*write*) |
| `await indoor.open_door(door)` | يفتح بابًا لجهاز الباب المرتبط بها (*write*) |
| `async with indoor.ring() as ring`, `ring.wait()` | يرنّ عليها ويخبر بما يفعله أهل المنزل، عبر المنفذ 8000 فقط (`[sdk]`، *write*) |
| `await indoor.notify(title, text, picture=)` | يعرض إشعارًا على شاشتها، عبر المنفذ 8000 فقط (`[sdk]`، *write*) |

</details>

### لوحة إنذار: `hik.alarm_panel`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `await panel.status()` | حالتها كاملة، مع الملحقات والبطاريات |
| `await panel.partitions()` | كل قسم: هل هو مفعّل وكيف، وهل هو في حالة إنذار |
| `await panel.zones()` | كل منطقة: كاشفها، وهل هي مفعّلة أو متجاوَزة أو في حالة إنذار |
| `await panel.arm_away(partition)`, `arm_stay(partition)` | يفعّل قسمًا أو كل الأقسام، والمكان خالٍ أو فيه أشخاص (*write*) |
| `await panel.disarm(partition)`, `clear_alarm(partition)` | يوقف تفعيله؛ ويمسح إنذاراته (*write*) |
| `await panel.bypass(zone)`, `end_bypass(zone)` | يستثني منطقة من التفعيل؛ ويعيد مراقبتها (*write*) |

</details>

### عبر السحابة: `[cloud]`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `aiohikvision.CloudAccount(username, password, route=)` | حساب في تطبيق Hik-Connect؛ ويختار `route=` طريقًا آخر |
| `await account.devices()` | أجهزته: الاسم والطراز والرقم التسلسلي، وهل كل منها متصل |
| `async with aiohikvision.connect_cloud(account, device) as hik` | الجهاز، بالكائن نفسه الذي تعيده `connect()` |
| `account.at(device)` | ما تفعله السحابة بجهاز: `open_door()` و`snapshot()` و`live()` و`talk()` و`read_call()` و`answer_call()` و`reject_call()` و`hang_up()` و`cameras()` و`areas` |
| `async for message in account.messages()` | الرنين والإنذارات والأجهزة التي انقطعت، فور حدوثها |

</details>

### المكالمات عبر SIP: `[sip]`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `Transport(local_addr, allowed_hosts=, on_dropped=)` | منفذ UDP، لا يسمع إلا أجهزة الباب التي يعرفها؛ و`on_dropped` يتلقى عنوان كل datagram آخر (جهاز باب خلف NAT في موجّه) |
| `CallServer(transport, advertise=, on_change=, on_audio=, registrar=, profiles=, rtp_ports=)` | خادم خط VoIP لجهاز الباب: يرنّ، ويرد ويرفض وينهي بأمر، على المنافذ التي تحددها (`rtp_ports=range(…)`) |
| `await calls.start()`, `stop()` | يصغي؛ وينهي كل شيء ويرفضه، ثم يتوقف |
| `await calls.answer(call_id, video=)` | يرد على مكالمة ترنّ (200 OK) |
| `await calls.reject(call_id, code)` | يرفضها؛ ومع 486 يعرض الباب "مشغول" |
| `await calls.hangup(call_id)` | ينهي مكالمة تم الرد عليها (BYE) |
| `calls.current(door)` | مكالمة جهاز الباب التي لم تنتهِ |
| `calls.register(account, on_change=)` | يجعله تحويلة لدى خادم SIP آخر، ومنه المحطة الداخلية: ترنّ مكالماته هنا؛ و`unregister(extension)` يلغيها |
| `calls.send_digit(call_id, "#")` | يضغط زرًا من أزرار الهاتف أثناء مكالمة تم الرد عليها: `#` يطلب من المحطة الداخلية فتح الباب |
| `call.state`, `end_reason` | `CallState.RINGING` و`ANSWERED` و`ENDED`؛ ولماذا انتهت (`EndReason`) |
| `call.push(frame)` | يرسل إطار G.711 مدته 20 ms من الميكروفون إلى الباب (`[rtp]`) |
| `call.watch()` | مشاهد لفيديو الباب عبر المكالمة، مثل مشاهد `camera.live()` |
| `Registrar(passwords=)` | يقبل REGISTER من أجهزة الباب: `registration(host)`؛ ومع `passwords=` يطلب من كل خط كلمة مروره |
| `CallHistory(path, keep=, picture=)` | مكالمات الأيام الماضية في ملف SQLite، مع صورة لكل منها: `calls()` و`picture(id)` و`remove(id)` و`clear()`؛ و`take` فيه هو `on_change` الخاص بـ `CallServer` |
| `BrowserSound(codec, on_sound=, on_end=, ice_servers=)` | صوت الباب في المتصفح عبر WebRTC، في الاتجاهين: `answer(offer)` و`play(sound)` و`close()` (`[webrtc]`) |
| `SipPeerProfile.of(behaviours)` | كيف يريد جهاز الباب صوته (حزم 40 ms في DS-KD8003) |

</details>

### الفيديو المباشر: `[rtsp]`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `async with camera.live() as view` | ينضم إلى جلسة التدفق؛ و`async for` تعطي `DecoderConfig`، ثم `VideoChunk`s من آخر صورة مفتاحية |
| `live(audio=True)` | يضيف `AudioConfig` و`AudioChunk`s (G.711 وAAC وOpus) |
| `hik.hub`, `LiveHub` | جلسات الجهاز، جلسة RTSP واحدة لكل تدفق، تنتهي بعد 10 s من مغادرة آخر مشاهد |

</details>

### المستوى 2: `hik.device`

<details>
<summary>الدوال</summary>

| | ما تفعله |
|---|---|
| `device.identity`, `capabilities`, `behaviours` | من هو بالتفصيل؛ وما يقول إنه يستطيع فعله (`support(Domain.PTZ)`)؛ وكيف يتصرف حيث تختلف الأجهزة |
| `device.system` | `clock()` و`holidays()` و`set_holiday()` و`protocols()` و`proxy_channels()` و`reboot()` |
| `device.streaming` | `streams()` و`snapshot(stream, width=, height=)` و`rtsp_url()` و`sessions()` |
| `device.events` | `sources()` و`alarm_servers()` و`set_alarm_server(AlarmServer(...))` |
| `device.io` | `ports()` و`states()` و`switch()` و`armed()` و`arm()` |
| `device.detections`, `storage`, `recordings`, `image`, `privacy`, `ptz`, `intercom` | خدمة لكل مجال؛ وNone حيث لا يملك الجهاز واحدة |
| `device.areas`, `schedules`, `overlays` | أين تنظر عمليات كشف الكاميرا، والأسبوع الذي تكون فيه مفعّلة، والتاريخ والاسم فوق الصورة |
| `device.counting`, `queues`, `heat_map`, `faces`, `plates`, `thermal` | ما تعدّه الكاميرا وتتعرّف عليه وتقيسه: الأشخاص والطوابير والوجوه ولوحات السيارات (والحواجز) ودرجات الحرارة |
| `device.recorder`, `recorder_cameras`, `logs`, `network`, `accounts` | ما يُسجَّل ومتى، والكاميرات التي يصل إليها المسجّل، وسجل الجهاز وشبكته وحساباته |
| `device.plans`, `biometrics`, `readers`, `alarm_panel_config` | الخطط الأسبوعية للأبواب والأشخاص، وبصمات الأصابع والوجوه، وقارئات البطاقات؛ وكيفية إعداد لوحة الإنذار |
| `device.link` | المستوى 1: `read_xml()` و`read_json()` و`read_text()` و`read_bytes()` و`write_xml()` و`call()` |
| `device.report()`, `summary()` | التقرير المجهَّل الهوية؛ وكيف تم التعرف عليه، للسجل |

</details>

### الأخطاء

<details>
<summary>كل الأخطاء</summary>

كل خطأ هو `HikvisionError`:

| | متى |
|---|---|
| `BadCredentials` | رفض الجهاز الحساب، بعد تحدٍّ جديد |
| `LockedOut` | قفل الحساب أو عنواننا؛ وتتوقف المكتبة قبل أن تصل إلى ذلك |
| `Forbidden` | ينقص الحساب صلاحية |
| `Unreachable` | لا اتصال، أو لا إجابة في الوقت المناسب |
| `SdkPortOnly` | لا يجيب عبر HTTP، لكن المنفذ 8000 يجيب: اتصل باستخدام `sdk=True`. وهو من نوع `Unreachable` |
| `Unsupported` | غير موجود في هذا الجهاز أو البرنامج الثابت |
| `DeviceRejected` | فهم ورفض (قيمة سيئة، أو مشغول)؛ و`VerifyMismatch` عندما يقرأ قيمة أخرى عند القراءة من جديد، و`PictureRefused` لصورة الشاشة، و`NoCall` عندما يقول إنه لا توجد لديه مكالمة للرد عليها أو رفضها أو إنهائها |
| `InsecureAuth` | يطلب مصادقة تكشف كلمة المرور (Basic عبر HTTP العادي) |
| `NotIsapi`, `NotADoorStation`, `NotALock` | ليس جهاز ISAPI؛ ليس جهاز باب؛ بابٌ لا يقود مخرجه أي قفل |
| `RtspError`, `RtspAuthFailed`, `SessionsExhausted`, `UnsupportedCodec` | تعذّر فتح التدفق؛ رُفض الحساب؛ لم تبقَ جلسة فيديو؛ لا ترميز يفك المتصفح ترميزه |
| `MissingExtra` | جزء استُخدم دون الـ extra الخاص به (وهو أيضًا `ImportError`) |
| `NotImplementedYet` | لا تفعل aiohikvision ذلك بعد؛ لم يُرسل شيء |
| `CaptchaNeeded`, `VerificationCodeNeeded` | تطلب السحابة رمز captcha (وهو `BadCredentials`)؛ أو رمز التحقق لجهاز مشفّر ناقص أو خاطئ |

`CallError` (أمر لمكالمة غير موجودة، أو ليست في تلك الحالة) و
`TalkError` (تعذّر فتح مكبر الصوت) يأتيان من المكالمات والتحدث.

تفعل `python -m aiohikvision report <address>` و`live <address>` الشيء نفسه من الطرفية.

</details>

## الإضافات الاختيارية (Extras)

كل جزء هو extra؛ والتثبيت الافتراضي بلا اعتماديات، والجزء المستخدم دون
الـ extra الخاص به يطلق `MissingExtra`، الذي يقول ما يجب تثبيته.

| Extra | ما يثبّته | الغرض |
|---|---|---|
| `isapi` | aiohttp, yarl, defusedxml | الأجهزة عبر ISAPI: كل ما سبق عدا المكالمات |
| `rtsp` | av (PyAV) | الفيديو المباشر (`camera.live()`، `LiveHub`)؛ وفيديو المكالمة مقروءًا عبر PyAV (`VideoSource.PYAV`) |
| `sip` | aiosipua | مكالمات أجهزة الباب |
| `rtp` | audioop-lts | RTP وG.711: صوت المكالمات |
| `crypto` | cryptography | تدفقات البرنامج المشفّرة للتسجيلات |
| `cgi` | `[isapi]` | الكاميرات القديمة التي فيها CGI الخاص بـ Hikvision وليس فيها ISAPI ([اقرأ هذا أولًا](#الـ-extra-cgi)) |
| `sdk` | cryptography | ISAPI واللقطات عبر المنفذ 8000، منفذ SDK الخاص بـ Hikvision: فقط لما لا يصل إليه ISAPI عبر HTTP ([اقرأ هذا أولًا](#الـ-extra-sdk)) |
| `cloud` | aiohttp, yarl, defusedxml, cryptography | جهاز لا تصل إليه شبكتك، عبر سحابة Hikvision، باسم المستخدم وكلمة المرور في تطبيق Hik-Connect ([اقرأ هذا أولًا](#الـ-extra-cloud)) |
| `video` | `[rtp,rtsp]`, aiortc 1.17.2 | فيديو المكالمة، يُستقبل عبر aiortc (`VideoSource.AIORTC`؛ أما `VideoSource.PYAV` فيحتاج إلى PyAV فقط)؛ ومحلل RTP الخاص بـ aiortc (`RtpParser.AIORTC`) |
| `webrtc` | `[rtp,rtsp]`, aiortc 1.17.2 | صوت جهاز الباب في المتصفح، في الاتجاهين، عبر WebRTC (`BrowserSound`) |
| `shim` | `[isapi,cloud]` | بدائل hikvision وhikconnect ([طريقة استخدامها](#الترحيل-إليها)) |
| `all` | كل شيء | |

<a id="cgi-extra"></a>

### الـ extra ‏`cgi`

> [!WARNING]
> - استخدم `cgi` فقط لكاميرا لا تدعم ISAPI.
> - حدّث أولًا البرنامج الثابت للكاميرا، وتحقّق مما إذا صارت تدعم ISAPI.
> - [أنهت Hikvision دعم CGI في كاميرات IP في يونيو
>   2022](https://www.hikvision.com/content/dam/hikvision/en/support/notice/Hikvision-discontinues-CGI-support-in-IP-cameras.pdf):
>   على المشاريع الجديدة أن تستخدم ISAPI.
> - قد لا تقبل كاميرا بهذا القِدم إلا تسجيل الدخول Basic، وعبر HTTP يستطيع أي شخص في الشبكة قراءة كلمة
>   المرور. يرفضه `connect()` ما لم تمرّر `allow_basic_over_http=True`.

‏CGI هو ما كانت عليه ISAPI قبل أن تحصل على بادئتها: الموارد نفسها، من دون `/ISAPI` في البداية. لا يوجد ما
تختاره: عندما لا تدعم الكاميرا ISAPI، يبحث `connect()` عن CGI فيها ويستخدمه، وعندها تكون قيمة
`hik.device.link.cgi` هي `True`. وقد اختُبر على أجهزة محاكاة فقط:
[أخبرنا](https://github.com/webysther/aio-hikvision/issues) إن كان يعمل على كاميرتك.

| مسار CGI | ما تحصل عليه |
|---|---|
| `/System` | ما هي الكاميرا، وساعتها وسجلّها وأقراصها: `hik.name`, `hik.reboot()`, `hik.device.system`, `hik.device.logs`, `hik.device.storage` |
| `/Streaming` | صورها والفيديو: `hik.camera.snapshot()`, `hik.camera.live()` |
| `/Image`, `/Video` | إعدادات الصورة وما يُكتب فوقها: `hik.device.image`, `hik.device.overlays` |
| `/MotionDetection` | اكتشاف الحركة فيها وأين تبحث عنها: `hik.camera.switch(Detection.MOTION, on=True)`, `hik.device.areas` |
| `/Event` | الأحداث لحظة وقوعها، ومتى يكون كل منها مفعّلًا: `hik.events`, `hik.device.schedules` |
| `/Record` | متى تسجّل: `hik.device.recorder` |
| `/PTZCtrl` | تحريكها ومواضعها المحفوظة: `hik.camera.move()`, `hik.camera.presets()`, `hik.device.ptz` |
| `/IO` | مداخل الإنذار ومخارجه: `hik.ports`, `hik.set_output()` |
| `/Network` | شبكتها: `hik.device.network` |

ولا يوجد أكثر من ذلك: ينقص ما أضافته ISAPI لاحقًا، مثل الاكتشافات الذكية والبحث في التسجيلات. وباستثناء
تشغيل اكتشاف الحركة وإيقافه، لم يُجرَّب تغيير كاميرا بهذه الطريقة على جهاز حقيقي: يذكر السجل ذلك في المرة الأولى.

![من PSIA إلى ISAPI مرورًا بالـ SDK وCGI](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/apis.ar.svg)

لماذا ندعم شيئًا بهذا القِدم؟ لا ينبغي أن تتحول كاميرا ما زالت تعمل إلى نفايات لأن واجهتها البرمجية
قديمة. وهذا هو السبب الذي يذكره Home Assistant للتحكم في الأجهزة عبر
[الأشعة تحت الحمراء](https://www.home-assistant.io/blog/2026/04/01/release-20264/) وعبر
[الترددات الراديوية](https://www.home-assistant.io/blog/2026/05/06/release-20265/): إطالة عمر
الأجهزة الموجودة وتقليل النفايات الإلكترونية.

> [!NOTE]
> أما PSIA، وهي أقدم من ذلك، فغير مدعومة: لا يستخدمها أي من المشاريع التي تتابعها aiohikvision. إن لم
> يكن في كاميرتك ما هو أحدث، [فافتح issue](https://github.com/webysther/aio-hikvision/issues) واطلبها.

<a id="sdk-extra"></a>

### الـ extra ‏`sdk`

> [!WARNING]
> - استخدم `sdk` فقط لجهاز لا يدعم ISAPI عبر HTTP، أو لشيء لا يوجد إلا عبر الـ SDK (القائمة
>   أدناه).
> - حدّث أولًا البرنامج الثابت للجهاز، وتحقّق مما إذا صار يدعم ISAPI.
> - ما زالت Hikvision تصدر الـ SDK الخاص بها، لكنها لم تعد توصي به للمشاريع الجديدة: فهي [توصي
>   بالتكامل عبر واجهة API الخاصة
>   بها](https://pro-av.hikvision.com/en/support/tools/hitools/clf4633a00e385d6ea/).

يرسل `connect(host, username, password, sdk=True)` طلبات ISAPI نفسها عبر المنفذ 8000: تعمل
القراءة والتغييرات واللقطات كما عبر HTTP. يجب أن يكون ISAPI موجودًا في البرنامج الثابت، حتى إن
لم يقدّمه عبر HTTP. أما الأحداث والصوت فيمرّان عبر قنوات المنفذ نفسه، وتحتاج التنزيلات والملفات
إلى HTTP. وهو بلغة Python فقط، بلا أي ملف من الـ SDK: قُرئت حركة بيانات الـ SDK، وكُتبت
اختبارات إلى أن صارت المكتبة ترسل الشيء نفسه وتتلقى الإجابات نفسها. تم التحقق من القراءة
واللقطات والحركة وإنذارات جهاز الاتصال الداخلي على جهاز DS-KD8003 (V3.7.3) حقيقي؛ أما الباقي
فلم يُجرَّب بعد على جهاز حقيقي، والسجل يذكر ذلك.

ما لا يوجد إلا عبر الـ SDK، وهل يفعله `sdk`:

| فقط عبر الـ SDK | مع `sdk` |
|---|---|
| جهاز لا يجيب إلا على المنفذ 8000 | نعم |
| الاتصال بمحطة داخلية | نعم، لم يُجرَّب بعد على جهاز حقيقي: `hik.indoor_station.ring()` |
| إشعار بنص وصورة على محطة داخلية | نعم، لم يُجرَّب بعد على جهاز حقيقي: `hik.indoor_station.notify()` |
| إنذارات جهاز الاتصال الداخلي لحظة حدوثها: SOS، القفل الذكي… | نعم: `hik.door_station.alarms()` |
| حركة جهاز باب بلا تدفق أحداث | نعم: `hik.events` |
| التحدث عبر جهاز باب بلا صوت ثنائي الاتجاه عبر ISAPI | نعم، لم يُجرَّب بعد على جهاز حقيقي: `hik.door_station.talk()` |

<a id="cloud-extra"></a>

### الـ extra ‏`cloud`

> [!WARNING]
> لا نعلم أن أحدًا استخدمه بحساب حقيقي: لم يُختبر إلا على سحابات محاكاة. لا توثّق Hikvision الواجهة
> البرمجية لتطبيق Hik-Connect وقد تغيّرها في أي وقت، ولم نقرأ ما تقوله شروطها عن البرامج الأخرى. استخدم
> حسابًا أُنشئ لهذا الغرض وشورِكت الأجهزة معه، [وأخبرنا](https://github.com/webysther/aio-hikvision/issues) هل نجح.

يصل إلى جهاز لا تصل إليه شبكتك، باسم المستخدم وكلمة المرور في تطبيق Hik-Connect. وتعيد
`connect_cloud()` الكائن نفسه الذي تعيده `connect()`:

```python
async with aiohikvision.CloudAccount(username, password) as account:
    for device in await account.devices():
        async with aiohikvision.connect_cloud(account, device) as hik:
            print(hik.model, hik.firmware)
```

تعمل القراءة والتغيير واللقطات بهذه الطريقة. أما ما تفعله السحابة بنفسها فتجده في الحساب: الأبواب
والمكالمات واللقطات والفيديو المباشر والتحدث ومناطق الإنذار عبر `account.at(device)`، والرنين والإنذارات عبر
`account.messages()`:

```python
door = account.at(device)
await door.open_door(1)
picture = await door.snapshot()
async for message in account.messages():
    print(message.kind, message.serial)
```

- احتفظ بكائن `CloudAccount` واحد لكل حساب: يسجّل الدخول عند أول طلب ويجدّد جلسته. ترفض السحابة حسابًا
  يسجّل الدخول أكثر من اللازم.
- عندما يطلب تسجيل الدخول رمز captcha يُرفع الاستثناء `CaptchaNeeded`: اعرض صورة
  `await account.captcha()` على شخص، ومرّر ما قرأه إلى `await account.answer_captcha(code)`.
- الجهاز الذي فُعّل فيه تشفير الصور والفيديو يحتاج إلى رمز التحقق المكتوب على ملصقه:
  `connect_cloud(account, device, verification_code=...)`، وكذلك في `account.at()`.
- يرسل الحساب خمسة طلبات في الثانية على الأكثر تتقاسمها أجهزته: يستغرق الاتصال بجهاز عدة ثوانٍ.
- الأحداث (`hik.events`) والتنزيلات والملفات تحتاج إلى شبكة الجهاز.

يختار الوسيط الثالث في `CloudAccount` طريقًا آخر. لدى Hik-Connect for Teams واجهة رسمية تستخدم مفاتيح
حسابها ولا تمرّر إلا XML وJSON: لا لقطات ولا فيديو ولا صوت ولا رسائل.

```python
route = aiohikvision.HikConnectTeams(aiohikvision.CloudRegion.EUROPE)
account = aiohikvision.CloudAccount(app_key, secret_key, route)
```

ولطريق خاص بك، اكتب صنفًا ينفّذ `aiohikvision.CloudRoute`.

تقرير جهاز كهذا: `python -m aiohikvision report <serial> --cloud --username <user>`،
أو، بحساب Teams، ‏`--cloud europe --username <appKey>`.

## مشاريع أخرى

### لماذا مشروع آخر؟

| المكتبة | ما هو | التغطية |
|---|---|--:|
| [pyHik](https://github.com/mezz64/pyHik) | مكتبة تكامل [`hikvision`](https://www.home-assistant.io/integrations/hikvision/) في نواة Home Assistant | 100% |
| [hikvision](https://github.com/fbradyirl/hikvision) | كشف الحركة في الكاميرات القديمة لتكامل [`hikvisioncam`](https://www.home-assistant.io/integrations/hikvisioncam/) في نواة Home Assistant | 100% |
| [hikaxpro](https://github.com/petrleocompel/hikaxpro) | لوحة الإنذار AX PRO | 100% |
| [hikconnect](https://github.com/tomasbedrich/hikconnect) | الأجهزة عبر سحابة تطبيق Hik-Connect | 100% |

| المشروع | ما هو | التغطية |
|---|---|--:|
| [Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) | أجهزة الباب والمحطات الداخلية: إضافة Hikvision Doorbell | 100% |
| [hikvision_next](https://github.com/maciej-or/hikvision_next) | الكاميرات وأجهزة التسجيل في Home Assistant؛ لم يعد يُصان، انتقل إلى [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [homeassistant_hikvision](https://github.com/corvis/homeassistant_hikvision) | تدفق التنبيهات في Home Assistant؛ لم يعد يُصان، انتقل إلى [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge) | 100% |
| [sip-indoor-station](https://github.com/arturzx/sip-indoor-station) | خادم SIP لأجهزة الباب، متصل بالمتصفح عبر WebRTC | 100% |
| [hikvision-doorbell-server](https://github.com/acardace/hikvision-doorbell-server) | يتحدث عبر جهاز الباب ويشغّل الملفات عليه؛ بلا تغيير منذ نوفمبر 2025، وللتحدث من Home Assistant استخدم [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station) | 100% |
| [hikvision-intercom-hass-integration](https://github.com/schmidt-gabriel/hikvision-intercom-hass-integration) | الجرس والأبواب في Home Assistant، عبر ISAPI | 100% |
| [hikvision-intercom](https://github.com/TimLuist1/hikvision-intercom) | أنظمة إنترفون بسلكين في Home Assistant، عبر SDK الخاص بـ Hikvision | 100% |
| [intercom-homekit](https://github.com/DmytryS/intercom-homekit) | جهاز الباب كجرس باب بالفيديو في Apple HomeKit | 100% |

لا يكفي أيٌّ منها وحده:

![اثنا عشر مشروعًا لأجهزة Hikvision على شكل دوائر تتقاطع جزئيًا: أكبرها فيه 41 من 103 ميزات، ولا تكتمل إلا بجمع 10 مشاريع](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/projects.ar.svg)

فحدث ما يحدث دائمًا:

<a href="https://xkcd.com/927/"><img src="https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/xkcd-927.svg" width="100%" alt="رسم هزلي: هناك 14 معيارًا متنافسًا؛ يضع أحدهم معيارًا يغطي حالات استخدام الجميع؛ وسرعان ما يصبح هناك 15 معيارًا متنافسًا"></a>

مع فارق واحد: هذه المكتبة تفعل [ما يفعله كل مشروع من المشاريع الأخرى](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md):

![ما تغطيه aiohikvision من كل مشروع، على شكل مجموعات: كل مشروع دائرة بحجم ميزاته، بكاملها داخل دائرة aiohikvision](https://raw.githubusercontent.com/webysther/aio-hikvision/main/assets/coverage.ar.svg)

[الترحيل إليها](https://github.com/webysther/aio-hikvision/blob/main/README.ar.md#الترحيل-إليها) من hikvision أو
hikconnect هو تغيير سطر الاستيراد.

### الترحيل إليها

تطمح aiohikvision إلى أن تكون المكتبة الوحيدة التي تحتاجها مشاريع Hikvision.
للانتقال من مكتبة أخرى، ثبّت الـ extra `shim` وغيّر سطر الاستيراد، وتبقى شيفرتك كما هي:

```bash
pip install "aiohikvision[shim]"
```

| المكتبة | قبل | بعد |
|---|---|---|
| hikvision | `from hikvision.api import CreateDevice` | `from aiohikvision.shim.hikvision.api import CreateDevice` |
| hikconnect | `from hikconnect.api import HikConnect` | `from aiohikvision.shim.hikconnect.api import HikConnect` |

لكل بديل جميع دوال الأصل، بالأسماء والوسائط والإجابات والأخطاء نفسها، وaiohikvision هي التي تنجز
العمل. وتوضّح docstring كل وحدة مواضع الاختلاف.
وللشيفرة الجديدة، الأفضل استخدام واجهة aiohikvision نفسها.

## الجودة

أكثر من 4400 اختبار تحفظ تماسك المكتبة، ولا يصدر شيء ما دام واحد مما يلي يفشل:

- **تغطية 100%.** إنها الحد الأدنى لا هدف: عند 99.99% يفشل CI.
- **mypy strict**، على المكتبة واختباراتها.
- **التحذيرات أخطاء**: أي شيء مهجور في إحدى التبعيات يُفشل الاختبارات قبل أن يصل إليك.

## التطوير

```sh
uv sync
uv run pytest -n auto --dist worksteal --cov
uv run mypy
uv run ruff check . && uv run ruff format --check .
```

لا تصل الاختبارات إلى أي جهاز أبدًا: بل تعمل على نسخ وهمية من الأجهزة التي جرى قياسها
(`tests/fakes`)، بإجابات مجهَّلة الهوية. ولتجربة جهاز حقيقي، انسخ `.env.example` إلى `.env`
(يتجاهله git)، واملأ عنوانه وحسابه، وشغّل `uv run pytest -m device -s`:
هذه الاختبارات تقرأ فقط (أي طلب قد يغيّر الجهاز يفشل قبل أن يغادر)، وتطبع
ما قاسته. والأمثلة أعلاه تقرأ المتغيرات نفسها: يصدّرها `set -a; . ./.env; set +a`
إلى الصدفة (shell).

</div>
