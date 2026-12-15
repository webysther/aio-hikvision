"""Number plates: lists, what was read, the settings of the reading, and the barrier gate.

Nothing here puts a plate in an error message.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.feed import MultipartSplitter, boundary_of
from aiohikvision.isapi.wire.xmlview import XmlError, XmlNode, escape, parse
from aiohikvision.models.plates import (
    GateCommand,
    GateRules,
    ListedPlate,
    PaintColor,
    PlateAlert,
    PlateCapture,
    PlateList,
    PlatePicture,
    PlateRecognition,
    PlateRegion,
    TravelDirection,
    VehicleType,
)

if TYPE_CHECKING:
    from collections.abc import Mapping


LISTS: Final = "/ISAPI/Traffic/channels/{channel}/searchLPListAudit"
DEVICE_LISTS_FILE: Final = "/ISAPI/Traffic/plateList"
"""The lists of the whole device, as a spreadsheet."""
CHANNEL_LISTS_FILE: Final = "/ISAPI/Traffic/channels/{channel}/licensePlateAuditData"
"""The lists of a channel, as a spreadsheet."""
RECOGNITION: Final = "/ISAPI/Traffic/channels/{channel}/vehicleDetect"
REPEATS: Final = "/ISAPI/Traffic/channels/{channel}/licensePlate/filtration?format=json"
CAPTURE: Final = "/ISAPI/Traffic/MNPR/channels/{channel}"
ENTRANCE: Final = "/ISAPI/ITC/Entrance/capabilities"
ENTRANCE_RULES: Final = "/ISAPI/ITC/Entrance/entranceParam"
ENTRANCE_GATE: Final = "/ISAPI/ITC/Entrance/barrierGateCtrl"
"""The barrier gate of a camera, its number in the document."""
TERMINAL: Final = "/ISAPI/Parking/TME/capabilities"
TERMINAL_GATE: Final = "/ISAPI/Parking/channels/{gate}/barrierGate"
"""The barrier gate of a parking terminal, one per channel."""

PAGE: Final = 50
"""Entries asked for in one page: the page the library's other searches ask for."""
COUNTRY_NUMBER_MAX: Final = 255
"""The highest country ``countryIndex`` holds; higher ones are only in ``CRIndex``."""
COUNTRY_ELSEWHERE: Final = "253"
"""What ``countryIndex`` holds for a country only ``CRIndex`` can tell."""
PAST_DATA: Final = 1
"""The ``alarmDataType`` of what a camera saw earlier; 0 is what it sees now."""
PLATFORM_CONTROL: Final = 1
"""The ``ctrlMod`` of a gate left to a platform; 0 leaves it to the camera."""
OPENS: Final = 1
"""The ``barrierGateOper`` that opens the gate; 0 leaves it alone."""

UNREAD: Final = frozenset({"unknown", "noplate", "none", "无车牌"})
"""What cameras write for a plate they could not read; the last is "no plate" in Chinese."""
UNTOLD: Final = "unknown"
"""What cameras write for a direction, a type or a colour they cannot tell."""

_LISTS: Final = {
    "allow": PlateList.ALLOW,
    "white": PlateList.ALLOW,
    "block": PlateList.BLOCK,
    "black": PlateList.BLOCK,
}
_RULE_LISTS: Final = {"0": PlateList.OTHER, "1": PlateList.BLOCK, "2": PlateList.ALLOW}
"""The lists by the number the rules of a gate give them (``vehInfoManagNum``)."""
_DIRECTIONS: Final = {"forward": TravelDirection.FORWARD, "reverse": TravelDirection.REVERSE}
# By name, and by the code a camera gives in ``vehicleInfo`` (0 is another vehicle)
_VEHICLES: Final = {
    "vehicle": VehicleType.VEHICLE,
    "smallcar": VehicleType.SMALL_CAR,
    "minicar": VehicleType.MINI_CAR,
    "suvmpv": VehicleType.SUV_MPV,
    "van": VehicleType.VAN,
    "pickuptruck": VehicleType.PICKUP,
    "buggy": VehicleType.BUGGY,
    "truck": VehicleType.TRUCK,
    "mediumbus": VehicleType.MEDIUM_BUS,
    "largebus": VehicleType.LARGE_BUS,
    "twowheelvehicle": VehicleType.TWO_WHEELER,
    "threewheelvehicle": VehicleType.THREE_WHEELER,
    "pedestrian": VehicleType.PEDESTRIAN,
    "motorvehicle": VehicleType.MOTOR_VEHICLE,
    "nonmotorvehicle": VehicleType.NON_MOTOR_VEHICLE,
    "1": VehicleType.SMALL_VEHICLE,
    "2": VehicleType.LARGE_VEHICLE,
    "3": VehicleType.PEDESTRIAN,
    "4": VehicleType.TWO_WHEELER,
    "5": VehicleType.THREE_WHEELER,
}
_COLORS: Final = {color.value.replace("_", ""): color for color in PaintColor} | {
    "blacks": PaintColor.BLACK,  # spelled so by the devices
    "deepblue": PaintColor.DARK_BLUE,
    "deepgray": PaintColor.DARK_GRAY,
}
REGION_NAMES: Final = {
    PlateRegion.EUROPE: "EU",
    PlateRegion.CIS: "ER",
    PlateRegion.EUROPE_AND_CIS: "EUandCIS",
    PlateRegion.MIDDLE_EAST: "ME",
    PlateRegion.ASIA_PACIFIC: "AP",
    PlateRegion.AFRICA_AND_AMERICA: "AfricaAndAmerica",
    PlateRegion.ALL: "All",
}
"""How a camera writes each region (``nation``); ``OTHER`` cannot be written."""
_REGIONS: Final = {name.lower(): region for region, name in REGION_NAMES.items()}

_ENTRANCE_COMMANDS: Final = {
    GateCommand.OPEN: "on",
    GateCommand.CLOSE: "off",
    GateCommand.STOP: "stop",
    GateCommand.LOCK: "locked",
}
_TERMINAL_COMMANDS: Final = {
    GateCommand.OPEN: "open",
    GateCommand.CLOSE: "close",
    GateCommand.LOCK: "lock",
    GateCommand.UNLOCK: "unlock",
}


# ------------------------------------------------------------------ lists


def lists_document(search_id: str, position: int) -> str:
    """Return the question of one page of the plates on the lists of a channel."""
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<LPListAuditSearchDescription version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<searchID>{search_id}</searchID><searchResultPosition>{position}</searchResultPosition>"
        f"<maxResults>{PAGE}</maxResults></LPListAuditSearchDescription>"
    )


def parse_lists(document: XmlNode, position: int) -> tuple[tuple[ListedPlate, ...], bool]:
    """Return the plates of the page at ``position``, and whether the camera has more."""
    page = tuple(
        ListedPlate(
            id=node.text("id"),
            plate=node.text("LicensePlate"),
            list=_list(node.text("type")),
            created=_time(node.text("createTime")),
            direction=_told(_DIRECTIONS, node.text("direction"), TravelDirection.OTHER),
            lane=node.numeric("laneNo"),
        )
        for node in document.all("LicensePlateInfoList/LicensePlateInfo")
    )
    total = document.numeric("totalMatches")
    if total is None:
        return page, (document.text("responseStatusStrg") or "").upper() == "MORE"
    return page, position + len(page) < total


# ------------------------------------------------------------ recognition


def parse_recognition(document: XmlNode | None, capabilities: XmlNode | None) -> PlateRecognition | None:
    """Return how a channel reads plates (``VehicleDetectCfg``), and what it can be set to."""
    if document is None:
        return None
    regions = capabilities.options("nation") if capabilities is not None else []
    country = document.numeric("CRIndex")
    return PlateRecognition(
        enabled=document.flag("enabled"),
        region=_told(_REGIONS, document.text("nation"), PlateRegion.OTHER),
        regions=tuple(region for name in regions if (region := _REGIONS.get(name.lower()))),
        country=country if country is not None else document.numeric("countryIndex"),
        countries=_countries(capabilities),
        state=document.text("stateOrProvince"),
    )


def _countries(capabilities: XmlNode | None) -> tuple[int, ...]:
    """Return the country numbers a camera offers: those of ``CRIndex``, the complete list, first."""
    if capabilities is None:
        return ()
    numbers = capabilities.options("CRIndex") or capabilities.options("countryIndex")
    return tuple(int(number) for number in numbers if number.isdecimal())


def country_edits(country: int, *, has_number: bool, has_short_number: bool) -> dict[str, str]:
    """Return the elements to write for a country, of the two a camera may have.

    ``CRIndex`` (``has_number``) holds any country; ``countryIndex`` (``has_short_number``) is the
    older one, kept in step with it.
    """
    if not has_number:
        return {"countryIndex": str(country)}
    edits = {"CRIndex": str(country)}
    if has_short_number:
        edits["countryIndex"] = str(country) if country <= COUNTRY_NUMBER_MAX else COUNTRY_ELSEWHERE
    return edits


def parse_repeats(document: object) -> bool | None:
    """Return whether a plate read again is left out (``Filtration``); None when it does not say."""
    section = document.get("Filtration") if isinstance(document, dict) else None
    enabled = section.get("enabled") if isinstance(section, dict) else None
    return {"true": True, "false": False}.get(str(enabled).strip().lower())


# ------------------------------------------------------------------ alerts


def parse_plate_alert(document: object) -> PlateAlert | None:
    """Return the vehicle and the plate of an event (``EventNotificationAlert``).

    None for an event without an ``ANPR`` element, or in JSON: another kind of event.
    """
    if not isinstance(document, XmlNode) or (anpr := document.first("ANPR")) is None:
        return None
    original = _plate(anpr.text("originalLicensePlate"))
    named = anpr.text("vehicleListName")
    return PlateAlert(
        plate=_plate(anpr.text("licensePlate")) or original,
        original_plate=original,
        channel=document.text("channelID") or document.text("dynChannelID"),
        time=_time(document.text("dateTime")),
        confidence=anpr.numeric("confidenceLevel"),
        direction=_told(_DIRECTIONS, anpr.text("direction"), TravelDirection.OTHER),
        lane=anpr.numeric("line"),
        list=_list(named),
        list_name=named,
        country=anpr.text("country"),
        country_number=anpr.numeric("CRIndex"),
        area=anpr.text("area"),
        plate_type=anpr.text("plateType"),
        plate_color=_told(_COLORS, anpr.text("plateColor"), PaintColor.OTHER),
        vehicle_type=_told(_VEHICLES, anpr.text("vehicleType"), VehicleType.OTHER)
        or _told(_VEHICLES, anpr.text("vehicleInfo/vehicleType"), VehicleType.OTHER),
        vehicle_color=_told(_COLORS, anpr.text("vehicleInfo/color"), PaintColor.OTHER),
        speed=anpr.numeric("vehicleInfo/speed"),
        gate=anpr.text("EntranceInfo/gateID"),
        parking_space=anpr.text("EntranceInfo/parkingID"),
        past=anpr.numeric("alarmDataType") == PAST_DATA
        or document.flag("isDataRetransmission", default=False) is True,
        id=document.text("UUID"),
        pictures=tuple(
            PlatePicture(node.text("fileName"), node.text("type"), node.text("pictureURL"))
            for node in anpr.all("pictureInfoList/pictureInfo")
        ),
    )


def parse_capture(content_type: str, body: bytes) -> PlateCapture | None:
    """Return what a camera answered when asked to read a plate now: an alert and its pictures.

    None when the answer holds no alert: there was nothing to read.
    """
    boundary = boundary_of(content_type)
    if boundary is None:
        alert = _alert(body)
        return None if alert is None else PlateCapture(alert)
    alert = None
    pictures: dict[str, bytes] = {}
    for part in MultipartSplitter(boundary).push(body):
        if not part.content_type.startswith("image/"):
            alert = alert or _alert(part.body)
        elif part.body:
            pictures[part.name or f"picture{len(pictures) + 1}"] = part.body
    return None if alert is None else PlateCapture(alert, pictures)


def _alert(body: bytes) -> PlateAlert | None:
    """Return the alert a document holds; None for anything else."""
    try:
        return parse_plate_alert(parse(body))
    except XmlError:
        return None


# ---------------------------------------------------------------- pictures


def pictures_document(
    search_id: str, track: str, start: str, end: str, position: int, plate: str | None
) -> str:
    """Return the question of one page of the vehicle pictures a device keeps.

    ``track`` is the channel's pictures (``103``); ``start`` and ``end`` are written as the
    device's searches take them.
    """
    wanted = (
        # "Properity": spelled so by the devices
        f"<SearchProperity><plateSearchMask>{escape(plate)}</plateSearchMask></SearchProperity>"
        if plate
        else ""
    )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<CMSearchDescription version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<searchID>{search_id}</searchID>"
        f"<trackIDList><trackID>{track}</trackID></trackIDList>"
        f"<timeSpanList><timeSpan><startTime>{start}</startTime><endTime>{end}</endTime></timeSpan></timeSpanList>"
        "<contentTypeList><contentType>metadata</contentType></contentTypeList>"
        f"<maxResults>{PAGE}</maxResults><searchResultPostion>{position}</searchResultPostion>"
        "<metadataList><metadataDescriptor>recordType.meta.hikvision.com/vehicleDetection</metadataDescriptor>"
        f"{wanted}</metadataList></CMSearchDescription>"
    )


# ------------------------------------------------------------ barrier gate


def parse_gate_count(entrance: XmlNode | None, terminal: XmlNode | None) -> int:
    """Return how many barrier gates a device commands: a camera's, else a parking terminal's."""
    if entrance is not None and (count := entrance.numeric("supportBarrierGateNum")):
        return count
    return int(terminal is not None and terminal.flag("isSupportBarrierGate") is True)


def entrance_gate_document(command: GateCommand, gate: int) -> str | None:
    """Return the command for the gate of a camera; None for one it does not take."""
    if (word := _ENTRANCE_COMMANDS.get(command)) is None:
        return None
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<BarrierGateCtrl version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        # "barriet": spelled so by the devices
        f"<barrietGateNum>{gate}</barrietGateNum>"
        f"<BarrierGateCtrlList><barrietGateOper>{word}</barrietGateOper></BarrierGateCtrlList>"
        "</BarrierGateCtrl>"
    )


def terminal_gate_document(command: GateCommand) -> str | None:
    """Return the command for the gate of a parking terminal; None for one it does not take."""
    if (word := _TERMINAL_COMMANDS.get(command)) is None:
        return None
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<BarrierGate version="2.0" xmlns="http://www.std-cgi.org/ver20/XMLSchema">'
        f"<ctrlMode>{word}</ctrlMode></BarrierGate>"
    )


def parse_gate_rules(document: XmlNode | None) -> tuple[GateRules, ...]:
    """Return what a camera does with each of its gates on its own (``EntranceParamList``)."""
    if document is None:
        return ()
    return tuple(
        GateRules(
            gate=node.numeric("laneNum"),
            enabled=node.flag("bEnable"),
            by_camera=None if (control := node.numeric("ctrlMod")) is None else control != PLATFORM_CONTROL,
            opens_for=_opens_for(node),
            waits_for_follower=node.flag("notCloseCarFollow"),
        )
        for node in document.all("EntranceParam")
    )


def _opens_for(node: XmlNode) -> tuple[PlateList, ...]:
    """Return the lists whose rule opens the gate, in the order the camera gives them."""
    return tuple(
        found
        for rule in node.all("vehInfoManagList/vehInfoManag")
        if rule.numeric("barrierGateOper") == OPENS
        and (found := _RULE_LISTS.get(rule.text("vehInfoManagNum") or ""))
    )


# ------------------------------------------------------------------ values


def _plate(written: str | None) -> str | None:
    """Return a plate; None for what a camera writes when it could not read one."""
    return None if written is None or written.lower() in UNREAD else written


def _list(written: str | None) -> PlateList | None:
    """Return the list of a name: ``whiteList``, ``blocklist``; ``OTHER`` for any other."""
    if written is None:
        return None
    return _LISTS.get(written.lower().removesuffix("list"), PlateList.OTHER)


def _told[T](values: Mapping[str, T], written: str | None, other: T) -> T | None:
    """Return the value of a word; None when the camera cannot tell, ``other`` for an unknown word."""
    word = (written or UNTOLD).lower()
    return None if word == UNTOLD else values.get(word, other)


def _time(written: str | None) -> datetime | None:
    """Return an ISO 8601 time, UTC when it has no offset; None for anything else."""
    try:
        moment = datetime.fromisoformat(written or "")
    except ValueError:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)
