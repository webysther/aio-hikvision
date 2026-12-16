# Copyright (c) 2026 yannik2480, MIT License
"""All adjustable settings behind one interface.

``SOURCES`` are the settings of the channels of cameras and recorders (image, strobe, siren,
speaker, park action): their users walk them for every channel. ``DOOR_STATION_SOURCES`` are
those of a door station alone (its volumes, how long each door stays open, its voice prompt,
its touch screen, how long its calls last and ring, its motion detection, its call buttons and their backlight,
what its camera writes over its picture, the video and sound of its streams), read by
``DoorStation``: kept apart so that
walking ``SOURCES`` asks a camera nothing new.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.models.settings import SettingCapability, SettingKind, SettingSpec, SettingValue
from aiohikvision.services._untried import say_untried
from aiohikvision.services.settings import (
    access,
    audio,
    backlight,
    buttons,
    calls,
    doors,
    eptz,
    image,
    motion,
    overlays,
    park,
    priority,
    readers,
    scenes,
    screen,
    signals,
    speaker,
    streams,
)


@dataclass(frozen=True, slots=True)
class Source:
    """A family of settings served by the same ISAPI resources, and how to read and write them.

    Each module of this package is one source; ``SOURCES``, ``DOOR_STATION_SOURCES`` and
    ``PICTURE_SOURCES`` name them, and a setting's ``SettingSpec.source`` says which one serves it. The channel each
    function takes is a camera, a door, a call button, a stream or nothing, as the source says.
    """

    settings: tuple[SettingSpec, ...]
    """The settings the source may offer; which of them a device has, its capabilities tell."""
    # Camera settings that a recorder does not pass through: only read over a direct
    # connection (or from a camera configured on its own).
    direct_only: bool
    """Whether the settings are read only over a direct connection to the camera, never
    through a recorder."""
    read_capabilities: Callable[[IsapiLink, str], Awaitable[dict[str, SettingCapability]]]
    """Read what a channel supports: its settings by key, with their options or range; empty
    when it has none."""
    read_values: Callable[[IsapiLink, str, set[str] | None], Awaitable[dict[str, SettingValue] | None]]
    """Read the values of a channel's settings now, of the keys given (None: every one); None
    when the device does not answer the resource."""
    write: Callable[[IsapiLink, str, str, str, str], Awaitable[tuple[str, ...] | None]]
    """Write one value (channel, key, element, value as the device writes it) and read it back:
    ``VerifyMismatch`` when the device does not keep it. A source whose settings exclude each
    other (the image's) returns the keys of the others the write changed with it."""


SOURCES: dict[str, Source] = {
    "image": Source(image.SETTINGS, False, image.read_capabilities, image.read_values, image.write),
    "strobe": Source(
        signals.STROBE,
        False,
        signals.read_strobe_capabilities,
        signals.read_strobe_values,
        signals.write_strobe,
    ),
    "siren": Source(
        signals.SIREN,
        True,
        signals.read_siren_capabilities,
        signals.read_siren_values,
        signals.write_siren,
    ),
    "speaker": Source(speaker.SETTINGS, True, speaker.read_capabilities, speaker.read_values, speaker.write),
    "park": Source(park.SETTINGS, False, park.read_capabilities, park.read_values, park.write),
}
DOOR_STATION_SOURCES: dict[str, Source] = {
    "audio": Source(audio.SETTINGS, True, audio.read_capabilities, audio.read_values, audio.write),
    # The channel of a door's settings is the door's number.
    "door": Source(doors.SETTINGS, True, doors.read_capabilities, doors.read_values, doors.write),
    # Access settings belong to the device: their channel is ignored.
    "access": Source(access.SETTINGS, True, access.read_capabilities, access.read_values, access.write),
    # The channel of a touch screen's settings is the number of its sub module.
    "screen": Source(screen.SETTINGS, True, screen.read_capabilities, screen.read_values, screen.write),
    # How long its calls last belongs to the device: their channel is ignored.
    "calls": Source(calls.SETTINGS, True, calls.read_capabilities, calls.read_values, calls.write),
    # How long it rings its VoIP line (a SIP call) belongs to the device too.
    "priority": Source(
        priority.SETTINGS, True, priority.read_capabilities, priority.read_values, priority.write
    ),
    # The motion detection of its camera: kept out of SOURCES, whose users switch motion
    # through Detections. The channel is the camera's.
    "motion": Source(motion.SETTINGS, True, motion.read_capabilities, motion.read_values, motion.write),
    # The number each call button calls: the channel is the button's id.
    "button": Source(buttons.SETTINGS, True, buttons.read_capabilities, buttons.read_values, buttons.write),
    # When its buttons light up belongs to the device: the channel is ignored.
    "backlight": Source(
        backlight.SETTINGS, True, backlight.read_capabilities, backlight.read_values, backlight.write
    ),
    # Whether its camera writes the date and its name over its picture: the channel is the camera's.
    "overlays": Source(
        overlays.SETTINGS, True, overlays.read_capabilities, overlays.read_values, overlays.write
    ),
    # The video and sound of a stream (codec, resolution, frame rate, bitrate, I-frame
    # interval): the channel is the stream's id.
    "stream": Source(streams.SETTINGS, True, streams.read_capabilities, streams.read_values, streams.write),
    # How its card reader reads: the channel is the reader's number.
    "reader": Source(readers.SETTINGS, True, readers.read_capabilities, readers.read_values, readers.write),
}
PICTURE_SOURCES: dict[str, Source] = {
    # Asked of each camera: no capability says it has them.
    "scenes": Source(scenes.SETTINGS, True, scenes.read_capabilities, scenes.read_values, scenes.write),
    "eptz": Source(eptz.SETTINGS, True, eptz.read_capabilities, eptz.read_values, eptz.write),
}
"""More settings of a camera's picture, each a resource of its own the image document leaves out."""
_ALL_SOURCES = {**SOURCES, **DOOR_STATION_SOURCES, **PICTURE_SOURCES}
BY_KEY: dict[str, SettingSpec] = {
    setting.key: setting for source in _ALL_SOURCES.values() for setting in source.settings
}


def source_of(name: str) -> Source:
    """A source by its name, among those of channels and those of door stations."""
    return _ALL_SOURCES[name]


async def write(link: IsapiLink, channel_id: str, key: str, field: str, value: str) -> tuple[str, ...]:
    """Write a setting's value through the source that serves its key, and read it back.

    ``field`` is the element the value goes to (one of its ``SettingSpec.fields``) and
    ``value`` is as the device writes it (``Setting.written``). A value the device does not
    keep raises ``VerifyMismatch``. Returns the keys of the other settings of the channel the
    write changed with it (an image feature switched off to make room); empty for most.
    """
    spec = BY_KEY[key]
    if not spec.tried:
        say_untried(f"The setting {key}")
    return await _ALL_SOURCES[spec.source].write(link, channel_id, key, field, value) or ()


@dataclass(frozen=True, slots=True)
class Setting:
    """A setting a device offers on a channel: which one, and its choices or range.

    ``key`` is one of ``BY_KEY``; the channel is a camera, or the number of a door. Values are
    typed: a switch is a ``bool``, a number an ``int``, a choice one of its options and a text
    a ``str`` (written without the spaces around it, its length within the range).
    """

    key: str
    """Which setting it is: a key of ``BY_KEY`` (``brightness``, ``door_open_duration``…)."""
    channel: str
    """Where it applies, as its source says: a camera's channel, a door's number, a call
    button's id, a stream's id or a sub module's number; ignored by the settings of the device."""
    capability: SettingCapability
    """What the device supports of it: its options, or its range."""

    @property
    def spec(self) -> SettingSpec:
        """How the setting is read and written: its kind, its source, its unit."""
        return BY_KEY[self.key]

    @property
    def ref(self) -> tuple[str, str]:
        """The setting and its channel, as its value is found among the values."""
        return (self.key, self.channel)

    def read(self, value: SettingValue) -> bool | int | str | None:
        """Return a value the device wrote, typed; None for a number it did not write as one."""
        kind = self.spec.kind
        if kind is SettingKind.SWITCH:
            return value.value.strip().lower() == "true"
        if kind is SettingKind.NUMBER:
            try:
                return int(value.value)
            except ValueError:
                return None
        return value.value

    def written(self, value: bool | int | str) -> str:  # the value of a switch
        """Return a value as the device writes it; raise ValueError for one it does not take."""
        kind, capability = self.spec.kind, self.capability
        if kind is SettingKind.SWITCH:
            if not isinstance(value, bool):
                msg = f"{self.key} is a switch: True or False, not {value!r}"
                raise ValueError(msg)
            return "true" if value else "false"
        if kind is SettingKind.NUMBER:
            if isinstance(value, bool) or not isinstance(value, int):
                msg = f"{self.key} is a number, not {value!r}"
                raise ValueError(msg)
            low, high = capability.minimum, capability.maximum
            if (low is not None and value < low) or (high is not None and value > high):
                msg = f"{self.key} goes from {low} to {high}, not {value}"
                raise ValueError(msg)
            return str(value)
        if kind is SettingKind.TEXT:
            if not isinstance(value, str):
                msg = f"{self.key} is a text, not {value!r}"
                raise ValueError(msg)
            # The device keeps a name without the spaces around it, and reads it back so
            text = value.strip()
            low, high = capability.minimum, capability.maximum
            if (low is not None and len(text) < low) or (high is not None and len(text) > high):
                msg = f"{self.key} is {low} to {high} characters long, not {len(text)}"
                raise ValueError(msg)
            return text
        if not isinstance(value, str) or (capability.options and value not in capability.options):
            msg = f"{self.key} is one of {', '.join(capability.options)}, not {value!r}"
            raise ValueError(msg)
        return value


class Settings:
    """The settings of a device: which it offers, their values now, and changing one."""

    def __init__(self, link: IsapiLink) -> None:
        """Read and write the settings through the link of the device."""
        self.link = link

    async def offered(self, channels: dict[str, tuple[str, ...]]) -> tuple[Setting, ...]:
        """Return the settings the device offers, by source, on the channels given for each.

        Read them once: they do not change while it runs.
        """
        found: list[Setting] = []
        for source, source_channels in channels.items():
            for channel in source_channels:
                capabilities = await source_of(source).read_capabilities(self.link, channel)
                found.extend(Setting(key, channel, capability) for key, capability in capabilities.items())
        return tuple(found)

    async def values(self, settings: tuple[Setting, ...]) -> dict[tuple[str, str], SettingValue]:
        """Return the values of these settings now, by ``Setting.ref``; one not answered is left out."""
        wanted: dict[tuple[str, str], set[str]] = {}
        for setting in settings:
            wanted.setdefault((setting.spec.source, setting.channel), set()).add(setting.key)
        values: dict[tuple[str, str], SettingValue] = {}
        for (source, channel), keys in wanted.items():
            read = await source_of(source).read_values(self.link, channel, keys)
            for key, value in (read or {}).items():
                values[(key, channel)] = value
        return values

    async def write(
        self, setting: Setting, value: bool | int | str, *, current: SettingValue | None = None
    ) -> tuple[str, ...]:
        """Change a setting and read it back; a value the device does not keep raises ``VerifyMismatch``.

        The value is typed (``Setting.written`` checks it before anything is sent). ``current``
        is its value as read, whose element is written (settings move between elements with the
        mode of the device); without it, the first element of the setting.

        Returns the keys of the other settings of its channel the change made with it, to read
        again: turning WDR on may switch HLC off (``hlc``), choosing a BLC area may switch BLC on
        (``blc``). Empty for most settings.
        """
        field = current.field if current is not None else setting.spec.fields[0]
        return await write(self.link, setting.channel, setting.key, field, setting.written(value))
