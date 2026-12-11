<div align="center">

# aiohikvision

[English](https://github.com/webysther/aio-hikvision/blob/main/README.md) · [中文](https://github.com/webysther/aio-hikvision/blob/main/README.zh-CN.md) · [Español](https://github.com/webysther/aio-hikvision/blob/main/README.es.md) · [Português](https://github.com/webysther/aio-hikvision/blob/main/README.pt-BR.md) · [Français](https://github.com/webysther/aio-hikvision/blob/main/README.fr.md) · **العربية** · [Русский](https://github.com/webysther/aio-hikvision/blob/main/README.ru.md) · [Deutsch](https://github.com/webysther/aio-hikvision/blob/main/README.de.md) · [Italiano](https://github.com/webysther/aio-hikvision/blob/main/README.it.md)

[![Tests](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml/badge.svg)](https://github.com/webysther/aio-hikvision/actions/workflows/tests.yml)
[![Coverage](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/webysther/aio-hikvision/python-coverage-comment-action-data/endpoint.json)](https://github.com/webysther/aio-hikvision/tree/python-coverage-comment-action-data)
[![PyPI](https://img.shields.io/pypi/v/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![Python](https://img.shields.io/pypi/pyversions/aiohikvision)](https://pypi.org/project/aiohikvision/)
[![mypy strict](https://img.shields.io/badge/mypy-strict-blue)](https://mypy-lang.org/)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)
[![License](https://img.shields.io/pypi/l/aiohikvision)](https://github.com/webysther/aio-hikvision/blob/main/LICENSE)
[![Downloads](https://static.pepy.tech/badge/aiohikvision/month)](https://pepy.tech/project/aiohikvision)

</div>

<div dir="rtl">

مكتبة asyncio لأجهزة Hikvision: الكاميرات وأجهزة التسجيل وأجهزة الباب عبر ISAPI،
ومكالمات SIP لأجهزة الباب في أنظمة الإنترفون المرئي. وهي مُعرَّفة الأنواع بالكامل
(fully typed)، ولا تعتمد على Home Assistant، ولا تثبّت إلا الأجزاء التي تستخدمها. تطمح
لأن تكون المكتبة الوحيدة التي تحتاجها مشاريع Hikvision في Home Assistant؛ وأول من
يستخدمها هو
[Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station).

كل جهاز صادفته المكتبة يعمل لأن أحدهم أرسل تقريره. وقد يكون جهازك هو التالي: الخطوات
أدناه تستغرق خمس دقائق.

## جهازك، خطوة بخطوة

### 1. التثبيت

```sh
pip install "aiohikvision[isapi]"
```

تحتاج إلى Python 3.13 أو أحدث. كل جزء من المكتبة هو extra (إضافة اختيارية)، والتثبيت
الافتراضي لا يجلب أي اعتمادية:

| Extra | ما يثبّته | الغرض |
|---|---|---|
| (بلا) | لا شيء | نماذج البيانات، وكيف تختلف الأجهزة (`behaviours`)، والأخطاء |
| `isapi` | aiohttp, yarl, defusedxml | `HikvisionClient`، `Device`، `DoorStation`: واجهة HTTP البرمجية للأجهزة |
| `rtp` | audioop-lts | RTP وG.711: صوت المكالمات في الاتجاهين |
| `rtsp` | av (PyAV) | الفيديو المباشر (`camera.live()`، `LiveHub`)؛ وفيديو المكالمة مقروءًا عبر PyAV (`VideoSource.PYAV`) |
| `sip` | `[rtp]`, aiosipua | مكالمات SIP لأجهزة الباب |
| `crypto` | `[isapi]`, cryptography | تدفقات البرنامج (program streams) المشفّرة للتسجيلات |
| `video` | `[rtp,rtsp]`, aiortc 1.17.0 | فيديو المكالمة، يُستقبل عبر aiortc (`VideoSource.AIORTC`؛ أما `VideoSource.PYAV` فيحتاج إلى PyAV فقط)؛ ومحلل RTP الخاص بـ aiortc (`RtpParser.AIORTC`) |
| `all` | كل شيء | |

الجزء الذي يُستخدم دون الـ extra الخاص به يُطلق `MissingExtra`، الذي يخبرك بما يجب
تثبيته.

### 2. تعرّف على جهازك

تقرأ `aiohikvision.connect(...)`، مرة واحدة وبطلبات GET فقط، هوية الجهاز
وما يستطيع فعله وكيف يتصرف. لا يتغير أي شيء على الجهاز.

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

على جهاز الباب DS-KD8003 يطبع البرنامج:

```text
Door Station · DS-KD8003-IME1(B) V3.7.3 build 260915 · door_station
Supports(snapshot=True, streaming=True, events=True, smart=False, ptz=False, two_way_audio=True, intercom=True, doors=True, holidays=False, inputs=4, outputs=2)
<Camera 1: 101, 102> rtsp://192.0.2.10:554/Streaming/Channels/101
```

مرّر جلسة `aiohttp` الخاصة بتطبيقك عبر `aiohikvision.connect(..., session=session)`. تسرد
`hik.camera` تدفقات الجهاز (`camera.streams`)، وتلتقط صورة
(`snapshot()`)، وتعطي عنوان RTSP لكل تدفق (`stream_url()`).

## الأحداث والتحكم

يعرض `hik.events` الأحداث التي يرسلها الجهاز ويتابع حالتها. يُطفأ الحدث بعد خمس ثوانٍ من توقف إرساله؛ وإذا لم يدعم الجهاز الأحداث تكون قيمة `hik.events` هي `None`. تتيح الكاميرات قراءة عمليات الكشف وتبديلها عبر `detections()` و`switch()`. يعرض `hik.ports` المدخلات والمخرجات؛ ويقرأ `io_states()` حالاتها ويتحكم `set_output()` بمخرج. تتوفر أيضًا الأقراص وإعادة التشغيل والتسجيلات وإعدادات الصورة وقناع الخصوصية وPTZ.

### 3. أنشئ تقريره

التقرير هو كل ما تقرؤه المكتبة من الجهاز وما تستخلصه منه: مستنداته **مُجهَّلة الهوية**
(بلا حساب أو عنوان أو رقم تسلسلي أو MAC أو أسماء أطلقتها أنت)، والمجالات (domains)
التي يعرضها وكيف تغطي المكتبة كلًّا منها، والسلوكيات (behaviours) التي تستخدمها
ولماذا، وما لم تتعرّف عليه. من الطرفية:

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

الأسطر التي تحمل `!` هي ما ينقص المكتبة من أجل جهازك: قيم لا تتعرّف عليها، أو مستندات
فشلت قراءتها، أو غياب قاعدة لطراز جهازك وبرنامجه الثابت (firmware). وفي شيفرتك الخاصة،
تُعيد `await hik.report()` التقرير نفسه (`report.to_json()`).

### 4. أرسله

اقرأ الملف أولًا: يجب ألا يحتوي على أي شيء يخص منزلك، ويمكنك حذف أي شيء تفضّل عدم
مشاركته. ثم
[افتح تقرير جهاز](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml)،
وأرفق الملف، واذكر ما يعمل وما لا يعمل. يتحوّل التقرير إلى fixture ضمن الاختبارات،
وإلى قاعدة لطراز جهازك وبرنامجه الثابت، وإلى الخدمات التي يحتاجها جهازك: وهكذا تتحسّن
المكتبة بالطريقة نفسها لكل جهاز.

### 5. عندما يحدث خطأ ما

سجل التصحيح (debug log) في المكتبة قصير ويذكر ما يهم، مرة واحدة فقط:

```python
import logging

logging.basicConfig()
logging.getLogger("aiohikvision").setLevel(logging.DEBUG)
```

- كيف تم التعرّف على الجهاز: طرازه وبرنامجه الثابت، والمجالات التي يعرضها وكيف يُغطّى
  كلٌّ منها، والسلوكيات غير الافتراضية والقاعدة التي حدّدتها؛
- تدفقاته، عند قراءتها أول مرة وعند تغيّرها؛
- كل طلب يفشل، في المرة الأولى، وعندما يعود الجهاز إلى الاستجابة؛ ولا يُكتب أي سطر
  للطلبات التي تنجح.

أرفق هذا السجل بالبلاغ (issue) مع التقرير. وفي Home Assistant، اختر **تفعيل تسجيل
التصحيح** (Enable debug logging) للتكامل: فيُسجَّل سجل المكتبة معه.

## المزيد

تتكون المكتبة من ثلاثة مستويات: يجيب `connect()` و`Hikvision` عن أسئلة التكامل المعتادة؛ ويقدم `Device` وخدماته إمكانات ذات أنواع واضحة لكل مجال؛ أما `IsapiLink` والمحللات فتتيح الوصول إلى مستند ISAPI كاملًا. انتقل إلى مستوى أدنى عند الحاجة إلى تحكم أكبر. لا يعتمد كل مستوى أعلى إلا على المستوى الأدنى المجاور.

قد تختلف سلوكيات الأجهزة باختلاف الطراز وإصدار البرنامج الثابت. يصف `Behaviours` هذه الاختلافات، وتطبق `KNOWN_RULES` القواعد المقاسة لكل جهاز. مرّر قواعدك إلى `connect(..., rules=...)`؛ وتكون `overrides=BehaviourPatch(...)` أعلى أولوية من كل القواعد. يقرأ الكود السلوك المحسوم بدلًا من فحص الطراز مباشرة.

يوفر `hik.door_station` الأبواب والمدخلات والمخرجات والإعدادات ومكبر الصوت. يستقبل `CallServer` مكالمات SIP كي يتمكن التطبيق من الرد أو الرفض أو إنهاء المكالمة. أثناء المكالمة، يرسل `call.push(frame)` صوت G.711، ويستقبل `CallServer(on_audio=...)` صوت جهاز الباب. يحتاج الجهاز إلى حزم RTP مدة كل منها 40 مللي ثانية، مع G.711 باعتباره برنامج الترميز SIP الوحيد. راجع قرارات [المكالمة الهجينة](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0001-hybrid-call.md)، و[صوت الباب عبر SIP](https://github.com/webysther/aio-hikvision/blob/main/docs/ADR-0002-door-sound-over-sip.md)، و[النتائج المقاسة](https://github.com/webysther/aio-hikvision/blob/main/docs/DEVICE_FINDINGS.md).

تغطي المكتبة هوية الجهاز وإمكاناته، والكاميرات والتدفقات، والأحداث، والكشف والإدخال/الإخراج، والتسجيلات وإعدادات الصورة وPTZ، وأجهزة التسجيل ومكالمات SIP لأجهزة الباب. وتشمل أيضًا الفيديو المباشر: يُقرأ RTSP عبر PyAV ويُسلَّم على شكل أجزاء جاهزة لـ WebCodecs في المتصفح (`camera.live()`، `LiveHub`؛ راجع [README باللغة الإنجليزية](https://github.com/webysther/aio-hikvision/blob/main/README.md#live-video)). أدلة الترحيل: [pyHik](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-pyhik.md)، و[hikvision_next](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/from-hikvision-next.md)، و[مشاريع الإنترفون](https://github.com/webysther/aio-hikvision/blob/main/docs/migration/intercom-projects.md).

للتطوير: `uv sync`، ثم `uv run pytest --cov` و`uv run mypy` و`uv run ruff check .` و`uv run ruff format --check .`. تستخدم الاختبارات أجهزة وهمية في `tests/fakes`، ولا تتصل بأجهزة حقيقية.

الترخيص MIT، باستثناء الأجزاء المشتقة من [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge)، التي تحتفظ بترخيص [Apache License 2.0](https://github.com/yannik2480/hikvision_bridge/blob/main/LICENSE): طبقة ISAPI ومصادقة digest والاختبارات والأجهزة الوهمية المرتبطة بهما. Hikvision علامة تجارية لمالكها، وهذا المشروع غير تابع له. لمزيد من التفاصيل، راجع [README باللغة الإنجليزية](https://github.com/webysther/aio-hikvision/blob/main/README.md).

</div>
