"""Draw how Hikvision devices differ: what most do is a line, and each firmware breaks it elsewhere.

One SVG per language of the READMEs (firmware.svg in English, firmware.<language>.svg for the
others). Its devices, and where each differs, are those of the library's KNOWN_RULES. Run it after
changing one of them, look at the figures, and commit them:

    python3 assets/firmware/firmware.py

It needs only the standard library and the src folder next to it.
"""

# The texts are in Cyrillic, Arabic and Chinese too, with their own punctuation and wider letters
# ruff: noqa: RUF001, E501

from __future__ import annotations

import re
import sys
from itertools import groupby
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))

from aiohikvision.behaviours import Behaviours  # noqa: E402 - the src folder has to be in the path first
from aiohikvision.behaviours.rules import KNOWN_RULES, resolve  # noqa: E402
from aiohikvision.models.firmware import Firmware  # noqa: E402
from aiohikvision.models.identity import Identity  # noqa: E402

# The texts of each language, in the words of its README
TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "aria": "Where {count} Hikvision devices differ from most, by model and firmware, no two alike: {devices}.",
        "title": "Every firmware behaves its own way",
        "subtitle": "{count} devices the library knows, and no two behave alike",
        "same": "one version, {count} behaviours",
        "talk_packet": "how much sound each packet of a call carries",
        "alert_stream": "where its events are read",
        "call_status": "when the status of a call is read",
        "triggers": "where the events it notifies are listed",
        "door_number": "where the door of an event is read",
        "talk_channel": "what its speaker needs before a talk",
        "talk_path": "talking through it outside a call",
        "most": "what most devices do",
        "seen": "different, seen on that device",
        "assumed": "done for every door station",
        "renames": "And an update gives the same thing another name",
        "older": "older firmware",
        "newer": "newer firmware",
        "siren": "the sound of the siren",
        "plates": "the plates let in",
        "encryption": "whether the video is encrypted",
        "range": "the wide dynamic range, over CGI",
        "comma": ", ",
    },
    "pt-BR": {
        "aria": "Em que {count} dispositivos Hikvision diferem da maioria, por modelo e firmware, sem dois iguais: {devices}.",
        "title": "Cada firmware se comporta de um jeito",
        "subtitle": "{count} dispositivos que a biblioteca conhece, e nenhum se comporta igual a outro",
        "same": "uma versão, {count} comportamentos",
        "talk_packet": "quanto som cada pacote de uma chamada leva",
        "alert_stream": "onde os eventos dele são lidos",
        "call_status": "quando o estado de uma chamada é lido",
        "triggers": "onde estão listados os eventos que ele avisa",
        "door_number": "onde a porta de um evento é lida",
        "talk_channel": "do que o alto-falante precisa antes da fala",
        "talk_path": "falar por ele fora de uma chamada",
        "most": "o que a maioria faz",
        "seen": "diferente, visto nesse dispositivo",
        "assumed": "feito com todo porteiro",
        "renames": "E uma atualização dá outro nome à mesma coisa",
        "older": "firmware mais antigo",
        "newer": "firmware mais novo",
        "siren": "o som da sirene",
        "plates": "as placas liberadas",
        "encryption": "se o vídeo é criptografado",
        "range": "o amplo alcance dinâmico, por CGI",
        "comma": ", ",
    },
    "es": {
        "aria": "En qué difieren de la mayoría {count} dispositivos Hikvision, por modelo y firmware, sin dos iguales: {devices}.",
        "title": "Cada firmware se comporta a su manera",
        "subtitle": "{count} dispositivos que la biblioteca conoce, y no hay dos que se comporten igual",
        "same": "una versión, {count} comportamientos",
        "talk_packet": "cuánto sonido lleva cada paquete de una llamada",
        "alert_stream": "dónde se leen sus eventos",
        "call_status": "cuándo se lee el estado de una llamada",
        "triggers": "dónde se listan los eventos que notifica",
        "door_number": "dónde se lee la puerta de un evento",
        "talk_channel": "qué necesita su altavoz antes de hablar",
        "talk_path": "hablar por él fuera de una llamada",
        "most": "lo que hace la mayoría",
        "seen": "distinto, visto en ese dispositivo",
        "assumed": "se hace con todo videoportero",
        "renames": "Y una actualización da otro nombre a lo mismo",
        "older": "firmware más antiguo",
        "newer": "firmware más nuevo",
        "siren": "el sonido de la sirena",
        "plates": "las matrículas permitidas",
        "encryption": "si el vídeo está cifrado",
        "range": "el amplio rango dinámico, por CGI",
        "comma": ", ",
    },
    "fr": {
        "aria": "En quoi {count} appareils Hikvision diffèrent de la plupart, par modèle et firmware, tous différents : {devices}.",
        "title": "Chaque firmware se comporte à sa façon",
        "subtitle": "{count} appareils que la bibliothèque connaît, et tous se comportent différemment",
        "same": "une version, {count} comportements",
        "talk_packet": "combien de son porte chaque paquet d'un appel",
        "alert_stream": "où ses événements sont lus",
        "call_status": "quand l'état d'un appel est lu",
        "triggers": "où sont listés les événements qu'il signale",
        "door_number": "où la porte d'un événement est lue",
        "talk_channel": "ce qu'il faut à son haut-parleur avant de parler",
        "talk_path": "parler par lui hors d'un appel",
        "most": "ce que fait la plupart",
        "seen": "différent, vu sur cet appareil",
        "assumed": "fait pour tout portier vidéo",
        "renames": "Et une mise à jour donne un autre nom à la même chose",
        "older": "firmware plus ancien",
        "newer": "firmware plus récent",
        "siren": "le son de la sirène",
        "plates": "les plaques autorisées",
        "encryption": "si la vidéo est chiffrée",
        "range": "la plage dynamique étendue, par CGI",
        "comma": ", ",
    },
    "ar": {
        "aria": "فيمَ تختلف {count} أجهزة Hikvision عن معظم الأجهزة، حسب الطراز والبرنامج الثابت، ولا يتشابه منها اثنان: {devices}.",
        "title": "لكل برنامج ثابت سلوكه الخاص",
        "subtitle": "{count} أجهزة تعرفها المكتبة، ولا يتشابه سلوك اثنين منها",
        "same": "إصدار واحد، {count} سلوكيات",
        "talk_packet": "مقدار الصوت في كل حزمة من المكالمة",
        "alert_stream": "من أين تُقرأ أحداثه",
        "call_status": "متى تُقرأ حالة المكالمة",
        "triggers": "أين تُسرد الأحداث التي يُبلغ عنها",
        "door_number": "من أين يُقرأ باب الحدث",
        "talk_channel": "ما يحتاجه مكبر الصوت قبل التحدث",
        "talk_path": "التحدث عبره خارج المكالمة",
        "most": "ما تفعله معظم الأجهزة",
        "seen": "مختلف، شوهد على ذلك الجهاز",
        "assumed": "يُطبَّق على كل جهاز باب",
        "renames": "والتحديث يعطي الشيء نفسه اسمًا آخر",
        "older": "برنامج ثابت أقدم",
        "newer": "برنامج ثابت أحدث",
        "siren": "صوت صفارة الإنذار",
        "plates": "اللوحات المسموح لها",
        "encryption": "هل الفيديو مشفّر",
        "range": "النطاق الديناميكي الواسع، عبر CGI",
        "comma": "، ",
    },
    "ru": {
        "aria": "Чем {count} устройств Hikvision отличаются от большинства, по модели и прошивке, и среди них нет двух одинаковых: {devices}.",
        "title": "Каждая прошивка ведёт себя по-своему",
        "subtitle": "{count} устройств, известных библиотеке, и нет двух с одинаковым поведением",
        "same": "одна версия, поведений: {count}",
        "talk_packet": "сколько звука несёт каждый пакет вызова",
        "alert_stream": "откуда читаются его события",
        "call_status": "когда читается состояние вызова",
        "triggers": "где перечислены события, о которых оно сообщает",
        "door_number": "откуда берётся дверь события",
        "talk_channel": "что нужно динамику перед разговором",
        "talk_path": "говорить через него вне вызова",
        "most": "как у большинства",
        "seen": "иначе, замечено на этом устройстве",
        "assumed": "для всех вызывных панелей",
        "renames": "А обновление даёт тому же самому другое имя",
        "older": "старая прошивка",
        "newer": "новая прошивка",
        "siren": "звук сирены",
        "plates": "разрешённые номера",
        "encryption": "зашифровано ли видео",
        "range": "динамический диапазон, по CGI",
        "comma": ", ",
    },
    "de": {
        "aria": "Worin sich {count} Hikvision-Geräte von den meisten unterscheiden, nach Modell und Firmware, keine zwei gleich: {devices}.",
        "title": "Jede Firmware verhält sich anders",
        "subtitle": "{count} Geräte, die die Bibliothek kennt, und keine zwei verhalten sich gleich",
        "same": "eine Version, {count} Verhalten",
        "talk_packet": "wie viel Ton jedes Paket eines Anrufs trägt",
        "alert_stream": "wo seine Ereignisse gelesen werden",
        "call_status": "wann der Status eines Anrufs gelesen wird",
        "triggers": "wo die Ereignisse stehen, die es meldet",
        "door_number": "wo die Tür eines Ereignisses gelesen wird",
        "talk_channel": "was sein Lautsprecher vor dem Sprechen braucht",
        "talk_path": "außerhalb eines Anrufs darüber sprechen",
        "most": "was die meisten tun",
        "seen": "anders, auf diesem Gerät gesehen",
        "assumed": "bei jeder Türstation so gemacht",
        "renames": "Und ein Update gibt demselben einen anderen Namen",
        "older": "ältere Firmware",
        "newer": "neuere Firmware",
        "siren": "der Ton der Sirene",
        "plates": "die zugelassenen Kennzeichen",
        "encryption": "ob das Video verschlüsselt ist",
        "range": "der große Dynamikumfang, über CGI",
        "comma": ", ",
    },
    "it": {
        "aria": "In che cosa {count} dispositivi Hikvision differiscono dalla maggior parte, per modello e firmware, tutti diversi: {devices}.",
        "title": "Ogni firmware si comporta a modo suo",
        "subtitle": "{count} dispositivi che la libreria conosce, e non ce ne sono due uguali",
        "same": "una versione, {count} comportamenti",
        "talk_packet": "quanto audio porta ogni pacchetto di una chiamata",
        "alert_stream": "dove si leggono i suoi eventi",
        "call_status": "quando si legge lo stato di una chiamata",
        "triggers": "dove sono elencati gli eventi che notifica",
        "door_number": "dove si legge la porta di un evento",
        "talk_channel": "che cosa serve al suo altoparlante prima di parlare",
        "talk_path": "parlare da lì fuori da una chiamata",
        "most": "ciò che fa la maggior parte",
        "seen": "diverso, visto su quel dispositivo",
        "assumed": "fatto con ogni citofono",
        "renames": "E un aggiornamento dà un altro nome alla stessa cosa",
        "older": "firmware più vecchio",
        "newer": "firmware più recente",
        "siren": "il suono della sirena",
        "plates": "le targhe ammesse",
        "encryption": "se il video è cifrato",
        "range": "l'ampia gamma dinamica, via CGI",
        "comma": ", ",
    },
    "zh-CN": {
        "aria": "{count} 台海康威视设备按型号和固件与大多数设备的不同之处，没有两台相同：{devices}。",
        "title": "每个固件都有自己的行为",
        "subtitle": "库认识的 {count} 台设备，没有两台行为相同",
        "same": "同一版本，{count} 种行为",
        "talk_packet": "通话的每个数据包带多少声音",
        "alert_stream": "从哪里读取它的事件",
        "call_status": "何时读取通话状态",
        "triggers": "它通知的事件列在哪里",
        "door_number": "从哪里读取事件的门",
        "talk_channel": "讲话前扬声器需要什么",
        "talk_path": "在通话之外通过它讲话",
        "most": "大多数设备的做法",
        "seen": "不同，在该设备上见到",
        "assumed": "对所有门口机都这样做",
        "renames": "而一次更新会给同样的东西换个名字",
        "older": "较旧的固件",
        "newer": "较新的固件",
        "siren": "警笛的声音",
        "plates": "允许通行的车牌",
        "encryption": "视频是否加密",
        "range": "宽动态范围，通过 CGI",
        "comma": "、",
    },
}

# What newer firmware calls by another name, and the library reads by both: where each is read is
# services/settings/signals.py, isapi/wire/feed.py, parsers/streaming.py and cgi/documents.py
RENAMED = {
    "siren": ("audioID", "alertAudioID"),
    "plates": ("whiteList", "allowList"),
    "encryption": ("/Security/videoEncryption", "/Streaming/encryption"),
    "range": ("WDR", "WDRExt"),
}
# The models that are cameras; the other ones with a rule are door stations
CAMERAS = "DS-2CD"
# The series of a model, which goes over the rest of its name
SERIES = re.compile(r"^(DS-[0-9A-Z]{2,3}\d{4})")
DOOR_STATION = "VIS"

FONTS = '-apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
MONOSPACE = 'ui-monospace, "SF Mono", Menlo, Consolas, monospace'
STYLE = f"""\
  <defs>
    <linearGradient id="shared" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#e3242b"/>
      <stop offset="1" stop-color="#8a0d12"/>
    </linearGradient>
  </defs>
  <style>
    text {{ font-family: {FONTS}; text-anchor: middle; }}
    .title {{ font-size: 33px; font-weight: 700; fill: #ffffff; }}
    .sub {{ font-size: 20px; fill: #a8a8ad; }}
    .part {{ font-size: 25px; font-weight: 700; fill: #ffffff; }}
    .version {{ font-size: 21px; font-weight: 700; fill: #ffffff; }}
    .light {{ font-size: 16px; fill: #ffffff; }}
    .model {{ font-size: 14px; font-weight: 600; fill: #d4d4d8; }}
    .name {{ font-family: {MONOSPACE}; font-size: 16px; fill: #ffffff; text-anchor: start; }}
    .default {{ fill: #8e8e93; }}
    .what {{ font-size: 16px; fill: #a8a8ad; text-anchor: end; }}
    .key {{ font-size: 16px; fill: #d4d4d8; text-anchor: start; }}
    .value {{ font-family: {MONOSPACE}; font-size: 14px; font-weight: 600; }}
    .code {{ font-family: {MONOSPACE}; font-size: 16px; }}
    .on {{ fill: #1c1c1e; }}
    .off {{ fill: #ffc4bd; }}
    .old {{ fill: #a8a8ad; }}
    .box {{ fill: #2c2c2f; }}
    .column {{ fill: #242427; }}
    .shared {{ fill: url(#shared); }}
    .line {{ stroke: #77777c; stroke-width: 4; stroke-linecap: round; }}
    .seen {{ fill: #f58f86; }}
    .assumed {{ fill: #242427; stroke: #f58f86; stroke-width: 1.5; stroke-dasharray: 5 4; }}
    .arrow {{ stroke: #f58f86; stroke-width: 3; fill: none; stroke-linecap: round; stroke-linejoin: round; }}
  </style>"""
# Arabic reads from the right, the names of the API still from the left
RIGHT_TO_LEFT = """\
  <style>
    text { direction: rtl; }
    .what { text-anchor: start; }
    .key { text-anchor: end; }
    .name, .value, .code, .model, .version { direction: ltr; }
  </style>"""

# The canvas: wide enough to fill GitHub's column
WIDTH = 880
CENTRE = WIDTH // 2
LEFT = 30
FULL = WIDTH - 2 * LEFT
# The devices: the box with their version, their model under it, then a row for each behaviour
TOP = 144
VERSION_HEIGHT = 58
MODELS = TOP + VERSION_HEIGHT + 24
ROWS = MODELS + 50
ROW = 74
# How far under its name the line of a behaviour is, and the piece that breaks it
DROP = 33
PIECE = 28
GAP = 4
# A piece is out of line, one way then the other
TILTS = (-3, 2.5)
# The second part: a row for each thing renamed
RENAMED_ROW = 44
# The lines of the legend
KEY = 28


class Device(NamedTuple):
    """A device with a rule: where it differs from most, and whether that was seen on it."""

    model: str
    firmware: Firmware
    differs: dict[str, tuple[str, bool]]

    @property
    def version(self) -> str:
        """The version alone, as the device writes it."""
        return "V" + ".".join(str(part) for part in self.firmware.parts)


def devices() -> list[Device]:
    """Return the devices the known rules were seen on, from the lowest version to the highest."""
    found: dict[str, Device] = {}
    for rule in KNOWN_RULES:
        seen = rule.measured
        if seen is None or seen.model in found:
            continue
        firmware = Firmware.parse(seen.firmware)
        kind = None if seen.model.startswith(CAMERAS) else DOOR_STATION
        identity = Identity(serial="", model=seen.model, name="", firmware=firmware, device_type=kind)
        resolved = resolve(identity, KNOWN_RULES)
        differs = {
            name: (getattr(resolved.behaviours, name).value, decision.rule.match.model is not None)
            for name, decision in resolved.decisions.items()
            if decision.rule is not None
        }
        found[seen.model] = Device(seen.model, firmware, differs)
    return sorted(found.values(), key=lambda device: device.firmware.parts)


def text(css: str, x: float, y: float, content: str) -> str:
    """Draw one line of text; its class says on which side of x it is."""
    return f'<text class="{css}" x="{x:g}" y="{y:g}">{escape(content)}</text>'


def box(css: str, x: float, y: float, width: float, height: float, radius: float = 12) -> str:
    """Draw a rounded box, painted by its class."""
    return f'<rect class="{css}" x="{x:g}" y="{y:g}" width="{width:g}" height="{height:g}" rx="{radius:g}"/>'


def line(left: float, right: float, y: float) -> str:
    """Draw a stretch of what most devices do."""
    return f'<line class="line" x1="{left:g}" y1="{y:g}" x2="{right:g}" y2="{y:g}"/>'


def heads(known: list[Device], column: float, bottom: float, words: dict[str, str]) -> list[str]:
    """Draw each version over the models that have it, and the column of each device."""
    parts = []
    place = 0
    for version, group in groupby(known, key=lambda device: device.version):
        same = list(group)
        left = LEFT + column * place + GAP
        width = column * len(same) - 2 * GAP
        middle = left + width / 2
        shared = len(same) > 1
        parts.append(box("shared" if shared else "box", left, TOP, width, VERSION_HEIGHT))
        parts.append(text("version", middle, TOP + (26 if shared else 36), version))
        if shared:
            parts.append(text("light", middle, TOP + 48, words["same"].format(count=len(same))))
        for device in same:
            x = LEFT + column * place
            parts.append(
                box("column", x + GAP, TOP + VERSION_HEIGHT + 4, column - 2 * GAP, bottom - MODELS + 20)
            )
            for row, part in enumerate(filter(None, SERIES.split(device.model, maxsplit=1))):
                parts.append(text("model", x + column / 2, MODELS + 18 * row, part))
            place += 1
    return parts


def strand(name: str, y: float, known: list[Device], column: float, words: dict[str, str]) -> list[str]:
    """Draw a behaviour: the line of what most devices do, broken where a device differs."""
    usual = getattr(Behaviours(), name).value
    parts = [
        f'<text class="name" x="{LEFT + 14}" y="{y:g}">{name}<tspan class="default"> = {usual}</tspan></text>',
        text("what", WIDTH - LEFT - 14, y, words[name]),
    ]
    at = y + DROP
    start = LEFT + 10.0
    for place, device in enumerate(known):
        if name not in device.differs:
            continue
        value, seen = device.differs[name]
        left = LEFT + column * place
        if left - start > GAP:
            parts.append(line(start, left - GAP, at))
        tilt = f'transform="rotate({TILTS[place % 2]:g} {left + column / 2:g} {at:g})"'
        parts += [
            f"<g {tilt}>",
            f"  {box('seen' if seen else 'assumed', left + GAP, at - PIECE / 2, column - 2 * GAP, PIECE, 7)}",
            f"  {text('value on' if seen else 'value off', left + column / 2, at + 5, value)}",
            "</g>",
        ]
        start = left + column + GAP
    if WIDTH - LEFT - start > GAP:
        parts.append(line(start, WIDTH - LEFT - 10, at))
    return parts


def legend(y: float, words: dict[str, str]) -> list[str]:
    """Say what the line and its two kinds of pieces are."""
    parts = [line(LEFT + 12, LEFT + 34, y - 5)]
    parts += [
        box(css, LEFT + 10, y - 14 + KEY * row, 26, 18, 5) for row, css in ((1, "seen"), (2, "assumed"))
    ]
    parts += [
        text("key", LEFT + 48, y + KEY * row, words[name])
        for row, name in enumerate(("most", "seen", "assumed"))
    ]
    return parts


def renamed(y: float, words: dict[str, str]) -> list[str]:
    """Draw what a newer firmware calls by another name."""
    older, newer = LEFT + FULL * 0.5, LEFT + FULL * 0.84
    parts = [
        text("part", CENTRE, y, words["renames"]),
        text("sub", older, y + 38, words["older"]),
        text("sub", newer, y + 38, words["newer"]),
    ]
    for row, (name, (before, after)) in enumerate(RENAMED.items()):
        at = y + 56 + RENAMED_ROW * row
        base = at + 25
        parts += [
            box("column", LEFT + GAP, at, FULL - 2 * GAP, RENAMED_ROW - 6, 8),
            text("key", LEFT + 18, base, words[name]),
            text("code old", older, base, before),
            text("code off", newer, base, after),
        ]
        tip = LEFT + FULL * 0.695
        parts.append(f'<path class="arrow" d="M{tip - 22:g} {base - 5} H{tip:g} m-7 -6 l7 6 l-7 6"/>')
    return parts


def figure(language: str) -> str:
    """Draw the whole SVG in one language."""
    words = TEXTS[language]
    known = devices()
    if len({frozenset(device.differs.items()) for device in known}) != len(known):
        msg = "two devices behave alike now: the subtitle says that none do"
        raise ValueError(msg)
    names = [name for name in Behaviours.__slots__ if any(name in device.differs for device in known)]
    column = FULL / len(known)
    bottom = ROWS + ROW * len(names) - 14
    second = bottom + 40 + 3 * KEY + 40
    height = second + 56 + RENAMED_ROW * len(RENAMED) + 22
    said = [
        f"{device.model} {device.version} ({', '.join(f'{name} {value}' for name, (value, _) in device.differs.items())})"
        for device in known
    ]
    parts = [
        f'<rect width="{WIDTH}" height="{height:g}" rx="28" fill="#1c1c1e"/>',
        text("title", CENTRE, 70, words["title"]),
        text("sub", CENTRE, 108, words["subtitle"].format(count=len(known))),
        *heads(known, column, bottom, words),
        *(
            part
            for row, name in enumerate(names)
            for part in strand(name, ROWS + ROW * row, known, column, words)
        ),
        *legend(bottom + 40, words),
        *renamed(second, words),
    ]
    style = f"{STYLE}\n{RIGHT_TO_LEFT}" if language == "ar" else STYLE
    size = f'viewBox="0 0 {WIDTH} {height:g}" width="{WIDTH}" height="{height:g}"'
    label = quoteattr(words["aria"].format(count=len(known), devices=words["comma"].join(said)))
    body = "\n".join(f"  {part}" for part in parts)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" {size} role="img" aria-label={label}>\n'
        f"{style}\n\n{body}\n</svg>\n"
    )


def file_of(language: str) -> Path:
    """Name the file of a language: firmware.svg in English."""
    suffix = "" if language == "en" else f".{language}"
    return HERE / f"firmware{suffix}.svg"


def main() -> None:
    """Write the figure in every language."""
    for language in TEXTS:
        file_of(language).write_text(figure(language), encoding="utf-8")


if __name__ == "__main__":
    main()
