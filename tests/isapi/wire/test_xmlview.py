# Copyright (c) 2026 yannik2480, MIT License
"""Namespace-free reading and raw in-place editing."""

from xml.etree import ElementTree as ET

import pytest

from aiohikvision.isapi.wire import xmlview
from aiohikvision.isapi.wire.xmlview import (
    RawDocument,
    XmlError,
    XmlNode,
    parse,
)
from tests.fakes.isapi import FIXTURES


def test_reads_across_namespaces() -> None:
    nvr = parse((FIXTURES / "nvr" / "ISAPI_System_deviceInfo.xml").read_text())
    assert nvr.name == "DeviceInfo"
    assert nvr.text("model") == "DS-0000NVR-T8"
    assert nvr.text("deviceType") == "NVR"

    cam = parse(
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<A xmlns="http://www.hikvision.com/ver20/XMLSchema"><B><c>1</c></B></A>'
    )
    assert cam.text("B/c") == "1"
    assert cam.text("b/C") == "1"  # case-insensitive local names


def test_helpers() -> None:
    doc = parse("<r><on>true</on><n>42</n><e></e><cap opt='a, b,c'/></r>")
    assert doc.flag("on") is True
    assert doc.numeric("n") == 42
    assert doc.text("e") is None
    assert doc.text("missing", "x") == "x"
    assert doc.options("cap") == ["a", "b", "c"]


def test_rejects_entities() -> None:
    with pytest.raises((XmlError, Exception)):
        parse('<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')


def test_raw_edit_keeps_everything_else() -> None:
    original = (FIXTURES / "camera_g3" / "ISAPI_Smart_LineDetection_1.xml").read_text()
    doc = RawDocument(original)
    assert doc.get("enabled") == "false"
    assert doc.count("LineItemList/LineItem/enabled") == 4
    assert doc.set("enabled", "true")
    assert doc.get("enabled") == "true"
    # only the first top-level element changed
    assert doc.text.replace("<enabled>true</enabled>", "<enabled>false</enabled>", 1) == original
    assert doc.get("LineItemList/LineItem/enabled", 0) == "false"


def test_raw_edit_nested_occurrence_and_self_closing() -> None:
    doc = RawDocument("<r xmlns='x'><l><i><v>1</v></i><i><v>2</v></i></l><s/><s2 a='1'/></r>")
    assert doc.set("l/i/v", "9", occurrence=1)
    assert doc.text.count(">9<") == 1
    assert doc.get("l/i/v", 0) == "1"
    assert doc.set("s", "x")
    assert "<s>x</s>" in doc.text
    assert doc.set("s2", "<&>")
    assert "<s2 a='1'>&lt;&amp;&gt;</s2>" in doc.text
    assert not doc.set("missing", "1")


def test_too_large_document(monkeypatch) -> None:
    monkeypatch.setattr(xmlview, "MAX_DOCUMENT_BYTES", 16)
    with pytest.raises(XmlError, match="too large"):
        parse("<r>" + "x" * 32 + "</r>")


def test_guarded_parser_without_defusedxml(monkeypatch) -> None:
    monkeypatch.setattr(xmlview, "_defused_fromstring", None)
    with pytest.raises(XmlError, match="document type"):
        parse('<!DOCTYPE x [<!ENTITY a "b">]><x>&a;</x>')
    assert parse("<r><n>1</n></r>").text("n") == "1"


def test_comments_are_no_children() -> None:
    element = ET.Element("r")
    element.append(ET.Comment("written by hand"))
    ET.SubElement(element, "n").text = "1"
    assert [child.name for child in XmlNode(element).children()] == ["n"]


def test_numbers_that_are_not() -> None:
    doc = parse("<r><n>many</n><d>2.7</d></r>")
    assert doc.numeric("n") is None
    assert doc.numeric("n", 3) == 3
    assert doc.numeric("d") == 2


def test_unfinished_declaration() -> None:
    with pytest.raises(XmlError):
        parse('<?xml version="1.0"')


def test_raw_document_with_unbalanced_tags() -> None:
    # A stray closing tag, an element left open inside another, an element that closes itself
    doc = RawDocument("</stray><r><a><b>1</a><c/></r>")
    assert doc.get("a") == "<b>1"
    assert doc.get("c") == ""
    assert doc.has("c")
    assert not doc.has("b")
    assert not doc.has("stray")


def test_raw_document_of_a_lone_empty_root() -> None:
    doc = RawDocument("<r/>")
    assert not doc.has("r")
    assert doc.count("r") == 0


def test_a_root_whose_attributes_lack_quotes() -> None:
    """The root's unquoted values are quoted, its quoted ones kept: an access terminal writes them so."""
    root = parse(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<IOOutputPortList version='2.0' title=\"a b=c\" xmlns=http://www.isapi.org/ver20/XMLSchema>"
        "<IOOutputPort><id>1</id></IOOutputPort></IOOutputPortList>"
    )
    assert root.name == "IOOutputPortList"
    assert root.attrs["title"] == "a b=c"
    assert root.text("IOOutputPort/id") == "1"
    assert parse("<Empty xmlns=http://www.isapi.org/ver20/XMLSchema/>").name == "Empty"


@pytest.mark.parametrize(
    "document",
    [
        "<r a='1'><unclosed></r>",  # nothing to quote: the error stands
        "<r a=1><unclosed></r>",  # quoted, still broken: the first error stands
        "<!-- a comment first --><r a=1></r>",  # only a root that opens the document is repaired
        "<r a=1&b></r>",  # quoted, an entity that is none
    ],
)
def test_a_root_that_quotes_do_not_repair(document: str) -> None:
    with pytest.raises(XmlError):
        parse(document)
