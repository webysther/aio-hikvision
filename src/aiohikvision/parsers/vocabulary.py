"""Canonical event kinds and the spellings devices use for them."""

from __future__ import annotations

from enum import StrEnum


class Kind(StrEnum):
    """Canonical event kinds."""

    MOTION = "motion"
    TAMPER = "tamper"
    """The view covered (``tamperdetection``, ``shelteralarm``)."""
    VIDEO_LOSS = "video_loss"
    """A video input without a signal."""
    SCENE_CHANGE = "scene_change"
    """The camera moved or its view changed."""
    INTRUSION = "intrusion"
    """Something inside a region (``fielddetection``)."""
    LINE_CROSSING = "line_crossing"
    REGION_ENTRANCE = "region_entrance"
    REGION_EXITING = "region_exiting"
    PIR = "pir"
    """The passive infrared sensor of a wireless-alarm camera."""
    IO = "io"
    """An alarm input."""
    STORAGE = "storage"
    """A disk full or failing (``diskfull``, ``hderror``…)."""
    NETWORK = "network"
    """The network cable unplugged or an address conflict (``nicbroken``, ``ipconflict``)."""
    ILLEGAL_ACCESS = "illegal_access"
    """Failed logins (``illaccess``)."""
    FACE = "face"
    """A face detected or captured."""
    ANPR = "anpr"
    """A licence plate read, or a vehicle detected."""
    AUDIO_EXCEPTION = "audio_exception"
    """A sound out of the ordinary: a sudden change of loudness, a lost audio input."""
    THERMOMETRY = "thermometry"
    """A temperature alarm of a thermal camera."""
    DEFOCUS = "defocus"
    """The picture out of focus."""
    DOORBELL = "doorbell"
    """A call button pressed (``doorbell``, ``ring``…)."""
    VIDEO_MISMATCH = "video_mismatch"
    """A video input whose standard (PAL or NTSC) differs from the device's."""
    BAD_VIDEO = "bad_video"
    """A video signal the device cannot use."""
    ATTENDED_BAGGAGE = "attended_baggage"
    """An object taken from a region (``attendedBaggage``)."""
    UNATTENDED_BAGGAGE = "unattended_baggage"
    """An object left behind in a region (``unattendedBaggage``)."""
    RECORDING_FAILURE = "recording_failure"
    """A recording that could not be written."""
    OTHER = "other"
    """A type this library does not know, or none given."""


_SPELLINGS: dict[Kind, tuple[str, ...]] = {
    Kind.MOTION: ("vmd", "motiondetection", "motion", "vmdhumanvehicle"),
    Kind.TAMPER: ("tamperdetection", "shelteralarm", "tamper"),
    Kind.VIDEO_LOSS: ("videoloss",),
    Kind.SCENE_CHANGE: ("scenechangedetection", "scenechange"),
    Kind.INTRUSION: ("fielddetection", "intrusion"),
    Kind.LINE_CROSSING: ("linedetection", "linecrossing"),
    Kind.REGION_ENTRANCE: ("regionentrance",),
    Kind.REGION_EXITING: ("regionexiting",),
    Kind.PIR: ("pir", "pira"),
    Kind.IO: ("io", "alarminput"),
    Kind.STORAGE: (
        "diskfull",
        "diskerror",
        "storagedetection",
        "hdfull",
        "hderror",
        # A disk's faults, by name
        "hdbadblock",
        "severehdfailure",
        "diskunformat",
        "highhdtemperature",
        "lowhdtemperature",
        "hdimpact",
    ),
    Kind.NETWORK: ("nicbroken", "ipconflict"),
    Kind.ILLEGAL_ACCESS: ("illaccess", "illegalaccess"),
    Kind.FACE: ("facedetection", "facesnap", "facecapture", "facecontrast"),
    Kind.ANPR: ("anpr", "vehicledetection"),
    Kind.AUDIO_EXCEPTION: ("audioexception", "audiodetection"),
    Kind.THERMOMETRY: ("thermometry", "temperaturedetection"),
    Kind.DEFOCUS: ("defocus", "defocusdetection"),
    Kind.DOORBELL: ("doorbell", "ring", "ringcall", "bell"),
    Kind.VIDEO_MISMATCH: ("videomismatch",),
    Kind.BAD_VIDEO: ("badvideo",),
    Kind.ATTENDED_BAGGAGE: ("attendedbaggage",),
    Kind.UNATTENDED_BAGGAGE: ("unattendedbaggage",),
    Kind.RECORDING_FAILURE: ("recordingfailure",),
}

_LOOKUP: dict[str, Kind] = {
    spelling: kind for kind, spellings in _SPELLINGS.items() for spelling in spellings
}

# Kinds that belong to a video channel and can be switched on/off.
SWITCHABLE: tuple[Kind, ...] = (
    Kind.MOTION,
    Kind.TAMPER,
    Kind.INTRUSION,
    Kind.LINE_CROSSING,
    Kind.REGION_ENTRANCE,
    Kind.REGION_EXITING,
    Kind.SCENE_CHANGE,
    Kind.VIDEO_LOSS,
)

# Kinds that produce event entities (each trigger matters, not just on/off).
SMART: frozenset[Kind] = frozenset(
    {
        Kind.MOTION,
        Kind.INTRUSION,
        Kind.LINE_CROSSING,
        Kind.REGION_ENTRANCE,
        Kind.REGION_EXITING,
        Kind.FACE,
        Kind.ANPR,
    }
)

# Kinds that concern the device as a whole rather than one channel.
DEVICE_WIDE: frozenset[Kind] = frozenset({Kind.STORAGE, Kind.NETWORK, Kind.ILLEGAL_ACCESS, Kind.DOORBELL})


def canonical(raw: str | None) -> Kind:
    """Map a device spelling to its canonical kind (case-insensitive)."""
    if not raw:
        return Kind.OTHER
    return _LOOKUP.get(raw.strip().lower(), Kind.OTHER)


def kinds_of(raw_names: list[str] | set[str]) -> set[Kind]:
    """Canonical kinds for a list of device spellings, dropping unknown ones."""
    return {canonical(name) for name in raw_names} - {Kind.OTHER}
