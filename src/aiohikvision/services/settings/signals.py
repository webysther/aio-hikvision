# Copyright (c) 2026 yannik2480, MIT License
"""Strobe light and audible alarm of cameras with a deterrence light and speaker.

Both are JSON resources. The strobe light is per channel and also answered by recorders for
their channels; the audible alarm is a camera setting and needs a direct connection, and the
camera plays its sound on request. The capability documents give ranges, the strobe frequencies
and the list of built-in sounds.
"""

from __future__ import annotations

from typing import Any

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.parsers.ids import seg
from aiohikvision.services.write import patch_json_and_verify

STROBE_PATH = "/ISAPI/Event/triggers/notifications/channels/{ch}/whiteLightAlarm"
SIREN_PATH = "/ISAPI/Event/triggers/notifications/AudioAlarm"
JSON = "?format=json"

STROBE: tuple[SettingSpec, ...] = (
    SettingSpec(
        "strobe_duration",
        SettingKind.NUMBER,
        "WhiteLightAlarm",
        "",
        ("durationTime",),
        enabled_default=True,
        seconds=True,
        source="strobe",
    ),
    SettingSpec(
        "strobe_frequency",
        SettingKind.SELECT,
        "WhiteLightAlarm",
        "",
        ("frequency",),
        enabled_default=True,
        source="strobe",
    ),
)
SIREN: tuple[SettingSpec, ...] = (
    # Newer firmware keeps the built-in sound in alertAudioID, older in audioID.
    SettingSpec(
        "siren_sound",
        SettingKind.SELECT,
        "AudioAlarm",
        "",
        ("alertAudioID", "audioID"),
        enabled_default=True,
        source="siren",
    ),
    SettingSpec(
        "siren_volume",
        SettingKind.NUMBER,
        "AudioAlarm",
        "",
        ("audioVolume",),
        enabled_default=True,
        source="siren",
    ),
    SettingSpec("siren_repeats", SettingKind.NUMBER, "AudioAlarm", "", ("alarmTimes",), source="siren"),
)


def _range(node: Any) -> tuple[int, int] | None:
    """The ``@min`` and ``@max`` of a capability entry; None when it has none, or they make no range."""
    if not isinstance(node, dict):
        return None
    try:
        low, high = int(node["@min"]), int(node["@max"])
    except (KeyError, TypeError, ValueError):
        return None
    return (low, high) if high > low else None


def _options(node: Any) -> tuple[str, ...]:
    """The options of a capability entry's comma-separated ``@opt``."""
    raw = node.get("@opt", "") if isinstance(node, dict) else ""
    return tuple(part.strip() for part in str(raw).split(",") if part.strip())


def parse_strobe_capabilities(document: Any) -> dict[str, SettingCapability]:
    """The strobe settings a ``WhiteLightAlarmCap`` document offers: its duration and frequency.

    A duration needs a range, a frequency two options at least.
    """
    caps = document.get("WhiteLightAlarmCap") if isinstance(document, dict) else None
    if not isinstance(caps, dict):
        return {}
    found: dict[str, SettingCapability] = {}
    if span := _range(caps.get("durationTime")):
        found["strobe_duration"] = SettingCapability("strobe_duration", minimum=span[0], maximum=span[1])
    if len(options := _options(caps.get("frequency"))) > 1:
        found["strobe_frequency"] = SettingCapability("strobe_frequency", options=options)
    return found


def parse_siren_capabilities(document: Any) -> dict[str, SettingCapability]:
    """The siren settings an ``AudioAlarmCap`` document offers: its sound, volume and repeats.

    The sounds are the built-in ones it lists (the newer ``AlertAudioTypeListCap`` first, else
    ``audioTypeListCap``), by id, with their descriptions as labels; they are offered only when
    there are two at least and no two share a description.
    """
    caps = document.get("AudioAlarmCap") if isinstance(document, dict) else None
    if not isinstance(caps, dict):
        return {}
    found: dict[str, SettingCapability] = {}
    sounds: list[tuple[str, str]] = []
    for list_key, id_key, text_key in (
        ("AlertAudioTypeListCap", "alertAudioID", "alertAudioDescription"),
        ("audioTypeListCap", "audioID", "audioDescription"),
    ):
        for item in caps.get(list_key) or []:
            if isinstance(item, dict) and item.get(id_key) is not None:
                label = str(item.get(text_key) or item[id_key])
                sounds.append((str(item[id_key]), label))
        if sounds:
            break
    labels = [label for _, label in sounds]
    if len(sounds) > 1 and len(set(labels)) == len(labels):
        found["siren_sound"] = SettingCapability(
            "siren_sound",
            options=tuple(sound_id for sound_id, _ in sounds),
            labels=tuple(labels),
        )
    for key, field in (("siren_volume", "audioVolume"), ("siren_repeats", "alarmTimes")):
        if span := _range(caps.get(field)):
            found[key] = SettingCapability(key, minimum=span[0], maximum=span[1])
    return found


def parse_values(
    document: Any, root: str, settings: tuple[SettingSpec, ...], keys: set[str] | None
) -> dict[str, SettingValue]:
    """The values of ``settings`` under ``root`` in a JSON document, of ``keys`` (None: every one).

    The first of a setting's elements the document has is used.
    """
    body = document.get(root) if isinstance(document, dict) else None
    if not isinstance(body, dict):
        return {}
    values: dict[str, SettingValue] = {}
    for setting in settings:
        if keys is not None and setting.key not in keys:
            continue
        for field in setting.fields:
            if body.get(field) is not None:
                values[setting.key] = SettingValue(field, str(body[field]))
                break
    return values


def _caps_path(path: str) -> str:
    """The path of a resource's capabilities, as JSON."""
    return f"{path}/capabilities{JSON}"


async def read_strobe_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Read the strobe settings a channel offers (``.../channels/<ch>/whiteLightAlarm/capabilities``).

    Empty when the device does not serve the resource.
    """
    document = await link.read_json(_caps_path(STROBE_PATH.format(ch=seg(channel_id))), optional=True)
    return parse_strobe_capabilities(document)


async def read_siren_capabilities(link: IsapiLink, channel_id: str) -> dict[str, SettingCapability]:
    """Read the siren settings the camera offers (``.../AudioAlarm/capabilities``); the channel is ignored.

    Empty when the device does not serve the resource.
    """
    return parse_siren_capabilities(await link.read_json(_caps_path(SIREN_PATH), optional=True))


async def read_strobe_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Read the strobe settings of a channel now, of ``keys`` (None: every one).

    None when the device does not serve the channel's ``whiteLightAlarm``.
    """
    document = await link.read_json(STROBE_PATH.format(ch=seg(channel_id)) + JSON, optional=True)
    return parse_values(document, "WhiteLightAlarm", STROBE, keys) if document else None


async def read_siren_values(
    link: IsapiLink, channel_id: str, keys: set[str] | None = None
) -> dict[str, SettingValue] | None:
    """Read the siren settings now, of ``keys`` (None: every one); the channel is ignored.

    None when the device does not serve ``AudioAlarm``.
    """
    document = await link.read_json(SIREN_PATH + JSON, optional=True)
    return parse_values(document, "AudioAlarm", SIREN, keys) if document else None


def _typed(key: str, value: str) -> Any:
    """A value as the JSON wants it: the strobe frequency is a text, the other settings numbers."""
    return value if key == "strobe_frequency" else int(value)


async def write_strobe(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one strobe setting of a channel and read it back (``VerifyMismatch`` when it did not stick)."""
    await patch_json_and_verify(
        link,
        STROBE_PATH.format(ch=seg(channel_id)) + JSON,
        "WhiteLightAlarm",
        {field: _typed(key, value)},
    )


async def trigger_siren(link: IsapiLink) -> None:
    """Play the siren sound the camera is set to once (``PUT .../AudioAlarm/<id>/test``).

    The id is the one the siren sound setting shows, so the sound played is the one listed
    there. The camera has no request that stops a sound, so a siren that stays on is one
    that keeps being triggered.
    """
    document = await link.read_json(SIREN_PATH + JSON)
    sound = parse_values(document, "AudioAlarm", SIREN, {"siren_sound"}).get("siren_sound")
    if sound is None:
        raise Unsupported(f"{SIREN_PATH} has no siren sound")
    await link.call(
        "PUT",
        f"{SIREN_PATH}/{seg(sound.value)}/test{JSON}",
        body="{}",
        content_type="application/json",
    )


async def write_siren(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> None:
    """Change one siren setting and read it back (``VerifyMismatch`` when it did not stick).

    A sound is written to whichever of ``alertAudioID`` and ``audioID`` the firmware has. The
    channel is ignored.
    """
    fields = ("alertAudioID", "audioID") if key == "siren_sound" else (field,)
    await patch_json_and_verify(
        link,
        SIREN_PATH + JSON,
        "AudioAlarm",
        {f: _typed(key, value) for f in fields},
        skip_missing=True,
    )
