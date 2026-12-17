# Copyright (c) 2026 yannik2480, MIT License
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
    WIRELESS_SENSOR = "wireless_sensor"
    """A wireless alarm sensor paired with a wireless-alarm camera (``WLSensor``)."""
    CALL_FOR_HELP = "call_for_help"
    """Someone calling for help through a wireless-alarm camera (``callhelp``)."""
    IO = "io"
    """An alarm input, wired or set off in software (``softIO``)."""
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
    LOITERING = "loitering"
    """Someone staying around in a region."""
    GATHERING = "gathering"
    """People gathered in a region (``group``)."""
    FAST_MOVING = "fast_moving"
    """Something moving fast (``rapidMove``)."""
    RUNNING = "running"
    """Someone running."""
    PARKING = "parking"
    """A vehicle parked in a region."""
    ABSENCE = "absence"
    """Nobody at a post that must be kept (``leavePosition``)."""
    OVERSTAY = "overstay"
    """Someone in a region for too long (``retention``)."""
    PEOPLE_NUMBER = "people_number"
    """The number of people in a region out of what is allowed (``peopleNumChange``)."""
    PEOPLE_COUNTING = "people_counting"
    """People counted as they pass, or in the picture."""
    CROWD_DENSITY = "crowd_density"
    """How crowded a region is (``personDensityDetection``)."""
    QUEUE = "queue"
    """A queue too long, or too slow."""
    VIOLENT_MOTION = "violent_motion"
    """People fighting, or moving violently."""
    FALL = "fall"
    """Someone fallen (``failDown``)."""
    PERSON = "person"
    """A person detected (``peopleDetection``, ``humanRecognition``)."""
    MIXED_TARGET = "mixed_target"
    """People, faces and vehicles captured together (``mixedTargetDetection``)."""
    STRANGER = "stranger"
    """A face that is in no library (``whiteFaceContrast``)."""
    FREQUENT_PERSON = "frequent_person"
    """Someone seen often (``HFPD``)."""
    RARE_PERSON = "rare_person"
    """Someone seen rarely (``LFPD``)."""
    NO_MASK = "no_mask"
    """Someone without a face mask."""
    HARD_HAT = "hard_hat"
    """Someone without a hard hat (``safetyHelmetDetection``)."""
    PHONE_USE = "phone_use"
    """Someone using a phone (``playCellphone``)."""
    REVERSE_ENTRY = "reverse_entry"
    """Someone going in by the way out (``reverseEntrance``)."""
    FIRE = "fire"
    """A fire, or a fire with smoke."""
    SMOKE = "smoke"
    """Smoke alone."""
    FIRE_LANE = "fire_lane"
    """The way of the fire engines blocked (``fireEscapeDetection``)."""
    SHIP = "ship"
    """A ship passing."""
    VIBRATION = "vibration"
    """The device shaken."""
    TRAFFIC_INCIDENT = "traffic_incident"
    """Something wrong on a road: a jam, an accident, an obstacle, a pedestrian (``AID``)."""
    TRAFFIC_VIOLATION = "traffic_violation"
    """A traffic rule broken: illegal parking, a wrong lane (``TFS``)."""
    HIGH_TEMPERATURE = "high_temperature"
    """The device too hot (``highTempAlarm``, ``overheat``)."""
    POWER = "power"
    """The power supply faulty: the mains voltage, or the power over Ethernet (``poe``)."""
    BATTERY = "battery"
    """The state of the battery (``batteryStatus``)."""
    CERTIFICATE = "certificate"
    """A certificate expired, or about to (``certificateRevocation``)."""
    DATA_USAGE = "data_usage"
    """The data plan of the device close to its limit (``dataPrealarm``)."""
    THROWN_OBJECT = "thrown_object"
    """Something thrown or falling from a building (``objectsThrownDetection``)."""
    EBIKE_IN_ELEVATOR = "ebike_in_elevator"
    """An electric bike taken into a lift (``ebikeEnterElevator``)."""
    VIDEO_QUALITY = "video_quality"
    """A fault the camera's diagnosis of its own picture found: its brightness (``luma``) or
    colours (``chroma``), snow, streaks, a frozen picture, the signal lost (``sigLose``), a blurred
    one (``clarity``), shaking (``jitter``), the view blocked, noise, ghosting, purple fringes, the
    IR-cut filter (``ICR``), a protective film left on the lens…"""
    OTHER = "other"
    """A type this library does not know, or none given."""


# The spellings of each kind, in lower case. What an access controller reports stays ``other`` on
# purpose: the access log names it (``AccessKind``). So do the data sent at intervals (heat maps,
# traffic statistics, ``temperatureIntervalMeasurement``) and the alarms of vehicle recorders and
# docking stations; and what recorders list without saying what it is: ``channelOccupy``,
# ``ChannelPassingEvent``, ``ROI`` (a part of the picture encoded better, no event), ``Unkown`` (sic:
# the face recognition of an iDS-7616NXI-I2/X(C), hikvision_next #143, and no more than that).
_SPELLINGS: dict[Kind, tuple[str, ...]] = {
    Kind.MOTION: ("vmd", "motiondetection", "motion", "vmdhumanvehicle"),
    Kind.TAMPER: ("tamperdetection", "shelteralarm", "tamper", "hide"),
    Kind.VIDEO_LOSS: ("videoloss",),
    Kind.SCENE_CHANGE: ("scenechangedetection", "scenechange"),
    Kind.INTRUSION: ("fielddetection", "intrusion", "fielddetect", "fileddetect", "radarfielddetection"),
    Kind.LINE_CROSSING: ("linedetection", "linecrossing", "linedetect", "radarlinedetection"),
    Kind.REGION_ENTRANCE: ("regionentrance",),
    Kind.REGION_EXITING: ("regionexiting",),
    Kind.PIR: ("pir", "pira"),
    Kind.WIRELESS_SENSOR: ("wlsensor",),
    Kind.CALL_FOR_HELP: ("callhelp",),
    Kind.IO: ("io", "alarminput", "alarmin", "softio"),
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
        "raidfailure",
    ),
    Kind.NETWORK: ("nicbroken", "ipconflict"),
    Kind.ILLEGAL_ACCESS: ("illaccess", "illegalaccess"),
    Kind.FACE: (
        "facedetection",
        "facesnap",
        "facecapture",
        "facecontrast",
        "alarmresult",
        "blacklistfacecontrast",
        # A face found in a library, or not
        "facecontrastsuccess",
        "facecontrastfailure",
    ),
    Kind.ANPR: ("anpr", "vehicledetection", "vehiclematchresult", "vehiclercogresult", "hvtvehicledetection"),
    Kind.AUDIO_EXCEPTION: ("audioexception", "audiodetection", "audioloss", "audioabnormal"),
    Kind.THERMOMETRY: ("thermometry", "temperaturedetection", "temperature", "tma", "tmpa", "tda"),
    Kind.DEFOCUS: ("defocus", "defocusdetection"),
    Kind.DOORBELL: ("doorbell", "ring", "bell", "ringcall"),
    Kind.VIDEO_MISMATCH: ("videomismatch", "palmismatch"),
    Kind.BAD_VIDEO: ("badvideo", "videoexception"),
    Kind.ATTENDED_BAGGAGE: ("attendedbaggage",),
    Kind.UNATTENDED_BAGGAGE: ("unattendedbaggage",),
    Kind.RECORDING_FAILURE: ("recordingfailure", "recordexception"),
    Kind.LOITERING: ("loitering",),
    Kind.GATHERING: ("group", "groupdetection"),
    Kind.FAST_MOVING: ("rapidmove",),
    Kind.RUNNING: ("running",),
    Kind.PARKING: ("parking",),
    Kind.ABSENCE: ("leaveposition",),
    Kind.OVERSTAY: ("retention",),
    Kind.PEOPLE_NUMBER: ("peoplenumchange",),
    Kind.PEOPLE_COUNTING: ("peoplecounting", "framespeoplecounting", "counting"),
    Kind.CROWD_DENSITY: ("persondensitydetection",),
    Kind.QUEUE: (
        "personqueuetime",
        "personqueuecounting",
        "personqueuedetection",
        "personqueuedetecton",
        "personqueuerealtime",
    ),
    Kind.VIOLENT_MOTION: ("violentmotion", "fighting"),
    Kind.FALL: ("faildown", "falldown"),
    Kind.PERSON: ("peopledetection", "humanrecognition", "targetcapture"),
    Kind.MIXED_TARGET: ("mixedtargetdetection",),
    Kind.STRANGER: ("whitefacecontrast", "whitelistfacecontrast"),
    Kind.FREQUENT_PERSON: ("hfpd",),
    Kind.RARE_PERSON: ("lfpd",),
    Kind.NO_MASK: ("nomaskdetection",),
    Kind.HARD_HAT: ("safetyhelmetdetection", "safetyhelmet"),
    Kind.PHONE_USE: ("playcellphone",),
    Kind.REVERSE_ENTRY: ("reverseentrance",),
    Kind.FIRE: ("firedetection", "smokeandfiredetection"),
    Kind.SMOKE: ("smokedetection",),
    Kind.FIRE_LANE: ("fireescapedetection",),
    Kind.SHIP: ("shipsdetection", "shipsflowdetection"),
    Kind.VIBRATION: ("vibrationdetection",),
    Kind.TRAFFIC_INCIDENT: (
        "aid",
        "congestion",
        "trafficjam",
        "trafficaccident",
        "roadblock",
        "construction",
        "pedestrian",
        "abandonedobject",
        "fogdetection",
    ),
    Kind.TRAFFIC_VIOLATION: ("tfs", "illegalparking", "parallelparking"),
    Kind.HIGH_TEMPERATURE: ("hightempalarm", "overheat"),
    Kind.POWER: ("voltageinstable", "poe", "poepowerexception"),
    Kind.BATTERY: ("batterystatus",),
    Kind.CERTIFICATE: ("certificaterevocation",),
    Kind.DATA_USAGE: ("dataprealarm",),
    Kind.THROWN_OBJECT: ("objectsthrowndetection",),
    Kind.EBIKE_IN_ELEVATOR: ("ebikeenterelevator",),
    Kind.VIDEO_QUALITY: (
        "luma",
        "chroma",
        "snow",
        "streak",
        "freeze",
        "siglose",
        "clarity",
        "jitter",
        "block",
        "flowers",
        "noise",
        "ghost",
        "purple",
        "icr",
        "protectivefilm",
    ),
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
DEVICE_WIDE: frozenset[Kind] = frozenset(
    {
        Kind.STORAGE,
        Kind.NETWORK,
        Kind.ILLEGAL_ACCESS,
        Kind.DOORBELL,
        Kind.HIGH_TEMPERATURE,
        Kind.POWER,
        Kind.BATTERY,
        Kind.CERTIFICATE,
        Kind.DATA_USAGE,
    }
)


def canonical(raw: str | None) -> Kind:
    """Map a device spelling to its canonical kind (case-insensitive)."""
    if not raw:
        return Kind.OTHER
    return _LOOKUP.get(raw.strip().lower(), Kind.OTHER)


def kinds_of(raw_names: list[str] | set[str]) -> set[Kind]:
    """Canonical kinds for a list of device spellings, dropping unknown ones."""
    return {canonical(name) for name in raw_names} - {Kind.OTHER}
