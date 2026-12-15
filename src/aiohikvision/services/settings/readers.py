"""The settings of a card reader (``AccessControl/CardReaderCfg``, JSON).

What a reader of a door station, a terminal or an access controller does: how long it waits
between two cards, how often it may fail before an alarm, how sure it must be of a fingerprint
or a face. The channel of these settings is the number of the reader, from 1.

Which of them a device has, and their options or range, come from its capabilities, never from
a constant. One document holds them all, with what the reader is
(:class:`~aiohikvision.models.readers.Reader`): a write sends it back with one value changed. A
time of 255 means without a limit on the devices that take it, beyond the range they give.

A DS-KD8003 (V3.7.3) answers the document of its reader although its access-control
capabilities say it has none (``isSupportCardReaderCfg`` false): the document is asked for, not
the flag.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.readers import (
    READER_CAPABILITIES_PATH,
    READER_PATH,
    READER_ROOT,
    as_written,
    bounds,
    choices,
    section,
)
from aiohikvision.services.write import patch_json_and_verify

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink


def _s(key: str, kind: SettingKind, field: str, *, shown: bool = False, seconds: bool = False) -> SettingSpec:
    """Return the :class:`SettingSpec` of one member of ``CardReaderCfg``."""
    return SettingSpec(
        key,
        kind,
        READER_ROOT,
        "",
        (field,),
        enabled_default=shown,
        seconds=seconds,
        source="reader",
        tried=False,
    )


SETTINGS: Final[tuple[SettingSpec, ...]] = (
    _s("reader_enabled", SettingKind.SWITCH, "enable", shown=True),
    _s("reader_tamper_detection", SettingKind.SWITCH, "enableTamperCheck"),
    # The alarm after too many failures in a row, and how many
    _s("reader_failed_attempts_alarm", SettingKind.SWITCH, "enableFailAlarm", shown=True),
    _s("reader_max_failed_attempts", SettingKind.NUMBER, "maxReadCardFailNum"),
    # Between two reads of anybody, and between two of the same person
    _s("reader_read_interval", SettingKind.NUMBER, "swipeInterval", seconds=True),
    _s("reader_person_interval", SettingKind.NUMBER, "independSwipeIntervals", seconds=True),
    _s("reader_keypad_timeout", SettingKind.NUMBER, "pressTimeout", seconds=True),
    _s("reader_offline_delay", SettingKind.NUMBER, "offlineCheckTime", seconds=True),
    _s("reader_buzzer_time", SettingKind.NUMBER, "buzzerTime", seconds=True),
    _s("reader_reverse_card_number", SettingKind.SWITCH, "enableReverseCardNo"),
    # 1 to 8: one false match in 10 to one in 100 million; 9 to 15: three in as many; 16 to 18: automatic
    _s("reader_fingerprint_level", SettingKind.SELECT, "fingerPrintCheckLevel"),
    # 1: on, 2: off, 3: several faces at once, to sign in and out
    _s("reader_face_recognition", SettingKind.SELECT, "faceRecogizeEnable"),
    _s("reader_face_environment", SettingKind.SELECT, "envirMode"),
    # How alike a face must be, from 0 to 100: among all, against one person's, behind a mask
    _s("reader_face_threshold", SettingKind.NUMBER, "faceMatchThresholdN"),
    _s("reader_face_threshold_one", SettingKind.NUMBER, "faceMatchThreshold1"),
    _s("reader_masked_face_threshold", SettingKind.NUMBER, "maskFaceMatchThresholdN"),
    _s("reader_face_timeout", SettingKind.NUMBER, "faceRecogizeTimeOut", seconds=True),
    _s("reader_face_interval", SettingKind.NUMBER, "faceRecogizeInterval", seconds=True),
    # Whether the face is a living one, not a photograph
    _s("reader_liveness_detection", SettingKind.SWITCH, "livingBodyDetect"),
    _s("reader_liveness_level", SettingKind.SELECT, "liveDetLevelSet"),
)
BY_KEY: Final = {setting.key: setting for setting in SETTINGS}


def _capability(setting: SettingSpec, entry: object) -> SettingCapability | None:
    """Return what the capabilities say of a setting; None when that leaves nothing to change."""
    if setting.kind is SettingKind.NUMBER:
        limits = bounds(entry)
        return SettingCapability(setting.key, minimum=limits[0], maximum=limits[1]) if limits else None
    options = choices(entry)
    if setting.kind is SettingKind.SWITCH:
        return SettingCapability(setting.key) if {"true", "false"} <= set(options) else None
    return SettingCapability(setting.key, options=options) if len(options) > 1 else None


def parse_capabilities(document: object) -> dict[str, SettingCapability]:
    """Return the settings whose options or range the capabilities give."""
    body = section(document, READER_ROOT)
    return {
        setting.key: capability
        for setting in SETTINGS
        if (capability := _capability(setting, body.get(setting.fields[0]))) is not None
    }


def parse_values(document: object, keys: set[str] | None = None) -> dict[str, SettingValue]:
    """Return the settings of a reader now, of ``keys`` (None: every one)."""
    body = section(document, READER_ROOT)
    values: dict[str, SettingValue] = {}
    for setting in SETTINGS:
        value = body.get(setting.fields[0])
        if (keys is None or setting.key in keys) and isinstance(value, (bool, int, str)):
            values[setting.key] = SettingValue(setting.fields[0], str(as_written("", value)))
    return values


async def read_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Return the settings a reader offers; none when it does not answer its document.

    The capabilities are those of every reader: one that does not exist offers nothing.
    """
    document = await link.read_json(READER_PATH.format(reader=seg(channel_id)), optional=True)
    held = parse_values(document)
    if not held:
        return {}
    offered = parse_capabilities(await link.read_json(READER_CAPABILITIES_PATH, optional=True))
    return {key: capability for key, capability in offered.items() if key in held}


async def read_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Return the settings of a reader now, of ``keys`` (None: every one).

    None when the device does not answer the document of the reader.
    """
    document = await link.read_json(READER_PATH.format(reader=seg(channel_id)), optional=True)
    return parse_values(document, keys) if document is not None else None


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one setting of a reader and read it back, in the type the device keeps it in."""
    sent = value == "true" if BY_KEY[key].kind is SettingKind.SWITCH else value
    await change_json(link, READER_PATH.format(reader=seg(channel_id)), READER_ROOT, {field: sent})


async def change_json(link: IsapiLink, path: str, root: str, edits: dict[str, bool | int | str]) -> None:
    """Change members of a JSON document, each in the type the device keeps it in, and read it back.

    Only those are changed. ``Unsupported`` when the document or a member is missing, before
    anything is written; ``VerifyMismatch`` when the device keeps another value.
    """
    body = section(await link.read_json(path), root)
    await patch_json_and_verify(
        link, path, root, {name: as_written(body.get(name), value) for name, value in edits.items()}
    )
