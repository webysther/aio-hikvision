# Copyright (c) 2026 yannik2480, MIT License
"""The vocabulary of event types, and adding the "notify the center" linkage to a trigger."""

import aiohttp
import pytest
from aiohttp.test_utils import TestServer

from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.parsers.vocabulary import Kind, canonical
from aiohikvision.services import linkage
from aiohikvision.services.write import VerifyMismatch
from tests.fakes.isapi import FakeIsapiDevice


@pytest.fixture
async def link_to():
    opened = []

    async def make(device: FakeIsapiDevice) -> IsapiLink:
        server = TestServer(device.app())
        await server.start_server()
        session = aiohttp.ClientSession()
        opened.append((server, session))
        return IsapiLink(session, Endpoint(server.host, server.port), device.username, device.password)

    yield make
    for server, session in opened:
        await session.close()
        await server.close()


def test_vocabulary_aliases() -> None:
    assert canonical("VMD") is Kind.MOTION
    assert canonical("motionDetection") is Kind.MOTION
    assert canonical("VMDHumanVehicle") is Kind.MOTION
    assert canonical("fieldDetection") is Kind.INTRUSION
    assert canonical("linedetection") is Kind.LINE_CROSSING
    assert canonical("Shelteralarm") is Kind.TAMPER
    assert canonical("somethingNew") is Kind.OTHER


async def test_add_center_linkage(link_to) -> None:
    device = FakeIsapiDevice(profile="nvr")
    link = await link_to(device)
    assert await linkage.ensure_center(link, "fielddetection-1", dry_run=True) is True
    assert device.writes == []
    assert await linkage.ensure_center(link, "fielddetection-1", dry_run=False) is True
    written = device.writes[-1][2]
    assert written.count("<notificationMethod>center</notificationMethod>") == 1
    assert "<notificationMethod>record</notificationMethod>" in written
    # Already present: nothing to do.
    assert await linkage.ensure_center(link, "VMD-4", dry_run=False) is False


TRIGGERS = """<EventTriggerList version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<EventTrigger><id>VMD-1</id><eventType>VMD</eventType><videoInputChannelID>1</videoInputChannelID>
<EventTriggerNotificationList>
<EventTriggerNotification><notificationMethod>Center</notificationMethod></EventTriggerNotification>
<EventTriggerNotification><notificationMethod>email</notificationMethod></EventTriggerNotification>
<EventTriggerNotification><notificationMethod/></EventTriggerNotification>
</EventTriggerNotificationList></EventTrigger>
<EventTrigger><id>fielddetection-2</id><eventType>fielddetection</eventType>
<dynVideoInputChannelID>2</dynVideoInputChannelID><EventTriggerNotificationList/></EventTrigger>
<EventTrigger><id>IO-1</id><eventType>IO</eventType><inputIOPortID>1</inputIOPortID></EventTrigger>
<EventTrigger><id>IO-3</id><eventType>IO</eventType><dynInputIOPortID>3</dynInputIOPortID></EventTrigger>
<EventTrigger><id>diskfull</id><eventType>diskfull</eventType></EventTrigger>
<EventTrigger><id>no-type</id></EventTrigger>
<EventTrigger><id>../unsafe</id><eventType>VMD</eventType></EventTrigger>
</EventTriggerList>"""


def test_the_triggers_and_how_they_notify() -> None:
    found = {trigger.trigger_id: trigger for trigger in linkage.parse_triggers(parse(TRIGGERS))}
    # Without an event type, or with an id unsafe in a path, a trigger is left out.
    assert list(found) == ["VMD-1", "fielddetection-2", "IO-1", "IO-3", "diskfull"]
    motion = found["VMD-1"]
    assert (motion.kind, motion.raw_type, motion.channel_id) == (Kind.MOTION, "VMD", "1")
    assert motion.methods == {"center", "email"}
    assert motion.notifies_center is True
    assert found["fielddetection-2"].channel_id == "2"
    assert found["fielddetection-2"].notifies_center is False
    assert found["IO-1"].channel_id == "1"
    assert found["IO-3"].channel_id == "3"
    assert found["diskfull"].channel_id is None
    assert linkage.parse_triggers(None) == []


def test_center_added_to_an_empty_notification_list() -> None:
    updated = linkage.add_center(
        "<EventTrigger><id>IO-1</id><EventTriggerNotificationList/><x/></EventTrigger>"
    )
    assert updated is not None
    assert updated.endswith(
        "<EventTriggerNotificationList><EventTriggerNotification><id>center</id>"
        "<notificationMethod>center</notificationMethod>"
        "<notificationRecurrence>beginning</notificationRecurrence>"
        "</EventTriggerNotification></EventTriggerNotificationList><x/></EventTrigger>"
    )


def test_no_center_where_there_is_no_notification_list_to_add_it_to() -> None:
    assert linkage.add_center("<EventTrigger><id>IO-1</id></EventTrigger>") is None


HIK = 'xmlns:hik="http://www.hikvision.com/ver20/XMLSchema"'
HIK_CENTER = (
    "<hik:EventTriggerNotification><hik:id>center</hik:id>"
    "<hik:notificationMethod>center</hik:notificationMethod>"
    "<hik:notificationRecurrence>beginning</hik:notificationRecurrence>"
    "</hik:EventTriggerNotification>"
)


@pytest.mark.parametrize(
    ("notifications", "expected"),
    [
        (
            "<hik:EventTriggerNotificationList></hik:EventTriggerNotificationList>",
            f"<hik:EventTriggerNotificationList>{HIK_CENTER}</hik:EventTriggerNotificationList>",
        ),
        (
            "<hik:EventTriggerNotificationList />",
            f"<hik:EventTriggerNotificationList>{HIK_CENTER}</hik:EventTriggerNotificationList>",
        ),
    ],
)
def test_center_added_to_a_list_with_a_namespace_prefix(notifications: str, expected: str) -> None:
    # The center entry takes the list's prefix, so it lands in the same namespace
    head = f"<hik:EventTrigger {HIK}><hik:id>IO-1</hik:id>"
    updated = linkage.add_center(f"{head}{notifications}</hik:EventTrigger>")
    assert updated == f"{head}{expected}</hik:EventTrigger>"
    assert [m.value for m in parse(updated).walk("notificationMethod")] == ["center"]


def test_center_added_to_an_empty_list_written_with_a_space_and_attributes() -> None:
    updated = linkage.add_center(
        '<EventTrigger><id>IO-1</id><EventTriggerNotificationList version="2.0" /></EventTrigger>'
    )
    assert updated is not None
    assert '<EventTriggerNotificationList version="2.0"><EventTriggerNotification>' in updated
    assert updated.endswith("</EventTriggerNotification></EventTriggerNotificationList></EventTrigger>")


async def test_a_center_linkage_the_device_does_not_keep(link_to) -> None:
    device = FakeIsapiDevice(profile="nvr")
    # The trigger reads back as it was, whatever is written to it.
    device.overrides["/ISAPI/Event/triggers/IO-1"] = (
        200,
        "<EventTrigger><id>IO-1</id><eventType>IO</eventType><EventTriggerNotificationList/></EventTrigger>",
    )
    link = await link_to(device)
    with pytest.raises(VerifyMismatch, match="IO-1 still lacks the center linkage"):
        await linkage.ensure_center(link, "IO-1", dry_run=False)
    assert device.writes[-1][1] == "/ISAPI/Event/triggers/IO-1"
