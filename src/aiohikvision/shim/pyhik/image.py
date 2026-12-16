# Copyright (c) John Mihalic 2016, MIT License
# Copyright (c) 2026 Josh Casada, MIT License
"""A stand-in for ``pyhik.image``: the image settings a device offers, read from its documents.

The names, the answers and the texts are those of pyHik (MIT, John Mihalic, in part from
JoshADC/hikvision_isapi, MIT); aiohikvision reads and edits the documents, and knows which settings
exclude each other. A setting goes by its path without namespaces: ``Exposure/OverexposeSuppress/enabled``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from http import HTTPStatus
from typing import TYPE_CHECKING, Final
from xml.etree.ElementTree import ParseError

from aiohikvision.isapi.wire.xmlview import RawDocument, XmlNode, parse
from aiohikvision.parsers.image_conflicts import FEATURES, blockers, is_off

if TYPE_CHECKING:
    from collections.abc import Iterator

STRUCTURAL_PATHS: Final = frozenset({"id", "enabled", "videoInputID"})
"""What identifies a channel in its image document: no setting."""
ADDED_OFF_VALUE: Final = "OFF"
"""The off option of a mode that has none, but is written with its switch: the direction of the flip."""
NO_SUB_STATUS: Final = "noSubStatus"
"""The ``sub_status`` of a refusal that gives no reason."""
PRIVILEGE_SUB_STATUSES: Final = frozenset({"lowPrivilege", NO_SUB_STATUS, ""})
"""The reasons of a 403 that are about the rights of the account."""
CONFLICT_DESCRIPTIONS: Final = {
    "HLCMutexWDROrDehaze": (
        "WDR or defog cannot be turned on while HLC (Highlight Compensation) is on. Turn HLC off first."
    ),
    "WDROrDehazeMutexHLC": (
        "HLC (Highlight Compensation) cannot be turned on while WDR or defog is on."
        " Turn WDR and defog off first."
    ),
}
"""What a conflict that stays means."""

_MODES_REQUIRED_WHEN_ON: Final = frozenset({"imageflip/imageflipstyle"})
_APPLIED_STATUS_CODES: Final = frozenset({"1", "7"})
"""Done, and done once the device restarts."""


class ImageSettingType(Enum):
    """What a setting takes."""

    SWITCH = "switch"
    NUMBER = "number"
    SELECT = "select"


@dataclass
class ImageSetting:
    """A setting of the picture, with what it allows and its value now."""

    path: str
    type: ImageSettingType
    options: list[str] = field(default_factory=list)
    min_value: float | None = None
    max_value: float | None = None
    value: str | None = None
    linked_enabled_path: str | None = None
    """The switch a choice is one control with (``BLC/enabled`` of ``BLC/BLCMode``), not listed by itself."""
    off_value: str | None = None
    """The option that switches it off: the device's own, or :data:`ADDED_OFF_VALUE`."""

    @property
    def off_value_written(self) -> bool:
        """Whether the off option is the device's own, so written to it."""
        return self.off_value is not None and is_off(self.off_value)


@dataclass
class ImageWriteResult:
    """How a device took a change."""

    success: bool
    status_code: int
    """The HTTP status of the last request; 0 when nothing was sent."""
    sub_status: str
    """The device's ``subStatusCode``, ``ok``, or a reason of pyHik's own (``pathNotFound``)."""
    also_changed: dict[str, str] = field(default_factory=dict)
    """The settings switched off to make room, with their new value; also for a change refused after."""

    @property
    def error_description(self) -> str:
        """A failure in words."""
        if self.sub_status in CONFLICT_DESCRIPTIONS:
            return f"{CONFLICT_DESCRIPTIONS[self.sub_status]} ({self.sub_status})"
        detail = f"HTTP {self.status_code}" if self.sub_status == NO_SUB_STATUS else self.sub_status
        if self.status_code == HTTPStatus.FORBIDDEN and self.sub_status in PRIVILEGE_SUB_STATUSES:
            detail += (
                " - permission denied. Check that the user has remote configuration write privileges"
                " on the device."
            )
        return detail


@dataclass
class ImageChannelInfo:
    """A channel that has image settings."""

    id: int
    enabled: bool | None = None
    input_port: int | None = None


def document(xml: str | bytes) -> XmlNode:
    """Read a document; one that is not XML raises the ``ParseError`` of ElementTree, as pyHik does."""
    try:
        return parse(xml)
    except ValueError as err:
        raise ParseError(str(err)) from err


def is_true(node: XmlNode) -> bool:
    """Return whether a switch is on: ``true``, in any case."""
    return (node.value or "").lower() == "true"


def parse_image_values(xml: str | bytes) -> dict[str, str]:
    """Return each value of an image document by its path; the first, of an element that repeats."""
    values: dict[str, str] = {}
    for path, node in _walk(document(xml), "", repeated=True):
        if node.value and not len(node.element):
            values.setdefault(path, node.value)
    return values


def _walk(node: XmlNode, parent: str, *, repeated: bool) -> Iterator[tuple[str, XmlNode]]:
    """Yield every element under a node with its path, in document order; of a list, the first unless told."""
    names = set()
    for child in node.children():
        if child.name in names and not repeated:
            continue
        names.add(child.name)
        path = f"{parent}{child.name}"
        yield path, child
        yield from _walk(child, f"{path}/", repeated=repeated)


def parse_image_capabilities(
    capabilities_xml: str | bytes, values_xml: str | bytes | None = None
) -> list[ImageSetting]:
    """Return the settings of a capabilities document, with the values of the image document if given."""
    current = parse_image_values(values_xml) if values_xml is not None else {}
    settings: dict[str, ImageSetting] = {}
    for path, node in _walk(document(capabilities_xml), "", repeated=False):
        setting = _setting(path, node) if path not in STRUCTURAL_PATHS else None
        if setting is not None:
            setting.value = current.get(path, setting.value)
            settings[path] = setting
    _link(settings, current if values_xml is not None else None)
    return list(settings.values())


def _setting(path: str, node: XmlNode) -> ImageSetting | None:
    """Return what an element of a capabilities document allows; None when it says nothing."""
    default = node.value or None
    options = node.options("")
    if options:
        if {option.lower() for option in options} == {"true", "false"}:
            return ImageSetting(path, ImageSettingType.SWITCH, value=default)
        return ImageSetting(path, ImageSettingType.SELECT, options=options, value=default)
    try:
        low, high = float(node.attrs["min"]), float(node.attrs["max"])
    except (KeyError, ValueError):
        return None
    return ImageSetting(path, ImageSettingType.NUMBER, min_value=low, max_value=high, value=default)


def _link(settings: dict[str, ImageSetting], current: dict[str, str] | None) -> None:
    """Make one setting of a choice with an off option and the switch beside it, as the web page does."""
    choices: dict[str, ImageSetting] = {}
    for path, setting in settings.items():
        parent = path.rpartition("/")[0]
        off = any(map(is_off, setting.options)) or path.lower() in _MODES_REQUIRED_WHEN_ON
        if parent and setting.type is ImageSettingType.SELECT and off:
            choices.setdefault(parent, setting)
    for path, switch in list(settings.items()):
        parent, _, leaf = path.rpartition("/")
        choice = choices.get(parent)
        if choice is None or switch.type is not ImageSettingType.SWITCH or leaf.lower() != "enabled":
            continue
        choice.off_value = next(filter(is_off, choice.options), None)
        if choice.off_value is None:
            choice.off_value = ADDED_OFF_VALUE
            choice.options.insert(0, ADDED_OFF_VALUE)
        choice.linked_enabled_path = path
        if current is not None and current.get(path, "").lower() != "true":
            choice.value = choice.off_value
        del settings[path]


def parse_image_channels(xml: str | bytes) -> list[ImageChannelInfo]:
    """Return the channels of a list, or of one channel's document; one without a number is left out."""
    root = document(xml)
    channels: dict[int, ImageChannelInfo] = {}
    for node in [root] if root.name == "ImageChannel" else root.walk("ImageChannel"):
        try:
            number = int(node.text("id") or "")
        except ValueError:
            continue
        enabled = node.first("enabled")
        port = node.text("inputPort") or node.text("videoInputID") or ""
        channels.setdefault(
            number,
            ImageChannelInfo(
                number,
                is_true(enabled) if enabled is not None and enabled.value else None,
                int(port) if port.isdigit() else None,
            ),
        )
    return list(channels.values())


def parse_response_status(content: bytes, http_status: int) -> ImageWriteResult:
    """Return how a device took a write, from its ``ResponseStatus``."""
    if http_status == HTTPStatus.OK and not content.strip():
        return ImageWriteResult(success=True, status_code=http_status, sub_status="ok")
    try:
        answer = document(content)
    except ParseError:
        return ImageWriteResult(success=False, status_code=http_status, sub_status="invalidResponse")
    done = answer.text("statusString") == "OK" or answer.text("statusCode") in _APPLIED_STATUS_CODES
    success = http_status == HTTPStatus.OK and done
    sub_status = answer.text("subStatusCode") or ("ok" if success else NO_SUB_STATUS)
    return ImageWriteResult(success, http_status, sub_status)


def conflict_resolution(sub_status: str, path: str) -> dict[str, str] | None:
    """Return what to switch off for the change of ``path`` a device refused; None when nothing would do."""
    features = blockers(sub_status, path)
    return {FEATURES[each].path: FEATURES[each].off for each in features} if features else None


def apply_image_changes(xml: str, changes: dict[str, str]) -> tuple[str, list[str]]:
    """Return a document with values changed, the rest as it was, and the paths it has no value at."""
    root, edited = document(xml), RawDocument(xml)
    missing = []
    for path, value in changes.items():
        node = root.first(path)
        if node is None or len(node.element):
            missing.append(path)
        elif (node.element.text or "") != value:
            edited.set(path, value)
    return edited.text, missing


def apply_enable_and_mode(xml: str, enabled_path: str, mode_path: str, mode_value: str) -> str | None:
    """Return a document with a switch on and its mode set, added after the switch when it is left out.

    None for a document without the switch.
    """
    edited = RawDocument(xml)
    if document(xml).first(enabled_path) is None:
        return None
    edited.set(enabled_path, "true")
    if not edited.set(mode_path, mode_value):
        edited.insert_after(enabled_path, mode_path.rpartition("/")[2], mode_value)
    return edited.text
