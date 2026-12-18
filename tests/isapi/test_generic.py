"""The entities of any resource, from its document and its capabilities."""

from __future__ import annotations

import pytest

from aiohikvision.generic import (
    Element,
    Kind,
    covered,
    edited,
    elements,
    is_status,
    resource_of,
    writable,
    written,
)
from aiohikvision.services.settings import DOOR_STATION_SOURCES, PICTURE_SOURCES, SOURCES
from tests.fakes.profiles import load

CAPABILITIES = """<?xml version="1.0" encoding="UTF-8"?>
<SampleCfg version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<enable opt="true,false">false</enable>
<blc opt="ture,false">false</blc>
<mode opt="day,night,auto">auto</mode>
<fixed opt="intercomMode">intercomMode</fixed>
<level opt="0,1,2,3,4,5,6,7">4</level>
<sectionID min="0" max="15" def="13">13</sectionID>
<label min="1" max="32">name</label>
<PortList><Port><id min="1" max="2">1</id><use opt="lock,bell">lock</use></Port></PortList>
</SampleCfg>"""
"""A capability document with an element of each kind, as a DS-KD8003 writes them."""
DOCUMENT = """<SampleCfg version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">
<enable>false</enable><blc>true</blc><mode>day</mode><fixed>intercomMode</fixed><level>4</level>
<sectionID>1</sectionID><label>front</label><uptime>42</uptime><online>true</online><note>ok</note>
<PortList><Port><id>1</id><use>lock</use></Port><Port><id>2</id><use>bell</use></Port></PortList>
</SampleCfg>"""


def _by_path(found: tuple[Element, ...]) -> dict[str, Element]:
    return {element.path: element for element in found}


def test_what_each_element_is() -> None:
    found = _by_path(elements("/ISAPI/Sample/cfg", DOCUMENT, CAPABILITIES))
    kinds = {path.removeprefix("SampleCfg/"): element.kind for path, element in found.items()}
    assert kinds == {
        "enable": Kind.SWITCH,
        "blc": Kind.SWITCH,  # "ture" is true
        "mode": Kind.SELECT,
        "fixed": Kind.TEXT_SENSOR,  # one option only: nothing to choose
        "level": Kind.NUMBER,  # 0 to 7, every one: a level
        "sectionID": Kind.NUMBER,
        "label": Kind.TEXT,  # its range is its length
        "uptime": Kind.SENSOR,
        "online": Kind.BINARY_SENSOR,
        "note": Kind.TEXT_SENSOR,
        # A repeated element by its id, its capabilities found without it; the ids themselves left out
        "PortList/Port[id=1]/use": Kind.SELECT,
        "PortList/Port[id=2]/use": Kind.SELECT,
    }
    section = found["SampleCfg/sectionID"]
    assert (section.minimum, section.maximum, section.default) == (0, 15, "13")
    assert section.key == "Sample/cfg#sectionID"
    assert section.describe() == "number 0-15"
    assert found["SampleCfg/level"].describe() == "number 0-7"
    assert found["SampleCfg/label"].describe() == "text, 1-32 characters"
    assert found["SampleCfg/mode"].describe() == "select: day, night, auto"
    assert found["SampleCfg/PortList/Port[id=2]/use"].value == "bell"


def test_without_capabilities_every_element_is_shown_only() -> None:
    found = elements("/ISAPI/Sample/cfg", DOCUMENT)
    assert not any(element.kind.changes for element in found)


def test_a_status_is_shown_only_whatever_its_capabilities_offer() -> None:
    found = _by_path(elements("/ISAPI/AccessControl/AcsWorkStatus", DOCUMENT, CAPABILITIES))
    assert found["SampleCfg/mode"].kind is Kind.TEXT_SENSOR
    assert found["SampleCfg/enable"].kind is Kind.BINARY_SENSOR


def test_json_and_a_root_named_otherwise() -> None:
    capabilities = """{"SampleCap": {"enabled": "true,false", "mode": {"@opt": ["a", "b"]},
        "port": {"@min": 1, "@max": 65535}, "List": [{"id": 1, "kind": {"@opt": "x,y"}}]}}"""
    document = '{"Sample": {"enabled": true, "mode": "b", "port": 80, "List": [{"id": 3, "kind": "y"}]}}'
    found = _by_path(elements("/ISAPI/Sample?format=json", document, capabilities))
    assert found["Sample/enabled"].kind is Kind.SWITCH  # JSON writes the options as the value
    assert found["Sample/mode"].options == ("a", "b")
    assert (found["Sample/port"].kind, found["Sample/port"].maximum) == (Kind.NUMBER, 65535)
    assert found["Sample/List[id=3]/kind"].kind is Kind.SELECT
    assert found["Sample/enabled"].key == "Sample?format=json#enabled"


def test_what_is_no_document() -> None:
    assert elements("/ISAPI/System/time/localTime", "2026-12-18T05:00:00+01:00") == ()


@pytest.mark.parametrize(
    ("path", "resource"),
    [
        ("/ISAPI/AccessControl/M1CardEncryptCfg/capabilities", "/ISAPI/AccessControl/M1CardEncryptCfg"),
        ("/ISAPI/VideoIntercom/callCfg/capabilities?format=json", "/ISAPI/VideoIntercom/callCfg?format=json"),
        ("/ISAPI/VideoIntercom/callCfg", None),
    ],
)
def test_the_resource_of_capabilities(path: str, resource: str | None) -> None:
    assert resource_of(path) == resource


def test_a_status_document() -> None:
    assert is_status("/ISAPI/VideoIntercom/WorkStatus")
    assert is_status("/ISAPI/VideoIntercom/callStatus?format=json")
    assert not is_status("/ISAPI/Event/notification/subscribeEventCap")


def test_the_library_settings_are_the_answer_key() -> None:
    """What the reader makes of the fake door station is what the library's settings say, but two.

    The two the device does not describe: its overlays' capabilities repeat their values without
    ``opt``, and those of its call buttons' list leave out ``callNumber``.
    """
    specs = {
        spec.key: spec
        for group in (SOURCES, DOOR_STATION_SOURCES, PICTURE_SOURCES)
        for source in group.values()
        for spec in source.settings
    }
    served = load("door_station").served
    agree: list[str] = []
    disagree: set[str] = set()
    for path, (status, capabilities) in served.items():
        resource = resource_of(path)
        if resource is None or status != 200 or served.get(resource, (404, ""))[0] != 200:
            continue
        for element in elements(resource, served[resource][1], capabilities):
            if (key := covered(element)) is not None:
                (agree.append(key) if specs[key].kind.value == element.kind.value else disagree.add(key))
    assert disagree == {"name_overlay", "call_button_number"}
    assert len(agree) == 43


def test_a_value_as_the_device_writes_it() -> None:
    found = _by_path(elements("/ISAPI/Sample/cfg", DOCUMENT, CAPABILITIES))
    assert written(found["SampleCfg/enable"], "on") == "true"
    assert written(found["SampleCfg/blc"], "on") == "ture"  # the device's own word
    assert written(found["SampleCfg/blc"], "false") == "false"
    assert written(found["SampleCfg/mode"], "night") == "night"
    assert written(found["SampleCfg/sectionID"], "15") == "15"
    assert written(found["SampleCfg/label"], "x" * 32) == "x" * 32
    for path, value in (
        ("enable", "maybe"),
        ("mode", "dusk"),
        ("sectionID", "16"),
        ("sectionID", "one"),
        ("label", ""),
        ("uptime", "1"),  # shown only
    ):
        with pytest.raises(ValueError, match=path):
            written(found[f"SampleCfg/{path}"], value)


def test_only_one_element_changes() -> None:
    found = _by_path(elements("/ISAPI/Sample/cfg", DOCUMENT, CAPABILITIES))
    changed = edited(DOCUMENT, found["SampleCfg/PortList/Port[id=2]/use"], "lock")
    assert changed == DOCUMENT.replace("<id>2</id><use>bell</use>", "<id>2</id><use>lock</use>")
    document = '{"Sample": {"enabled": true, "port": 80, "List": [{"id": 3, "kind": "y"}]}}'
    capabilities = '{"Sample": {"port": {"@min": 1, "@max": 65535}, "List": [{"kind": {"@opt": "x,y"}}]}}'
    json_found = _by_path(elements("/ISAPI/Sample?format=json", document, capabilities))
    assert edited(document, json_found["Sample/enabled"], "false") == document.replace("true", "false")
    assert '"port": 8080' in edited(document, json_found["Sample/port"], "8080")  # still a number
    assert '"kind": "x"' in edited(document, json_found["Sample/List[id=3]/kind"], "x")


@pytest.mark.parametrize(
    ("resource", "why"),
    [
        ("/ISAPI/Image/channels/1", None),  # written by the library's settings
        ("/ISAPI/AccessControl/M1CardEncryptCfg", None),  # a documented PUT
        ("/ISAPI/Security/adminAccesses", "cut the access"),
        ("/ISAPI/VideoIntercom/IntercomProtocolType", "its calls"),
        ("/ISAPI/Sample/cfg", "no PUT"),
    ],
)
def test_what_may_be_changed(resource: str, why: str | None) -> None:
    element = Element(resource, "Root/enabled", "true", Kind.SWITCH, ("true", "false"))
    said = writable(element)
    assert said is None if why is None else why in (said or "")
    assert writable(Element(resource, "Root/uptime", "3", Kind.SENSOR)) == "it is shown only"
