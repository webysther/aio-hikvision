"""Where detections watch: the regions and lines drawn on a channel's picture."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, TypedDict

from aiohikvision.models._coded import CodedEnum, coded
from aiohikvision.models.detections import Detection
from aiohikvision.models.schedules import Analytic

if TYPE_CHECKING:
    from collections.abc import Sequence

type Point = tuple[int, int]
"""A place in the picture, x then y, in the units of its ``screen`` (:class:`DrawnAreas`).

The picture is divided in as many units as the device says, whatever its resolution: 1000 by 1000
for the detections, 704 by 576 for the privacy masks of a camera. Both sides count from 0
to that number. x grows to the right and **y grows upwards: 0 is the bottom edge**, seen on a
camera that keeps its motion area both as a polygon and as a grid."""


@coded(PRIVACY_MASK=1, REGION_OF_INTEREST=2)
class PictureRegion(CodedEnum):
    """Regions of the picture that are no detection's."""

    PRIVACY_MASK = "privacy_mask"
    """Covered in the video and the recordings (``privacyMask``)."""
    REGION_OF_INTEREST = "region_of_interest"
    """Encoded with more quality than the rest of a stream (``ROI``)."""


type AreaKind = Detection | Analytic | PictureRegion
"""What an area is for."""


@coded(LEFT_TO_RIGHT=1, RIGHT_TO_LEFT=2, ANY=3, OTHER=4)
class CrossingDirection(CodedEnum):
    """Which way something crosses a line to be detected."""

    LEFT_TO_RIGHT = "left_to_right"
    RIGHT_TO_LEFT = "right_to_left"
    ANY = "any"
    OTHER = "other"
    """A way this library does not know; it cannot be written."""


@dataclass(frozen=True, slots=True)
class Area:
    """A region (3 points or more) or a line (2 points) drawn on the picture.

    What its document does not write is None: each kind of area has its own settings.
    """

    id: str
    """Its id on the channel, from ``1``: what a change names."""
    points: tuple[Point, ...] = ()
    """Its corners, or the ends of the line. A device lists the areas it can hold, drawn or not: one
    not drawn has none, or all in one spot (:attr:`drawn`)."""
    enabled: bool | None = None
    """Whether it is watched (or, a mask, applied), when areas are switched one by one."""
    sensitivity: int | None = None
    """How easily it detects: higher is easier. The range is the device's (1 to 100, mostly)."""
    time_threshold: int | None = None
    """Seconds something stays in the region before it is detected."""
    occupation: int | None = None
    """How much of the region a target fills to be detected (``objectOccupation``)."""
    direction: CrossingDirection | None = None
    """Which way a line is crossed."""
    targets: tuple[str, ...] = ()
    """What it looks for, as the device names it (``human``, ``vehicle``, ``others``, ``all``); empty
    when it does not tell targets apart."""
    name: str | None = None
    """Its name; only masks and regions of interest have one."""
    quality: int | None = None
    """How much better a region of interest is encoded, from 1 to 6."""
    mask: str | None = None
    """What covers a privacy mask, as the device names it (``black``, ``mosaic``…)."""
    excluded: bool | None = None
    """Whether a region of motion is taken out of the others instead of watched, on a camera of
    before ISAPI."""

    @property
    def drawn(self) -> bool:
        """Return whether it has a shape: a place not drawn yet has no points, or all in one spot."""
        return len(set(self.points)) > 1


@dataclass(frozen=True, slots=True)
class DrawnAreas:
    """The areas of one kind on a channel."""

    areas: tuple[Area, ...]
    """Each place the device has for an area, drawn or not."""
    screen: tuple[int, int] | None = None
    """The width and height the points count in (:data:`Point`); None when the device does not say."""
    enabled: bool | None = None
    """Whether the detection (or the masks, or the regions of interest) is on at all."""

    def get(self, area_id: str) -> Area | None:
        """Return the area of an id; None when the channel has none."""
        return next((area for area in self.areas if area.id == area_id), None)


class AreaChange(TypedDict, total=False):
    """What to change of an area; each as the field of :class:`Area` of its name."""

    points: Sequence[Point]
    enabled: bool
    sensitivity: int
    time_threshold: int
    occupation: int
    direction: CrossingDirection
    targets: Sequence[str]
    name: str
    quality: int
    mask: str


@dataclass(frozen=True, slots=True)
class Levels:
    """The values a number takes."""

    minimum: int
    """The least."""
    maximum: int
    """The most."""
    step: int = 1
    """What separates two values."""


@dataclass(frozen=True, slots=True)
class AreaLimits:
    """What the areas of a kind accept on a channel; what the device does not say is None or empty."""

    areas: int | None = None
    """How many it holds."""
    points: Levels | None = None
    """How many points a region has."""
    sensitivity: Levels | None = None
    """The sensitivities."""
    time_threshold: Levels | None = None
    """The time thresholds, in seconds."""
    occupation: Levels | None = None
    """The occupations."""
    targets: tuple[str, ...] = ()
    """The targets, as :attr:`Area.targets`."""
    qualities: tuple[str, ...] = ()
    """The qualities of a region of interest."""
    masks: tuple[str, ...] = ()
    """What can cover a privacy mask."""


type Cells = tuple[tuple[bool, ...], ...]
"""The cells of a grid over the picture: its rows from the top, each from the left; True is watched."""


@dataclass(frozen=True, slots=True)
class MotionArea:
    """Where motion is looked for, as cells of a grid, as polygons, or both.

    Some cameras draw polygons and keep the cells they cover in step; they still call it a grid.
    """

    cells: Cells = ()
    """The grid, 22 columns by 18 rows on most cameras; empty when the device writes none."""
    areas: tuple[Area, ...] = ()
    """The polygons, with their points only; empty on a device with a grid alone."""
    region_type: str = ""
    """What the device says it uses: ``grid``, ``region`` (polygons), ``roi`` or ``none``."""
    sensitivity: int | None = None
    """How easily it detects: higher is easier. 0 to 100 by twenties on cameras, 1 to 6 on a
    door station."""
    targets: tuple[str, ...] = ()
    """The targets it keeps (``human``, ``vehicle``); empty when it keeps any."""
    screen: tuple[int, int] = (1000, 1000)
    """The width and height the points of the polygons count in. No device seen writes it: their
    points go up to 1000."""
