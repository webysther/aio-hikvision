#!/usr/bin/env python3
"""Draw why no project for Hikvision is enough: each lacks most of what the others do.

Each project is a circle as large as the features it has in aiohikvision's docs/coverage.md, and the
overlap of two is as large as the features they share, as close as circles can get: the search says
how far it is. The figure says how many features there are, what part each project has, and how few
projects together have them all. One SVG per language goes to aiohikvision's docs/images/, for its README::

    python scripts/projects_figure.py                     # reads the aiohikvision next to this folder
    python scripts/projects_figure.py --library FOLDER    # reads another copy of it

It needs nothing but Python, and takes some minutes. The search starts from fixed seeds: the same
page gives the same figure.
"""

# The texts are in Cyrillic, Arabic and Chinese too, with their own punctuation
# ruff: noqa: RUF001

from __future__ import annotations

import argparse
import math
from itertools import combinations
from pathlib import Path
from xml.sax.saxutils import quoteattr

import coverage_figure
from coverage_drafts import HEIGHT, LINES, WIDTH, Layout, X, Y, label_places, read_projects, worst
from coverage_figure import CATEGORIES, FONTS, IMAGES, LIBRARY, PAGE, features_of, file_of, text

# The texts of each language; those both figures have are in coverage_figure.py
TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "title": "No project does it all",
        "claim": (
            "{all} features in {count} projects: the largest has {largest}, and it takes {needed} to have them all"
        ),
        "how": "Larger circle, more features; where two overlap, what both do (approximately)",
    },
    "pt-BR": {
        "title": "Nenhum projeto faz tudo",
        "claim": (
            "{all} recursos em {count} projetos: o maior tem {largest}, e só juntando {needed} se tem todos"
        ),
        "how": "Círculo maior, mais recursos; onde dois se cruzam, o que ambos fazem (aproximado)",
    },
    "es": {
        "title": "Ningún proyecto lo hace todo",
        "claim": (
            "{all} funciones en {count} proyectos: el mayor tiene {largest} y hacen falta {needed} para tenerlas todas"
        ),
        "how": "Círculo mayor, más funciones; donde dos se cruzan, lo que ambos hacen (aproximado)",
    },
    "fr": {
        "title": "Aucun projet ne fait tout",
        "claim": (
            "{all} fonctions, {count} projets : le plus grand en a {largest}, il en faut {needed} pour les avoir toutes"
        ),
        "how": "Plus grand cercle, plus de fonctions ; au croisement, ce que les deux font (approximatif)",
    },
    "ar": {
        "title": "لا مشروع يفعل كل شيء",
        "claim": ("{all} ميزات في {count} مشروعًا: أكبرها فيه {largest}، ولا تكتمل إلا بجمع {needed} منها"),
        "how": "كلما كبرت الدائرة زادت الميزات؛ وحيث تتقاطع دائرتان ما يفعله كلاهما (تقريبًا)",
    },
    "ru": {
        "title": "Ни один проект не умеет всё",
        "claim": (
            "{all} функций в {count} проектах: у самого большого {largest}, а чтобы собрать все, нужно {needed}"
        ),
        "how": "Чем больше круг, тем больше функций; на пересечении — общие (приблизительно)",
    },
    "de": {
        "title": "Kein Projekt kann alles",
        "claim": (
            "{all} Funktionen in {count} Projekten: das größte hat {largest}, für alle braucht es {needed}"
        ),
        "how": "Größerer Kreis, mehr Funktionen; wo zwei sich schneiden, was beide können (ungefähr)",
    },
    "it": {
        "title": "Nessun progetto fa tutto",
        "claim": (
            "{all} funzioni in {count} progetti: il più grande ne ha {largest}, ne servono {needed} per averle tutte"
        ),
        "how": "Cerchio più grande, più funzioni; dove due si incrociano, ciò che fanno entrambi (circa)",
    },
    "zh-CN": {
        "title": "没有一个项目什么都能做",
        "claim": ("{count} 个项目共 {all} 项功能：最大的有 {largest} 项，要凑齐全部需要 {needed} 个项目"),
        "how": "圆越大，功能越多；两圆重叠处是两者都有的功能（近似）",
    },
}

# The radius of a project with one feature
UNIT = 27
# The middle of the drawing, from the centre the layout counts from, and the room around it: the names
# of the circles that overlap the most go there
MIDDLE = 10
ACROSS, DOWN = 390, 345
# How much a circle is drawn to the middle: little, only to choose between places as good
PULL = 0.02

COLORS = {"cameras": "#f58f86", "doors": "#ffc4bd", "others": "#ffffff"}
STYLE = f"""\
  <style>
    text {{ font-family: {FONTS}; text-anchor: middle; }}
    .title {{ font-size: 40px; font-weight: 700; fill: #ffffff; }}
    .sub {{ font-size: 20px; fill: #a8a8ad; }}
    .claim {{ font-size: 20px; fill: #ffffff; }}
    .name {{ font-size: 15px; font-weight: 600; fill: #ffffff; }}
    .count {{ font-size: 15px; fill: #ffffff; }}
    .name, .count {{ paint-order: stroke; stroke: #1c1c1e; stroke-width: 3.5px; stroke-linejoin: round; }}
    .key {{ font-size: 18px; fill: #d5d5da; text-anchor: start; }}
    .leader {{ stroke: #ffffff; stroke-width: 1.5; }}
    .cameras {{ fill: {COLORS["cameras"]}; stroke: {COLORS["cameras"]}; }}
    .doors {{ fill: {COLORS["doors"]}; stroke: {COLORS["doors"]}; }}
    .others {{ fill: {COLORS["others"]}; stroke: {COLORS["others"]}; }}
    .project {{ fill-opacity: 0.3; stroke-width: 2.5; }}
  </style>"""


class Free(Layout):
    """The projects alone: they only have to stay on the canvas."""

    def edge_cost(self, name: str) -> float:
        """Return how far out of the canvas a circle is."""
        x, y = self.places[name]
        y -= MIDDLE
        radius = self.radius[name]
        out = max(0.0, abs(x) + radius - ACROSS) + max(0.0, abs(y) + radius - DOWN)
        return 30 * (out / self.unit) ** 2 + PULL * (x**2 + y**2) / self.unit**2


def category_of(name: str) -> str:
    """Return what a project is for."""
    return next(category for category, names in CATEGORIES.items() if name in names)


def name_of(name: str, count: str, x: float, y: float, anchor: tuple[float, float] | None) -> list[str]:
    """Write the name of a project and its features, with a line to its circle when it is outside."""
    lines = LINES.get(name, (name,))
    parts = []
    if anchor:
        half, high = max(len(line) for line in lines) * 4.3 + 4, 9 * (len(lines) + 1) + 2
        across, down = anchor[0] - x, anchor[1] - y
        scale = min(half / abs(across) if across else math.inf, high / abs(down) if down else math.inf)
        if scale < 1:
            parts.append(
                f'<line class="leader" x1="{x + across * scale:.0f}" y1="{y + down * scale:.0f}" '
                f'x2="{anchor[0]:.0f}" y2="{anchor[1]:.0f}"/>'
            )
        parts.append(f'<circle cx="{anchor[0]:.0f}" cy="{anchor[1]:.0f}" r="3.5" fill="#ffffff"/>')
    top = y - 9 * (len(lines) + 1) + 14
    parts += [text("name", x, top + 18 * row, line) for row, line in enumerate(lines)]
    return [*parts, text("count", x, top + 18 * len(lines), count)]


def fewest(features: dict[str, set[str]]) -> int:
    """Return how few projects together have every feature there is."""
    every = set[str]().union(*features.values())
    return next(
        size
        for size in range(1, len(features) + 1)
        if any(set[str]().union(*some) == every for some in combinations(features.values(), size))
    )


def drawing(layout: Layout, every: int) -> list[str]:
    """Draw the circles and their names, the same in every language."""
    names = label_places(layout, library=False)
    order = sorted(layout.places, key=lambda name: -layout.radius[name])
    parts = [
        f"<g><title>{name} ({len(layout.projects[name].features)})</title>"
        f'<circle class="project {category_of(name)}" cx="{X + layout.places[name][0]:.1f}" '
        f'cy="{Y + layout.places[name][1]:.1f}" r="{layout.radius[name]:.1f}"/></g>'
        for name in order
    ]
    for name in order:
        count = len(layout.projects[name].features)
        parts += name_of(name, f"{count} · {math.floor(100 * count / every + 0.5)}%", *names[name])
    return parts


def legend(words: dict[str, str], features: dict[str, set[str]]) -> list[str]:
    """Say how many features the projects of each colour have, and which has the most of them."""
    parts = []
    for row, (category, names) in enumerate(CATEGORIES.items()):
        count = len(set[str]().union(*(features[name] for name in names)))
        y = HEIGHT - 86 + 28 * row
        parts.append(f'<circle class="{category}" cx="32" cy="{y}" r="9"/>')
        most = max(names, key=lambda name: len(features[name]))
        words_of = f"{words[category]}: {count} ({most}: {len(features[most])})"
        parts.append(text("key", 48, y + 6, words_of))
    return parts


def figure(circles: list[str], features: dict[str, set[str]], needed: int, language: str) -> str:
    """Draw the whole SVG in a language."""
    words = coverage_figure.TEXTS[language] | TEXTS[language]
    claim = words["claim"].format(
        all=len(set[str]().union(*features.values())),
        count=len(features),
        largest=max(len(has) for has in features.values()),
        needed=needed,
    )
    counts = [f"{name} {len(features[name])}" for names in CATEGORIES.values() for name in names]
    parts = [
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="28" fill="#1c1c1e"/>',
        text("title", WIDTH / 2, 70, words["title"]),
        text("claim", WIDTH / 2, 106, claim),
        text("sub", WIDTH / 2, 134, words["how"]),
        *circles,
        *legend(words, features),
    ]
    style = STYLE
    if language == "ar":
        style = style.replace("\n  </style>", coverage_figure.RIGHT_TO_LEFT.replace(".sub", ".sub, .claim"))
    body = "\n".join(f"  {part}" for part in parts)
    size = f'viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}"'
    label = quoteattr(f"{words['title']}. {claim}. {words['comma'].join(counts)}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" {size} role="img" aria-label={label}>\n'
        f"{style}\n\n{body}\n</svg>\n"
    )


def main() -> None:
    """Search for the places and write the figure of each language."""
    parser = argparse.ArgumentParser(description="Draw the projects for Hikvision, as sets.")
    parser.add_argument("--library", type=Path, default=LIBRARY, help="the folder of aiohikvision")
    library: Path = parser.parse_args().library
    page = (library / PAGE).read_text(encoding="utf-8")
    layout = Free(read_projects(page), UNIT, "all")
    layout.search()
    print(worst(layout))
    features = features_of(page)
    del features["aiohikvision"]
    circles = drawing(layout, len(set[str]().union(*features.values())))
    needed = fewest(features)
    for language in TEXTS:
        name = file_of(language).replace("coverage", "projects")
        (library / IMAGES / name).write_text(figure(circles, features, needed, language), encoding="utf-8")


if __name__ == "__main__":
    main()
