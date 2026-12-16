#!/usr/bin/env python3
"""Draw how much of each other project aiohikvision covers, as sets.

One SVG per language of its READMEs: docs/images/coverage.svg in English, which its
docs/coverage.md shows too, and coverage.<language>.svg for the others.

Each project is a circle, as large as the features it has in aiohikvision's docs/coverage.md.
What aiohikvision covers of it is inside aiohikvision's circle, and what it lacks is outside, in
proportion: a project it covers whole is inside. Run it after changing a mark of that page, look
at the figures, and commit them there::

    python scripts/coverage_figure.py                     # in the aiohikvision next to this folder
    python scripts/coverage_figure.py --library FOLDER    # in another copy of it

It needs nothing but Python.
"""

# The texts are in Cyrillic, Arabic and Chinese too, with their own punctuation
# ruff: noqa: RUF001

from __future__ import annotations

import argparse
import math
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape, quoteattr

LIBRARY = Path(__file__).resolve().parents[2] / "aiohikvision"
PAGE = "docs/coverage.md"
IMAGES = "docs/images"

# The texts of each language, in the words of its README
TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "aria": ("What aiohikvision covers of other projects, as sets. Whole, inside its circle: {whole}."),
        "aria_partial": "In part, across its edge: {partial}.",
        "title": "What aiohikvision covers",
        "circles": "Each circle is a project, as large as the features it has (the number)",
        "outside": "Outside: what aiohikvision lacks of it",
        "every": "aiohikvision covers every one of them whole",
        "cameras": "Cameras",
        "doors": "Door stations",
        "others": "Others",
        "percentage": "{}%",
        "comma": ", ",
    },
    "pt-BR": {
        "aria": (
            "O que a aiohikvision cobre de outros projetos, em conjuntos. Por inteiro, dentro do círculo dela: "
            "{whole}."
        ),
        "aria_partial": "Em parte, na borda: {partial}.",
        "title": "O que a aiohikvision cobre",
        "circles": "Cada círculo é um projeto, do tamanho dos recursos que tem (o número)",
        "outside": "Para fora: o que falta dele na aiohikvision",
        "every": "A aiohikvision cobre todos eles por inteiro",
        "cameras": "Câmeras",
        "doors": "Porteiros",
        "others": "Outros",
        "percentage": "{}%",
        "comma": ", ",
    },
    "es": {
        "aria": (
            "Lo que aiohikvision cubre de otros proyectos, en conjuntos. Por completo, dentro de su círculo: "
            "{whole}."
        ),
        "aria_partial": "En parte, en el borde: {partial}.",
        "title": "Lo que cubre aiohikvision",
        "circles": "Cada círculo es un proyecto, del tamaño de sus funciones (el número)",
        "outside": "Fuera: lo que le falta de él a aiohikvision",
        "every": "aiohikvision los cubre todos por completo",
        "cameras": "Cámaras",
        "doors": "Videoporteros",
        "others": "Otros",
        "percentage": "{}%",
        "comma": ", ",
    },
    "fr": {
        "aria": (
            "Ce qu'aiohikvision couvre des autres projets, en ensembles. En entier, dans son cercle : {whole}."
        ),
        "aria_partial": "En partie, sur son bord : {partial}.",
        "title": "Ce que couvre aiohikvision",
        "circles": "Chaque cercle est un projet, de la taille de ses fonctions (le nombre)",
        "outside": "À l'extérieur : ce qui en manque à aiohikvision",
        "every": "aiohikvision les couvre tous en entier",
        "cameras": "Caméras",
        "doors": "Portiers vidéo",
        "others": "Autres",
        "percentage": "{} %",
        "comma": ", ",
    },
    "ar": {
        "aria": (
            "ما تغطيه aiohikvision من المشاريع الأخرى، على شكل مجموعات. بالكامل، داخل دائرتها: {whole}."
        ),
        "aria_partial": "جزئيًا، على حافتها: {partial}.",
        "title": "ما تغطيه aiohikvision",
        "circles": "كل دائرة مشروع، وحجمها بقدر ما فيه من ميزات (الرقم)",
        "outside": "في الخارج: ما ينقص aiohikvision منه",
        "every": "تغطيها aiohikvision جميعًا بالكامل",
        "cameras": "الكاميرات",
        "doors": "أجهزة الباب",
        "others": "أخرى",
        "percentage": "{}%",
        "comma": "، ",
    },
    "ru": {
        "aria": (
            "Что aiohikvision покрывает из других проектов, в виде множеств. Полностью, внутри её круга: "
            "{whole}."
        ),
        "aria_partial": "Частично, на границе: {partial}.",
        "title": "Что покрывает aiohikvision",
        "circles": "Каждый круг — проект: чем больше функций (число), тем он больше",
        "outside": "Снаружи: то, чего из него нет в aiohikvision",
        "every": "aiohikvision покрывает каждый из них полностью",
        "cameras": "Камеры",
        "doors": "Вызывные панели",
        "others": "Другое",
        "percentage": "{} %",
        "comma": ", ",
    },
    "de": {
        "aria": (
            "Was aiohikvision von anderen Projekten abdeckt, als Mengen. Ganz, in seinem Kreis: {whole}."
        ),
        "aria_partial": "Zum Teil, auf seinem Rand: {partial}.",
        "title": "Was aiohikvision abdeckt",
        "circles": "Jeder Kreis ist ein Projekt, so groß wie die Zahl seiner Funktionen",
        "outside": "Außerhalb: was aiohikvision davon fehlt",
        "every": "aiohikvision deckt sie alle ganz ab",
        "cameras": "Kameras",
        "doors": "Türstationen",
        "others": "Andere",
        "percentage": "{} %",
        "comma": ", ",
    },
    "it": {
        "aria": (
            "Che cosa copre aiohikvision degli altri progetti, come insiemi. Per intero, dentro il suo cerchio: "
            "{whole}."
        ),
        "aria_partial": "In parte, sul bordo: {partial}.",
        "title": "Che cosa copre aiohikvision",
        "circles": "Ogni cerchio è un progetto, grande quanto le funzioni che ha (il numero)",
        "outside": "Fuori: ciò che ne manca ad aiohikvision",
        "every": "aiohikvision li copre tutti per intero",
        "cameras": "Telecamere",
        "doors": "Citofoni",
        "others": "Altri",
        "percentage": "{}%",
        "comma": ", ",
    },
    "zh-CN": {
        "aria": ("以集合表示 aiohikvision 对其他项目的覆盖。完全覆盖，位于其圆内：{whole}。"),
        "aria_partial": "部分覆盖，跨在边缘上：{partial}。",
        "title": "aiohikvision 覆盖了什么",
        "circles": "每个圆是一个项目，功能越多（图中数字），圆越大",
        "outside": "圆外：aiohikvision 尚缺的部分",
        "every": "aiohikvision 全部完整覆盖",
        "cameras": "摄像机",
        "doors": "门口机",
        "others": "其他",
        "percentage": "{}%",
        "comma": "、",
    },
}

# What a feature counts by its mark: in part is a half, as the page says
MARKS = {"✅": 1.0, "🟡": 0.5, "❌": 0.0}
# The project of each column of its two tables of features
COLUMNS = {
    "pyHik": "pyHik",
    "next": "hikvision_next",
    "AX PRO": "hikaxpro",
    "hikvision": "hikvision",
    "corvis": "homeassistant_hikvision",
    "Addons": "Hikvision-Addons",
    "hikconnect": "hikconnect",
    "SIS": "sip-indoor-station",
    "server": "hikvision-doorbell-server",
    "ISAPI": "hikvision-intercom-hass-integration",
    "2-wire": "hikvision-intercom",
    "HomeKit": "intercom-homekit",
    "bridge": "hikvision-isapi-bridge",
}

# The page has two tables, and a feature of both is a row in each. These rows of the second one
# are the same feature as a row of the first, read one by one; the others are only in one table
SAME = {
    "A visitor rings": "A visitor rings",
    "Answer, reject, hang up": "Answer, reject, hang up",
    "Call status": "Call status",
    "Talk through the speaker": "Talk through the door's speaker, and play a sound on it",
    "Snapshot": "Snapshot",
    "Address of the live video": "RTSP address on the port the device reports",
    "Open a door": "Open a door; how many doors",
    "Switch a relay": "Switch an output",
    "Events posted to an address (`httpHosts`)": "Alerts posted to a notification host (push)",
    "Motion and tampering": "A door station's motion alerts",
    "What the model can do, asked of it": "What the device can do, in short",
    "Volumes": "Speaker and talk volumes",
    "Reboot": "Reboot",
}

# The canvas: wide enough to fill GitHub's column
WIDTH = 880
HEIGHT = 968
# aiohikvision's circle. Its size says nothing: it has to hold the others
X = 440
Y = 560
RADIUS = 375
# The radius of a project with one feature; the area grows with the features
UNIT = 14
# How many features aiohikvision has: a round number, for it has many no other project does
OURS = "100+"
# How far from the edge a project covered whole stays, when its place is given as an angle
MARGIN = 12
LINE = 21

# Where each project covered whole is, from the centre
INSIDE = {
    "pyHik": (-165, -205),
    "hikvision_next": (62, -235),
    "Hikvision-Addons": (235, -100),
    "hikconnect": (-268, -25),
    "homeassistant_hikvision": (-225, 85),
    "hikaxpro": (-85, 80),
    "hikvision": (22, 80),
    "hikvision-intercom": (125, 65),
    "intercom-homekit": (280, 45),
    "hikvision-isapi-bridge": (245, 140),
    "hikvision-doorbell-server": (150, 195),
    "hikvision-intercom-hass-integration": (-20, 215),
    "sip-indoor-station": (-165, 245),
}
# One covered in part is on the edge: the angle it is at, and where its name goes, from the centre
ON_THE_EDGE: dict[str, tuple[float, tuple[float, float]]] = {}
# Names too long for one line
LINES = {
    "Hikvision-Addons": ("Hikvision-", "Addons"),
    "hikvision-intercom-hass-integration": ("hikvision-intercom-", "hass-integration"),
    "hikvision-doorbell-server": ("hikvision-", "doorbell-server"),
    "homeassistant_hikvision": ("homeassistant_", "hikvision"),
    "hikvision-intercom": ("hikvision-", "intercom"),
    "hikvision-isapi-bridge": ("hikvision-", "isapi-bridge"),
    "sip-indoor-station": ("sip-indoor-", "station"),
    "intercom-homekit": ("intercom-", "homekit"),
}
# What each project is for, which its colour says; every project is in one
# From the category with the most features to the one with the fewest: the colour goes from strong to white
CATEGORIES = {
    "cameras": ("pyHik", "hikvision_next", "homeassistant_hikvision", "hikvision"),
    "doors": (
        "Hikvision-Addons",
        "sip-indoor-station",
        "hikvision-doorbell-server",
        "hikvision-intercom-hass-integration",
        "hikvision-intercom",
        "intercom-homekit",
        "hikvision-isapi-bridge",
    ),
    "others": ("hikaxpro", "hikconnect"),
}
# The circles with room for their own name
NAMED_INSIDE = {
    "pyHik",
    "hikvision_next",
    "Hikvision-Addons",
    "hikconnect",
    "sip-indoor-station",
    "intercom-homekit",
}

FONTS = '-apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif'
STYLE = f"""\
  <defs>
    <linearGradient id="library" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#e3242b"/>
      <stop offset="1" stop-color="#8a0d12"/>
    </linearGradient>
    <clipPath id="covered"><circle cx="{X}" cy="{Y}" r="{RADIUS}"/></clipPath>
  </defs>
  <style>
    text {{ font-family: {FONTS}; text-anchor: middle; }}
    .title {{ font-size: 40px; font-weight: 700; fill: #ffffff; }}
    .sub {{ font-size: 20px; fill: #a8a8ad; }}
    .library {{ font-size: 34px; font-weight: 700; fill: #ffffff; }}
    .ours {{ font-size: 24px; fill: #ffffff; }}
    .name {{ font-size: 16px; font-weight: 600; fill: #ffffff; }}
    .count {{ font-size: 17px; fill: #ffffff; }}
    .lacking {{ fill: #2c2c2f; stroke: #a8a8ad; stroke-width: 2; stroke-dasharray: 7 6; }}
    .covered {{ stroke: #ffffff; stroke-width: 2; }}
    .cameras {{ fill: #f58f86; }}
    .doors {{ fill: #ffc4bd; }}
    .others {{ fill: #ffffff; }}
    .inside {{ fill: #1c1c1e; }}
    .key {{ font-size: 18px; fill: #d5d5da; text-anchor: start; }}
  </style>"""
# The names stay left to right: a hyphen at the end of a line would go to its start
RIGHT_TO_LEFT = "\n    .title, .sub { direction: rtl; }\n  </style>"


class Project(NamedTuple):
    """A project, how many features it has and how much of them aiohikvision covers."""

    name: str
    features: int
    covered: float

    @property
    def share(self) -> float:
        """The part covered, from 0 to 1."""
        return self.covered / self.features

    @property
    def percentage(self) -> int:
        """The percentage the page and the README give."""
        return math.floor(100 * self.share + 0.5)

    @property
    def radius(self) -> float:
        """The radius that makes the area grow with the features."""
        return UNIT * math.sqrt(self.features)


def cells(line: str) -> list[str]:
    """Split a row of a table."""
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def read_projects(page: str) -> list[Project]:
    """Count the features of each project in the two tables of features."""
    counts: dict[str, list[float]] = {}
    columns: list[str] = []
    for line in page.splitlines():
        if line.startswith("| Feature |"):
            columns = [COLUMNS[column] for column in cells(line)[1:-1]]
        elif not line.startswith("|"):
            columns = []
        elif columns:
            *marks, ours = cells(line)[1:]
            if ours[:1] in MARKS:
                for name, mark in zip(columns, marks, strict=True):
                    if mark:
                        counts.setdefault(name, []).append(MARKS[ours[0]])
    return [Project(name, len(count), sum(count)) for name, count in counts.items()]


def features_of(page: str) -> dict[str, set[str]]:
    """Return the features of each project in the two tables, one that is in both under one name.

    aiohikvision's are those it has, whole or in part. It has more: what no other project does is in
    a section of its own, in parts and not in rows.
    """
    found: dict[str, set[str]] = {"aiohikvision": set()}
    columns: list[str] = []
    table = 0
    for line in page.splitlines():
        if line.startswith("| Feature |"):
            columns = [COLUMNS[column] for column in cells(line)[1:-1]]
            table += 1
        elif not line.startswith("|"):
            columns = []
        elif columns:
            feature, *marks, ours = cells(line)
            if ours[:1] not in MARKS:
                continue
            name = feature if table == 1 else SAME.get(feature, f"{feature} (intercom)")
            if MARKS[ours[0]]:
                found["aiohikvision"].add(name)
            for project, mark in zip(columns, marks, strict=True):
                if mark:
                    found.setdefault(project, set()).add(name)
    return found


def count_ours(page: str) -> int:
    """Count the features of the two tables aiohikvision has."""
    return len(features_of(page)["aiohikvision"])


def overlap(radius: float, distance: float) -> float:
    """Return the part of a circle that is inside aiohikvision's, whose centre is that far."""
    if distance <= RADIUS - radius:
        return 1.0
    if distance >= RADIUS + radius:
        return 0.0
    ours = (distance**2 + RADIUS**2 - radius**2) / (2 * distance)
    theirs = distance - ours
    lens = (
        RADIUS**2 * math.acos(ours / RADIUS)
        - ours * math.sqrt(RADIUS**2 - ours**2)
        + radius**2 * math.acos(theirs / radius)
        - theirs * math.sqrt(radius**2 - theirs**2)
    )
    return lens / (math.pi * radius**2)


def distance_of(project: Project) -> float:
    """Return how far from the centre a project is for its covered part to be inside."""
    if project.covered == project.features:
        return RADIUS - project.radius - MARGIN
    near, far = RADIUS - project.radius, RADIUS + project.radius
    for _ in range(40):
        middle = (near + far) / 2
        if overlap(project.radius, middle) > project.share:
            near = middle
        else:
            far = middle
    return near


def place(project: Project) -> tuple[float, float]:
    """Return where the centre of a project is, on the canvas."""
    if project.name in INSIDE:
        if project.covered != project.features:
            msg = f"{project.name} is not covered whole any more: move it to ON_THE_EDGE"
            raise ValueError(msg)
        x, y = INSIDE[project.name]
        return X + x, Y + y
    angle = math.radians(ON_THE_EDGE[project.name][0])
    distance = distance_of(project)
    return X + distance * math.cos(angle), Y + distance * math.sin(angle)


def text(css: str, x: float, y: float, content: str) -> str:
    """Draw one line of text centred on x."""
    return f'<text class="{css}" x="{x:.0f}" y="{y:.0f}">{escape(content)}</text>'


def bubble(project: Project, percentage: str) -> list[str]:
    """Draw a project: what is covered over what is not, its name and its features."""
    x, y = place(project)
    circle = f'cx="{x:.1f}" cy="{y:.1f}" r="{project.radius:.1f}"'
    lines = LINES.get(project.name, (project.name,))
    count = str(project.features)
    parts = [f"<title>{escape(project.name)} ({count}): {project.percentage}%</title>"]
    if project.covered != project.features:
        parts.append(f'<circle class="lacking" {circle}/>')
    category = next(name for name, names in CATEGORIES.items() if project.name in names)
    parts.append(f'<circle class="covered {category}" {circle} clip-path="url(#covered)"/>')
    if project.name in NAMED_INSIDE:
        top = y - (len(lines) * LINE) / 2 + 6
        parts += [text("name inside", x, top + LINE * row, line) for row, line in enumerate(lines)]
        parts.append(text("count inside", x, top + LINE * len(lines), count))
    else:
        parts.append(text("count inside", x, y + 6, count))
        name_x, name_y = x, y + project.radius + LINE
        if project.name in ON_THE_EDGE:
            from_x, from_y = ON_THE_EDGE[project.name][1]
            name_x, name_y = X + from_x, Y + from_y
            lines = (*lines, percentage.format(project.percentage))
        parts += [text("name", name_x, name_y + LINE * row, line) for row, line in enumerate(lines)]
    return ["<g>", *(f"  {part}" for part in parts), "</g>"]


def legend(words: dict[str, str], features: dict[str, set[str]]) -> list[str]:
    """Say what each colour is for, and how many features its projects have, each one once."""
    parts = []
    for row, (category, names) in enumerate(CATEGORIES.items()):
        count = len(set[str]().union(*(features[name] for name in names)))
        y = HEIGHT - 100 + 28 * row
        parts.append(f'<circle class="covered {category}" cx="28" cy="{y}" r="9"/>')
        parts.append(text("key", 44, y + 6, f"{words[category]}: {count}"))
    return parts


def file_of(language: str) -> str:
    """Return the name of the SVG of a language."""
    return "coverage.svg" if language == "en" else f"coverage.{language}.svg"


def document(label: str, language: str, parts: list[str]) -> str:
    """Put a drawing in an SVG, with the style of a language."""
    style = STYLE.replace("\n  </style>", RIGHT_TO_LEFT) if language == "ar" else STYLE
    body = "\n".join(f"  {part}" for part in parts)
    size = f'viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}"'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" {size} role="img" aria-label={quoteattr(label)}>\n'
        f"{style}\n\n{body}\n</svg>\n"
    )


def figure(page: str, language: str) -> str:
    """Draw the whole SVG in a language."""
    words = TEXTS[language]
    projects = read_projects(page)
    whole = [project.name for project in projects if project.covered == project.features]
    partial = [
        f"{project.name} {words['percentage'].format(project.percentage)}"
        for project in projects
        if project.name not in whole
    ]
    label = words["aria"].format(whole=words["comma"].join(whole))
    if partial:
        label += f" {words['aria_partial'].format(partial=words['comma'].join(partial))}"
    parts = [
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="28" fill="#1c1c1e"/>',
        text("title", X, 76, words["title"]),
        text("sub", X, 112, words["circles"]),
        text("sub", X, 140, words["outside" if partial else "every"]),
        f'<circle cx="{X}" cy="{Y}" r="{RADIUS}" fill="url(#library)"/>',
        text("library", X, Y - 22, "aiohikvision"),
        text("ours", X, Y + 8, OURS),
        *(part for project in projects for part in bubble(project, words["percentage"])),
        *legend(words, features_of(page)),
    ]
    return document(label, language, parts)


def main() -> None:
    """Write the figure of each language."""
    parser = argparse.ArgumentParser(description="Draw the projects aiohikvision covers, as sets.")
    parser.add_argument("--library", type=Path, default=LIBRARY, help="the folder of aiohikvision")
    library: Path = parser.parse_args().library
    page = (library / PAGE).read_text(encoding="utf-8")
    for language in TEXTS:
        (library / IMAGES / file_of(language)).write_text(figure(page, language), encoding="utf-8")


if __name__ == "__main__":
    main()
