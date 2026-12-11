"""The parsers given no document, or the parts of one a device may leave out."""

from __future__ import annotations

from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.events import parse_channel_capabilities
from aiohikvision.parsers.system import parse_alarm_servers, parse_holidays, parse_protocols
from aiohikvision.services.intercom.inputs import InputUse, parse_inputs
from aiohikvision.services.intercom.outputs import OutputUse, parse_outputs
from aiohikvision.services.settings import signals

NS = 'xmlns="http://www.isapi.org/ver20/XMLSchema"'


def test_no_document_gives_nothing() -> None:
    assert parse_protocols(None) == ()
    assert parse_holidays(None) == ()
    assert parse_alarm_servers(None) == ()
    assert parse_channel_capabilities(None) == {}


def test_inputs_without_capabilities_offer_no_uses() -> None:
    document = parse(
        f"<IOInputPortList {NS}><IOInputPort><id>1</id><name>AI1</name>"
        "<IOUseType>doorStatus</IOUseType></IOInputPort></IOInputPortList>"
    )
    (only,) = parse_inputs(document)
    assert (only.number, only.use, only.options) == (1, InputUse.DOOR_CONTACT, ())


def test_outputs_without_a_number_or_choices_are_left_out() -> None:
    capabilities = parse(
        f"<IOOutputPortList {NS}>"
        '<IOOutputPort><IOUseType opt="electricLock">electricLock</IOUseType></IOOutputPort>'
        "<IOOutputPort><id>1</id><IOUseType>electricLock</IOUseType></IOOutputPort>"
        "</IOOutputPortList>"
    )
    document = parse(
        f"<IOOutputPortList {NS}>"
        "<IOOutputPort><name>COM0</name><IOUseType>electricLock</IOUseType></IOOutputPort>"
        "<IOOutputPort><id>1</id><name>COM1</name><IOUseType>electricLock</IOUseType></IOOutputPort>"
        "</IOOutputPortList>"
    )
    (only,) = parse_outputs(document, capabilities)
    assert (only.number, only.use, only.options) == (1, OutputUse.ELECTRIC_LOCK, ())


def test_signal_values_of_a_document_without_its_root() -> None:
    assert signals.parse_values({"Other": {}}, "Strobe", (), None) == {}
    assert signals.parse_values([], "Strobe", (), None) == {}
