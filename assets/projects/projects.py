"""Draw why no project for Hikvision is enough: each lacks most of what the others do.

One SVG per language of the READMEs (projects.svg in English, projects.<language>.svg for the
others), from the marks of FEATURES.md.

Each project is a circle as large as the features it has in that page, and the overlap of two is as
large as the features they share, as close as circles can get: the script prints how far it is. The
figure says how many features there are, what part each project has, and how few projects together
have them all. Run it after changing a mark of the page, look at the figures, and commit them:

    python3 assets/projects/projects.py

It needs only the standard library, and takes about a minute: it searches for the places of the
circles. The search starts from fixed seeds, so the same page gives the same figure.
"""

# The texts are in Cyrillic, Arabic and Chinese too, with their own punctuation and wider letters
# ruff: noqa: RUF001, E501

from __future__ import annotations

import importlib.util
import math
import random
from itertools import combinations
from pathlib import Path
from typing import TYPE_CHECKING
from xml.sax.saxutils import quoteattr

if TYPE_CHECKING:
    from types import ModuleType

HERE = Path(__file__).resolve().parent


def coverage_script() -> ModuleType:
    """Load coverage.py, in the folder next to this one: by its path, for the tool that measures tests has its name."""
    spec = importlib.util.spec_from_file_location("coverage_figure", HERE.parent / "coverage" / "coverage.py")
    assert spec is not None  # noqa: S101 - the file is in the folder next to this one
    assert spec.loader is not None  # noqa: S101
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


coverage = coverage_script()

# The texts of each language; those both figures have are in coverage.py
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
        # No noun follows a number: in Russian its form would change with the number's last digits
        "claim": (
            "Функций: {all}, проектов: {count}; у самого большого {largest}, а чтобы собрать все, нужно {needed}"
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

# The canvas, and the point of it the circles are placed around
WIDTH, HEIGHT = 1000, 930
X, Y = 500, 530
# The radius of a project with one feature; the area grows with the features
UNIT = 27
# How far apart two projects that share nothing stay
GAP = 12
# How long the search is: its moves, and how many times it starts again
MOVES, SEEDS = 40_000, 8
# The middle of the drawing, from the centre the layout counts from, and the room around it: the names
# of the circles that overlap the most go there
MIDDLE = 10
ACROSS, DOWN = 390, 345
# How much a circle is drawn to the middle: little, only to choose between places as good
PULL = 0.02
# Names too long for one line
LINES = {name: lines for name, lines in coverage.LINES.items() if name != "Hikvision-Addons"}
# A box: left, top, right and bottom. No name goes where the colours are explained
Box = tuple[float, float, float, float]
LEGEND: Box = (16, HEIGHT - 104, 190, HEIGHT - 16)

COLORS = {"cameras": "#f58f86", "doors": "#ffc4bd", "others": "#ffffff"}
STYLE = f"""\
  <style>
    text {{ font-family: {coverage.FONTS}; text-anchor: middle; }}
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


def shared_area(one: float, other: float, distance: float) -> float:
    """Return the area two circles share, from their radii and how far apart they are."""
    if distance >= one + other:
        return 0.0
    if distance <= abs(one - other):
        return math.pi * min(one, other) ** 2
    near = (distance**2 + one**2 - other**2) / (2 * distance)
    far = distance - near
    return (
        one**2 * math.acos(max(-1.0, min(1.0, near / one)))
        - near * math.sqrt(max(0.0, one**2 - near**2))
        + other**2 * math.acos(max(-1.0, min(1.0, far / other)))
        - far * math.sqrt(max(0.0, other**2 - far**2))
    )


class Layout:
    """Circles whose areas, and the areas they share, are as close as can be to the features."""

    def __init__(self, features: dict[str, set[str]]) -> None:
        """Take the features of each project."""
        self.features = features
        self.radius = {name: UNIT * math.sqrt(len(has)) for name, has in features.items()}
        self.places: dict[str, tuple[float, float]] = {}

    def shared(self, one: str, other: str) -> int:
        """Count the features two projects both have."""
        return len(self.features[one] & self.features[other])

    def drawn(self, one: str, other: str) -> float:
        """Return how many features the overlap of two circles shows."""
        distance = math.dist(self.places[one], self.places[other])
        return shared_area(self.radius[one], self.radius[other], distance) / (math.pi * UNIT**2)

    def pair_cost(self, one: str, other: str) -> float:
        """Return how wrong the overlap of two circles is."""
        shared = self.shared(one, other)
        distance = math.dist(self.places[one], self.places[other])
        a, b = self.radius[one], self.radius[other]
        if not shared:
            near = max(0.0, a + b + GAP - distance) / UNIT
            return near**2
        if distance >= a + b:
            return shared**2 + ((distance - a - b) / UNIT) ** 2
        cost = (self.drawn(one, other) - shared) ** 2
        if shared == min(len(self.features[one]), len(self.features[other])):
            # One has all the other does: inside it
            cost += 9 * (max(0.0, distance - abs(a - b) + 5) / UNIT) ** 2
        return cost

    def edge_cost(self, name: str) -> float:
        """Return how far out of the canvas a circle is."""
        x, y = self.places[name]
        y -= MIDDLE
        radius = self.radius[name]
        out = max(0.0, abs(x) + radius - ACROSS) + max(0.0, abs(y) + radius - DOWN)
        return 30 * (out / UNIT) ** 2 + PULL * (x**2 + y**2) / UNIT**2

    def cost(self, name: str) -> float:
        """Return how wrong everything about one circle is."""
        pairs = sum(self.pair_cost(name, other) for other in self.places if other != name)
        return self.edge_cost(name) + pairs

    def total(self) -> float:
        """Return how wrong the whole drawing is."""
        pairs = sum(self.pair_cost(one, other) for one, other in combinations(self.places, 2))
        return pairs + sum(self.edge_cost(name) for name in self.places)

    def search(self) -> None:
        """Find the places by simulated annealing, several times, and keep the best."""
        best, found = math.inf, self.places
        for seed in range(SEEDS):
            chance = random.Random(seed)  # noqa: S311 - not for security
            self.places = {
                name: (chance.uniform(-200, 200), chance.uniform(-200, 200)) for name in self.features
            }
            names = list(self.places)
            for step in range(MOVES):
                cold = step / MOVES
                heat, reach = 40 * (1e-4**cold), 150 * (0.006**cold)
                name = names[step % len(names)]
                before, place = self.cost(name), self.places[name]
                self.places[name] = (place[0] + chance.gauss(0, reach), place[1] + chance.gauss(0, reach))
                worse = self.cost(name) - before
                if worse > 0 and chance.random() > math.exp(-worse / heat):
                    self.places[name] = place
            if self.total() < best:
                best, found = self.total(), dict(self.places)
        self.places = found

    def error(self) -> str:
        """Say how far the drawing is from the features."""
        pairs = [
            (abs(self.drawn(one, other) - self.shared(one, other)), one, other)
            for one, other in combinations(self.places, 2)
        ]
        rows = [
            f"{one} and {other}: {self.drawn(one, other):.1f} drawn, {self.shared(one, other)} shared"
            for _, one, other in sorted(pairs, reverse=True)[:5]
        ]
        mean = sum(error for error, _, _ in pairs) / len(pairs)
        return f"mean error {mean:.2f} features; worst: {'; '.join(rows)}"


def crosses(box: Box, x: float, y: float, radius: float) -> bool:
    """Say whether the outline of a circle goes through a box."""
    left, top, right, bottom = box
    nearest = math.hypot(x - min(max(x, left), right), y - min(max(y, top), bottom))
    farthest = max(math.hypot(x - a, y - b) for a in (left, right) for b in (top, bottom))
    return nearest < radius < farthest


def meet(one: Box, other: Box) -> bool:
    """Say whether two boxes overlap."""
    return one[0] < other[2] and other[0] < one[2] and one[1] < other[3] and other[1] < one[3]


class Names:
    """Where each name goes: in the part of its circle nobody shares, or outside with a line to it."""

    def __init__(self, layout: Layout) -> None:
        """Take the circles where they are drawn."""
        self.circles = {name: (X + x, Y + y, layout.radius[name]) for name, (x, y) in layout.places.items()}
        self.anchors = {name: self.freest(name) for name in self.circles}
        self.taken: list[Box] = [LEGEND]

    def holds(self, outer: str, inner: str) -> bool:
        """Say whether a circle has another one inside."""
        a, b = self.circles[outer], self.circles[inner]
        return math.hypot(a[0] - b[0], a[1] - b[1]) + b[2] <= a[2] + 2

    def alone(self, name: str) -> bool:
        """Say whether a circle overlaps no other."""
        x, y, radius = self.circles[name]
        return all(
            other == name or math.hypot(x - a, y - b) >= radius + size
            for other, (a, b, size) in self.circles.items()
        )

    def depth(self, name: str, x: float, y: float) -> float:
        """Return how far a point of a circle is from the parts it shares, or how wrong it is."""
        own = self.circles[name]
        room = own[2] - math.hypot(x - own[0], y - own[1])
        for other, (a, b, radius) in self.circles.items():
            if other != name and not self.holds(other, name):
                room = min(room, math.hypot(x - a, y - b) - radius)
        return room

    def freest(self, name: str) -> tuple[float, float]:
        """Return the point of a circle that is the farthest from the parts it shares."""
        x, y, radius = self.circles[name]
        around = range(-int(radius), int(radius) + 1, 6)
        points = ((x + a, y + b) for a in around for b in around if math.hypot(a, b) < radius)
        return max(points, key=lambda point: self.depth(name, *point))

    def cost(self, name: str, box: Box) -> float:
        """Return how bad a place is for a name."""
        x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        own, anchor = self.circles[name], self.anchors[name]
        if any(meet(box, other) for other in self.taken):
            return math.inf
        crossed = sum(crosses(box, *circle) for circle in self.circles.values())
        # Not over the point another name may need for its line
        crossed += 4 * sum(
            meet((a - 8, b - 8, a + 8, b + 8), box) for other, (a, b) in self.anchors.items() if other != name
        )
        strangers = sum(
            math.hypot(x - a, y - b) < radius
            for other, (a, b, radius) in self.circles.items()
            if other != name and not self.holds(other, name)
        )
        if math.hypot(x - own[0], y - own[1]) < own[2] and not crosses(box, *own):
            return 30 * crossed + 45 * strangers + 0.1 * math.hypot(x - own[0], y - own[1])
        line = [(x + (anchor[0] - x) * part / 12, y + (anchor[1] - y) * part / 12) for part in range(3, 12)]
        over = sum(meet((a - 4, b - 4, a + 4, b + 4), other) for a, b in line for other in self.taken)
        through = sum(
            math.hypot(a - u, b - v) < radius
            for a, b in line
            for other, (u, v, radius) in self.circles.items()
            if other != name and math.hypot(anchor[0] - u, anchor[1] - v) >= radius
        )
        far = math.hypot(x - anchor[0], y - anchor[1])
        return 70 + 60 * crossed + 80 * strangers + 0.6 * far + 60 * over + 15 * through

    def place(self, name: str) -> tuple[float, float, tuple[float, float] | None]:
        """Take the best place left for a name: its centre, and the point its line goes to, if any."""
        lines = LINES.get(name, (name,))
        wide = max(len(line) for line in lines) * 8.6 + 8
        high = 18 * (len(lines) + 1) + 4
        x, y, radius = self.circles[name]
        box = min(
            (
                (a - wide / 2, b - high / 2, a + wide / 2, b + high / 2)
                for a in range(int(wide / 2) + 10, WIDTH - int(wide / 2) - 10, 6)
                for b in range(165, HEIGHT - 40, 6)
            ),
            key=lambda box: self.cost(name, box),
        )
        self.taken.append(box)
        a, b = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        away = math.hypot(a - x, b - y)
        if not (away >= radius or crosses(box, x, y, radius)) or (self.alone(name) and away < radius + 60):
            return a, b, None
        to_x, to_y = self.anchors[name]
        steps = [(a + (to_x - a) * part / 20, b + (to_y - b) * part / 20) for part in range(21)]
        self.taken += [(u - 5, v - 5, u + 5, v + 5) for u, v in steps]
        return a, b, (to_x, to_y)

    def places(self) -> dict[str, tuple[float, float, tuple[float, float] | None]]:
        """Place every name, those of the smallest circles first: they have the least room."""
        return {
            name: self.place(name) for name in sorted(self.circles, key=lambda name: self.circles[name][2])
        }


def category_of(name: str) -> str:
    """Return what a project is for."""
    return next(category for category, names in coverage.CATEGORIES.items() if name in names)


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
    parts += [coverage.text("name", x, top + 18 * row, line) for row, line in enumerate(lines)]
    return [*parts, coverage.text("count", x, top + 18 * len(lines), count)]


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
    names = Names(layout).places()
    order = sorted(layout.places, key=lambda name: -layout.radius[name])
    parts = [
        f"<g><title>{name} ({len(layout.features[name])})</title>"
        f'<circle class="project {category_of(name)}" cx="{X + layout.places[name][0]:.1f}" '
        f'cy="{Y + layout.places[name][1]:.1f}" r="{layout.radius[name]:.1f}"/></g>'
        for name in order
    ]
    for name in order:
        count = len(layout.features[name])
        parts += name_of(name, f"{count} · {math.floor(100 * count / every + 0.5)}%", *names[name])
    return parts


def legend(words: dict[str, str], features: dict[str, set[str]]) -> list[str]:
    """Say how many features the projects of each colour have, and which has the most of them."""
    parts = []
    for row, (category, names) in enumerate(coverage.CATEGORIES.items()):
        count = len(set[str]().union(*(features[name] for name in names)))
        y = HEIGHT - 86 + 28 * row
        parts.append(f'<circle class="{category}" cx="32" cy="{y}" r="9"/>')
        most = max(names, key=lambda name: len(features[name]))
        words_of = f"{words[category]}: {count} ({most}: {len(features[most])})"
        parts.append(coverage.text("key", 48, y + 6, words_of))
    return parts


def figure(circles: list[str], features: dict[str, set[str]], needed: int, language: str) -> str:
    """Draw the whole SVG in a language."""
    words = coverage.TEXTS[language] | TEXTS[language]
    claim = words["claim"].format(
        all=len(set[str]().union(*features.values())),
        count=len(features),
        largest=max(len(has) for has in features.values()),
        needed=needed,
    )
    counts = [f"{name} {len(features[name])}" for names in coverage.CATEGORIES.values() for name in names]
    parts = [
        f'<rect width="{WIDTH}" height="{HEIGHT}" rx="28" fill="#1c1c1e"/>',
        coverage.text("title", WIDTH / 2, 70, words["title"]),
        coverage.text("claim", WIDTH / 2, 106, claim),
        coverage.text("sub", WIDTH / 2, 134, words["how"]),
        *circles,
        *legend(words, features),
    ]
    style = STYLE
    if language == "ar":
        style = style.replace("\n  </style>", coverage.RIGHT_TO_LEFT.replace(".sub", ".sub, .claim"))
    body = "\n".join(f"  {part}" for part in parts)
    size = f'viewBox="0 0 {WIDTH} {HEIGHT}" width="{WIDTH}" height="{HEIGHT}"'
    label = quoteattr(f"{words['title']}. {claim}. {words['comma'].join(counts)}")
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" {size} role="img" aria-label={label}>\n'
        f"{style}\n\n{body}\n</svg>\n"
    )


def file_of(language: str) -> Path:
    """Name the file of a language: projects.svg in English."""
    suffix = "" if language == "en" else f".{language}"
    return HERE / f"projects{suffix}.svg"


def main() -> None:
    """Search for the places and write the figure in every language."""
    features: dict[str, set[str]] = coverage.features_of(coverage.PAGE.read_text(encoding="utf-8"))
    del features["aiohikvision"]
    layout = Layout(features)
    layout.search()
    print(layout.error())  # noqa: T201 - what a script of the terminal says
    circles = drawing(layout, len(set[str]().union(*features.values())))
    needed = fewest(features)
    for language in TEXTS:
        file_of(language).write_text(figure(circles, features, needed, language), encoding="utf-8")


if __name__ == "__main__":
    main()
