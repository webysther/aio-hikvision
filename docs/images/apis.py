"""Draw how Hikvision's APIs follow each other: PSIA, then the SDK and the CGI, now ISAPI.

One SVG per language of the READMEs (apis.svg in English, apis.<language>.svg for the others),
from the same layout. Run it after changing a text or the layout, and commit the SVGs:

    python3 docs/images/apis.py

It needs only the standard library.
"""

# The texts are in Cyrillic, Arabic and Chinese too, with their own punctuation and wider letters
# ruff: noqa: RUF001, E501

from __future__ import annotations

from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent

# The texts of each language, in the words of its README
TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "aria": (
            "How Hikvision's APIs follow each other: PSIA came first; then the SDK, which speaks on port 8000 "
            "instead of HTTP and carries CGI and ISAPI requests inside, and the CGI, the same paths as PSIA "
            "without the prefix; both are moving to ISAPI, the one of today. aiohikvision has an extra for "
            "each but PSIA, which is added if somebody asks for it."
        ),
        "title": "From PSIA to ISAPI",
        "subtitle": "The APIs of Hikvision's devices, and the extra for each",
        "psia": "the standard the cameras started from",
        "request": "Do you need it? Open an issue",
        "no_prefix": "without the prefix",
        "sdk": "port 8000, not HTTP",
        "inside": "carries their requests inside",
        "cgi": "HTTP, without a prefix",
        "ended": "ended in 2022",
        "moving": "moving to ISAPI",
        "isapi": "HTTP and HTTPS: use this one whenever the device has it",
    },
    "pt-BR": {
        "aria": (
            "Como as APIs da Hikvision se sucedem: primeiro veio a PSIA; depois o SDK, que fala pela porta 8000 "
            "em vez de HTTP e leva requisições CGI e ISAPI por dentro, e o CGI, os mesmos caminhos da PSIA sem o "
            "prefixo; os dois estão migrando para a ISAPI, a de hoje. A aiohikvision tem um extra para cada uma, "
            "menos a PSIA, que entra se alguém pedir."
        ),
        "title": "Da PSIA à ISAPI",
        "subtitle": "As APIs dos dispositivos Hikvision, e o extra de cada uma",
        "psia": "o padrão de onde as câmeras partiram",
        "request": "Precisa dela? Abra uma issue",
        "no_prefix": "sem o prefixo",
        "sdk": "porta 8000, não HTTP",
        "inside": "leva requisições dos dois",
        "cgi": "HTTP, sem prefixo",
        "ended": "encerrado em 2022",
        "moving": "migrando para a ISAPI",
        "isapi": "HTTP e HTTPS: use esta sempre que o dispositivo tiver",
    },
    "es": {
        "aria": (
            "Cómo se suceden las API de Hikvision: primero llegó PSIA; después el SDK, que habla por el puerto "
            "8000 en vez de HTTP y lleva dentro peticiones CGI e ISAPI, y el CGI, las mismas rutas que PSIA sin el "
            "prefijo; ambos están migrando a ISAPI, la de hoy. aiohikvision tiene un extra para cada una, menos "
            "PSIA, que se añade si alguien la pide."
        ),
        "title": "De PSIA a ISAPI",
        "subtitle": "Las API de los dispositivos Hikvision, y el extra de cada una",
        "psia": "el estándar del que partieron las cámaras",
        "request": "¿La necesitas? Abre una issue",
        "no_prefix": "sin el prefijo",
        "sdk": "puerto 8000, no HTTP",
        "inside": "lleva dentro sus peticiones",
        "cgi": "HTTP, sin prefijo",
        "ended": "retirado en 2022",
        "moving": "migrando a ISAPI",
        "isapi": "HTTP y HTTPS: usa esta siempre que el dispositivo la tenga",
    },
    "fr": {
        "aria": (
            "Comment les API de Hikvision se succèdent : PSIA est venue d'abord ; puis le SDK, qui parle sur le "
            "port 8000 au lieu de HTTP et transporte des requêtes CGI et ISAPI, et le CGI, les mêmes chemins que "
            "PSIA sans le préfixe ; les deux migrent vers ISAPI, celle d'aujourd'hui. aiohikvision a un extra pour "
            "chacune, sauf PSIA, ajoutée si quelqu'un la demande."
        ),
        "title": "De PSIA à ISAPI",
        "subtitle": "Les API des appareils Hikvision, et l'extra de chacune",
        "psia": "le standard d'où sont parties les caméras",
        "request": "Besoin d'elle ? Ouvrez une issue",
        "no_prefix": "sans le préfixe",
        "sdk": "port 8000, pas HTTP",
        "inside": "transporte leurs requêtes",
        "cgi": "HTTP, sans préfixe",
        "ended": "arrêté en 2022",
        "moving": "en migration vers ISAPI",
        "isapi": "HTTP et HTTPS : à utiliser dès que l'appareil l'a",
    },
    "ar": {
        "aria": (
            "كيف تتابعت واجهات Hikvision البرمجية: جاءت PSIA أولًا؛ ثم الـ SDK الذي يعمل عبر المنفذ 8000 بدلًا من "
            "HTTP ويحمل بداخله طلبات CGI وISAPI، وCGI بالمسارات نفسها لـ PSIA من دون البادئة؛ وكلاهما ينتقل إلى "
            "ISAPI، واجهة اليوم. لدى aiohikvision extra لكل منها عدا PSIA التي تُضاف إذا طلبها أحد."
        ),
        "title": "من PSIA إلى ISAPI",
        "subtitle": "واجهات أجهزة Hikvision البرمجية، والـ extra لكل منها",
        "psia": "المعيار الذي انطلقت منه الكاميرات",
        "request": "هل تحتاج إليها؟ افتح issue",
        "no_prefix": "من دون البادئة",
        "sdk": "المنفذ 8000، لا HTTP",
        "inside": "يحمل طلباتهما بداخله",
        "cgi": "HTTP، من دون بادئة",
        "ended": "انتهى في 2022",
        "moving": "الانتقال إلى ISAPI",
        "isapi": "HTTP وHTTPS: استخدمها كلما توفرت في الجهاز",
    },
    "ru": {
        "aria": (
            "Как API Hikvision сменяют друг друга: сначала появился PSIA; затем SDK, который работает через порт "
            "8000, а не HTTP, и передаёт внутри запросы CGI и ISAPI, и CGI, те же пути, что у PSIA, но без "
            "префикса; оба переходят на ISAPI, сегодняшний API. У aiohikvision есть extra для каждого, кроме "
            "PSIA: его добавят, если кто-то попросит."
        ),
        "title": "От PSIA к ISAPI",
        "subtitle": "API устройств Hikvision и extra для каждого",
        "psia": "стандарт, с которого начинали камеры",
        "request": "Он вам нужен? Откройте issue",
        "no_prefix": "без префикса",
        "sdk": "порт 8000, не HTTP",
        "inside": "передаёт их запросы внутри",
        "cgi": "HTTP, без префикса",
        "ended": "закрыт в 2022 году",
        "moving": "переход на ISAPI",
        "isapi": "HTTP и HTTPS: используйте его, если он есть в устройстве",
    },
    "de": {
        "aria": (
            "Wie die APIs von Hikvision aufeinander folgen: Zuerst kam PSIA; dann das SDK, das über Port 8000 "
            "statt HTTP spricht und CGI- und ISAPI-Anfragen in sich trägt, und CGI, dieselben Pfade wie PSIA ohne "
            "das Präfix; beide gehen zu ISAPI über, der heutigen. aiohikvision hat für jede ein Extra, außer für "
            "PSIA, die dazukommt, wenn jemand danach fragt."
        ),
        "title": "Von PSIA zu ISAPI",
        "subtitle": "Die APIs der Hikvision-Geräte und das Extra für jede",
        "psia": "der Standard, von dem die Kameras ausgingen",
        "request": "Brauchst du sie? Öffne ein Issue",
        "no_prefix": "ohne das Präfix",
        "sdk": "Port 8000, nicht HTTP",
        "inside": "trägt deren Anfragen in sich",
        "cgi": "HTTP, ohne Präfix",
        "ended": "2022 eingestellt",
        "moving": "Übergang zu ISAPI",
        "isapi": "HTTP und HTTPS: nutze diese, sobald das Gerät sie hat",
    },
    "it": {
        "aria": (
            "Come si succedono le API di Hikvision: prima è arrivata PSIA; poi l'SDK, che parla sulla porta 8000 "
            "invece che via HTTP e porta dentro richieste CGI e ISAPI, e il CGI, gli stessi percorsi di PSIA senza "
            "il prefisso; entrambi stanno passando a ISAPI, quella di oggi. aiohikvision ha un extra per ognuna, "
            "tranne PSIA, che si aggiunge se qualcuno la chiede."
        ),
        "title": "Da PSIA a ISAPI",
        "subtitle": "Le API dei dispositivi Hikvision, e l'extra di ognuna",
        "psia": "lo standard da cui sono partite le telecamere",
        "request": "Ti serve? Apri una issue",
        "no_prefix": "senza il prefisso",
        "sdk": "porta 8000, non HTTP",
        "inside": "porta dentro le loro richieste",
        "cgi": "HTTP, senza prefisso",
        "ended": "abbandonato nel 2022",
        "moving": "in passaggio a ISAPI",
        "isapi": "HTTP e HTTPS: usa questa ogni volta che il dispositivo ce l'ha",
    },
    "zh-CN": {
        "aria": (
            "海康威视各 API 的先后：最先是 PSIA；随后是 SDK（使用 8000 端口而非 HTTP，内部承载 CGI 和 ISAPI 请求）"
            "和 CGI（与 PSIA 相同的路径，但没有前缀）；两者都在迁移到如今的 ISAPI。aiohikvision 为每一种都提供 "
            "extra，PSIA 除外：有人提出需要时再添加。"
        ),
        "title": "从 PSIA 到 ISAPI",
        "subtitle": "海康威视设备的 API，以及各自对应的 extra",
        "psia": "摄像机最初采用的标准",
        "request": "需要它？请提交 issue",
        "no_prefix": "去掉前缀",
        "sdk": "8000 端口，而非 HTTP",
        "inside": "在内部承载它们的请求",
        "cgi": "HTTP，没有前缀",
        "ended": "已于 2022 年停用",
        "moving": "迁移到 ISAPI",
        "isapi": "HTTP 和 HTTPS：只要设备支持，就用它",
    },
}

# The same resource in each API: only its prefix changes
RESOURCE = "/System/deviceInfo"

FONTS = '-apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
MONOSPACE = 'ui-monospace, "SF Mono", Menlo, Consolas, monospace'
STYLE = f"""\
  <defs>
    <linearGradient id="today" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#e3242b"/>
      <stop offset="1" stop-color="#8a0d12"/>
    </linearGradient>
  </defs>
  <style>
    text {{ font-family: {FONTS}; text-anchor: middle; }}
    .title {{ font-size: 40px; font-weight: 700; fill: #ffffff; }}
    .sub {{ font-size: 20px; fill: #9a9a9e; }}
    .name {{ font-size: 30px; font-weight: 700; fill: #ffffff; }}
    .detail {{ font-size: 19px; fill: #a8a8ad; }}
    .light {{ font-size: 19px; fill: #ffffff; }}
    .label {{ font-size: 19px; font-weight: 600; fill: #d4d4d8; }}
    .code {{ font-family: {MONOSPACE}; font-size: 19px; fill: #f2f2f3; }}
    .box {{ fill: #2c2c2f; stroke: #3d3d41; stroke-width: 1.5; }}
    .asked {{ fill: none; stroke: #77777c; stroke-width: 2; stroke-dasharray: 10 8; }}
    .tunnel {{ fill: #1c1c1e; stroke: #d4d4d8; stroke-width: 2; stroke-dasharray: 6 6; }}
    .pill {{ fill: #1c1c1e; }}
    .line {{ stroke: #d4d4d8; stroke-width: 5; fill: none; }}
    .head {{ fill: #d4d4d8; }}
  </style>"""
# Arabic reads from the right, the paths and the names of the extras still from the left
RIGHT_TO_LEFT = """\
  <style>
    text { direction: rtl; }
    .code { direction: ltr; }
  </style>"""

# The canvas: wide enough to fill GitHub's column
WIDTH = 880
HEIGHT = 990
CENTRE = WIDTH // 2
LEFT = 60
FULL = WIDTH - 2 * LEFT
HALF = 360
RIGHT = LEFT + FULL - HALF
# The middle of each column: the SDK on the left, the CGI on the right
SDK_X = LEFT + HALF // 2
CGI_X = RIGHT + HALF // 2
# An arrow's head, and the pill that holds the name of an extra
HEAD_HEIGHT = 20
HEAD_HALF = 13
PILL_WIDTH = 270
PILL_HEIGHT = 42


def text(css: str, x: int, y: int, content: str) -> str:
    """Draw one line of text centred on x."""
    return f'<text class="{css}" x="{x}" y="{y}">{escape(content)}</text>'


def box(css: str, x: int, y: int, width: int, height: int, radius: int = 16) -> str:
    """Draw a rounded box, painted by its class."""
    return f'<rect class="{css}" x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}"/>'


def extra(x: int, y: int, name: str) -> list[str]:
    """Draw the pill with what to install, centred on x."""
    pill = box("pill", x - PILL_WIDTH // 2, y, PILL_WIDTH, PILL_HEIGHT, PILL_HEIGHT // 2)
    return [pill, text("code", x, y + 28, f"aiohikvision[{name}]")]


def arrow(x: int, top: int, bottom: int) -> list[str]:
    """Draw an arrow going down from one box to the next."""
    neck = bottom - HEAD_HEIGHT
    head = f"M{x - HEAD_HALF} {neck} L{x + HEAD_HALF} {neck} L{x} {bottom} Z"
    return [
        f'<line class="line" x1="{x}" y1="{top}" x2="{x}" y2="{neck + 2}"/>',
        f'<path class="head" d="{head}"/>',
    ]


def psia(words: dict[str, str]) -> list[str]:
    """Draw PSIA, in dashes: aiohikvision has it when somebody asks for it."""
    return [
        box("asked", LEFT, 152, FULL, 170),
        text("name", CENTRE, 196, "PSIA"),
        text("detail", CENTRE, 228, words["psia"]),
        text("code", CENTRE, 262, f"GET /PSIA{RESOURCE}"),
        text("label", CENTRE, 298, words["request"]),
    ]


def sdk(words: dict[str, str]) -> list[str]:
    """Draw the SDK, with the tunnel that carries the requests of the two others."""
    return [
        box("box", LEFT, 408, HALF, 250),
        text("name", SDK_X, 454, "SDK"),
        text("detail", SDK_X, 486, words["sdk"]),
        box("tunnel", SDK_X - 130, 504, 260, 46, 23),
        text("code", SDK_X - 60, 534, "CGI"),
        text("code", SDK_X + 60, 534, "ISAPI"),
        text("detail", SDK_X, 580, words["inside"]),
        *extra(SDK_X, 600, "sdk"),
    ]


def cgi(words: dict[str, str]) -> list[str]:
    """Draw the CGI: the paths of PSIA without its prefix."""
    return [
        box("box", RIGHT, 408, HALF, 250),
        text("name", CGI_X, 454, "CGI"),
        text("detail", CGI_X, 486, words["cgi"]),
        text("code", CGI_X, 534, f"GET {RESOURCE}"),
        text("detail", CGI_X, 580, words["ended"]),
        *extra(CGI_X, 600, "cgi"),
    ]


def isapi(words: dict[str, str]) -> list[str]:
    """Draw ISAPI, where both arrive, in the colour of today."""
    return [
        f'<rect x="{LEFT}" y="756" width="{FULL}" height="190" rx="16" fill="url(#today)"/>',
        text("name", CENTRE, 802, "ISAPI"),
        text("light", CENTRE, 834, words["isapi"]),
        text("code", CENTRE, 868, f"GET /ISAPI{RESOURCE}"),
        *extra(CENTRE, 888, "isapi"),
    ]


def figure(language: str) -> str:
    """Draw the whole SVG in one language."""
    words = TEXTS[language]
    style = f"{STYLE}\n{RIGHT_TO_LEFT}" if language == "ar" else STYLE
    size = f'viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}"'
    parts = [
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="28" fill="#1c1c1e"/>',
        text("title", CENTRE, 76, words["title"]),
        text("sub", CENTRE, 114, words["subtitle"]),
        *psia(words),
        *arrow(CGI_X, 322, 404),
        text("label", CENTRE + 60, 368, words["no_prefix"]),
        *sdk(words),
        *cgi(words),
        *arrow(SDK_X, 658, 752),
        *arrow(CGI_X, 658, 752),
        text("label", CENTRE, 710, words["moving"]),
        *isapi(words),
    ]
    body = "\n".join(f"  {part}" for part in parts)
    label = quoteattr(words["aria"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" {size} role="img" aria-label={label}>\n'
        f"{style}\n\n{body}\n</svg>\n"
    )


def file_of(language: str) -> Path:
    """Name the file of a language: apis.svg in English."""
    suffix = "" if language == "en" else f".{language}"
    return HERE / f"apis{suffix}.svg"


def main() -> None:
    """Write the figure in every language."""
    for language in TEXTS:
        file_of(language).write_text(figure(language), encoding="utf-8")


if __name__ == "__main__":
    main()
