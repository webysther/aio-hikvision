"""The door station answers of Hikvision-Addons (its hikvision-doorbell add-on) read by this library."""

from __future__ import annotations

from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.capabilities import parse_capabilities as parse_device_capabilities
from aiohikvision.services.intercom.capabilities import parse_capabilities
from aiohikvision.services.intercom.outputs import Output, OutputUse, parse_outputs
from tests.upstream import document, fixture

PROJECT = "hikvision_addons"


def test_the_doors_it_opens_remotely() -> None:
    """Doors 1 and 2, and the three commands; the add-on opens the doors of the same range.

    The document's tags carry a space before their end (``</RemoteControlDoor >``), which XML
    allows.
    """
    capabilities = parse_capabilities(None, document(PROJECT, "isapi_remotecontrol_capabilities.xml"))
    assert capabilities is not None
    assert capabilities.doors == (1, 2)
    assert capabilities.doors_listed
    assert capabilities.door_commands == ("open", "alwaysOpen", "resume")
    assert not capabilities.has_call_status


def test_what_its_outputs_drive() -> None:
    """Both outputs drive an electric lock: both doors can be opened."""
    assert parse_outputs(document(PROJECT, "isapi_system_io_outputs.xml")) == (
        Output(1, "COM1", OutputUse.ELECTRIC_LOCK),
        Output(2, "COM2", OutputUse.ELECTRIC_LOCK),
    )


def test_the_abilities_of_the_sdk() -> None:
    """The SDK's ``IpViewDevAbility`` is no ISAPI document: the library reads it as any tree.

    It says what the add-on asks the SDK (inputs, outputs, call commands); the library asks the
    same over ISAPI. Read as capabilities, its elements are all there, by their path.
    """
    abilities = parse_device_capabilities(parse(fixture(PROJECT, "sdk_get_device_ability_ip_view.xml")))
    # None of ISAPI's evidence of a domain: those come from ISAPI's own capabilities
    assert abilities.domains == ()
    tree = abilities.tree
    # An element named twice keeps its first occurrence: the first output, door 1's
    assert tree.values["VideoIntercom/IOOut/NodeList/Node/name"] == "DOOR1"
    assert tree.options["VideoIntercom/VideoCall/supportCmd"][-1] == "ClientIsBusy"
    assert tree.options["VideoIntercom/ControlGateway/command"] == ("open", "normalOpen", "resume")
