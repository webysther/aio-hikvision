"""The disks of a device: their details and health, their quotas, how the device writes on them.

But for the disks of the fake devices, the answers below are made up, with the fields a device
may send, loose types and missing parts.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import TYPE_CHECKING

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.storage import (
    DiskAccess,
    DiskDetails,
    DiskEncryption,
    DiskVerdict,
    Quota,
    QuotaKind,
    SectorTest,
    SectorTestStatus,
    SmartAttribute,
    SmartState,
    SmartTest,
    SmartTestStatus,
    Ssd,
    StorageMode,
    StoragePolicy,
)
from aiohikvision.parsers import storage as parsers
from aiohikvision.services.storage import Storage
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.models._coded import CodedEnum

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

ROOT = "/ISAPI/ContentMgmt/Storage"
NS = 'version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"'
SMART = f"""<SMARTTestStatus {NS}><id>1</id><temprature>38</temprature><powerOnDay>412</powerOnDay>
<selfEvaluaingStatus>ok</selfEvaluaingStatus><allEvaluaingStatus>badsectors</allEvaluaingStatus>
<selfTestPercent>40</selfTestPercent><selfTestStatus>progress</selfTestStatus><testType>short</testType>
<TestResultList>
<TestResult><attributeID>5</attributeID><attributeName>Reallocated</attributeName><status>illegal</status>
<flags>51</flags><thresholds>10</thresholds><value>100</value><worst>98</worst><rawValue>16</rawValue></TestResult>
<TestResult><attributeID>9</attributeID></TestResult>
<TestResult><status>ok</status></TestResult>
</TestResultList></SMARTTestStatus>"""
SECTORS = f"""<BadSectorsTestStatus {NS}><diskID>1</diskID><MaskAreaList/>
<BlockAreaTestStatus><testType>full</testType><testStatus>pause</testStatus><fistBlock>0</fistBlock>
<lastBlock>1000</lastBlock><currentBlock>250</currentBlock>
<BadSectorsList><BadSectors><id>1</id><block>0</block></BadSectors><BadSectors><id>2</id></BadSectors>
<BadSectors><id>3</id><block>77</block></BadSectors></BadSectorsList></BlockAreaTestStatus></BadSectorsTestStatus>"""


@asynccontextmanager
async def storage(serve: Serve, fake: FakeIsapiDevice) -> AsyncIterator[Storage]:
    """Serve the fake device, and give its storage."""
    server = await serve(fake)
    async with aiohttp.ClientSession() as session:
        yield Storage(IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password))


async def test_what_the_disks_are(serve: Serve) -> None:
    async with storage(serve, FakeIsapiDevice("nvr")) as service:
        (disk,) = await service.details()
        assert disk == DiskDetails(
            1,
            nas=False,
            type="SATA",
            model="WUH721414ALE6L0",
            serial="TESTDISK01",
            access=DiskAccess.READ_WRITE,
            group="1",
        )
        assert "TESTDISK01" not in repr(disk)
        assert await service.mode() is StorageMode.QUOTA
        assert [kept.id for kept in await service.disks()] == [1]
    async with storage(serve, FakeIsapiDevice("camera_g2")) as service:
        (card,) = await service.details()
        assert (card.file_system, card.encryption) == ("EXT4", DiskEncryption.UNENCRYPTED)


def test_the_disks_a_device_describes_its_own_way() -> None:
    document = parse(
        "<storage><hddList><hdd><id>1</id><property>read-only</property>"
        "<encryptionStatus>verfyFailed</encryptionStatus></hdd>"
        "<hdd><id>2</id><property>spare</property><encryptionStatus>maybe</encryptionStatus></hdd>"
        "<hdd><hddName>no id</hddName></hdd></hddList>"
        "<nasList><nas><id>1</id></nas></nasList><workMode>pool</workMode></storage>"
    )
    assert parsers.parse_disk_details(document) == (
        DiskDetails(1, nas=False, access=DiskAccess.READ_ONLY, encryption=DiskEncryption.LOCKED),
        DiskDetails(2, nas=False, access=DiskAccess.OTHER, encryption=DiskEncryption.OTHER),
        DiskDetails(1, nas=True),
    )
    assert parsers.parse_mode(document) is StorageMode.OTHER
    assert parsers.parse_mode(parse("<storage/>")) is None


async def test_the_health_of_a_disk(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[f"{ROOT}/hdd/1/SMARTTest/status"] = SMART
    fake.documents[f"{ROOT}/ssd/1/SMARTTest/status"] = (
        f"<SmartTestStatus {NS}><id>1</id><temperature>30</temperature><testType>none</testType>"
        "<allEvaluaingStatus>functional</allEvaluaingStatus><selfTestStatus>unkown</selfTestStatus></SmartTestStatus>"
    )
    async with storage(serve, fake) as service:
        state = await service.smart(1)
        assert state == SmartState(
            temperature=38,
            power_on_days=412,
            passed=True,
            verdict=DiskVerdict.BAD_SECTORS,
            test=SmartTest.SHORT,
            test_status=SmartTestStatus.RUNNING,
            test_percent=40,
            attributes=(
                SmartAttribute("5", "Reallocated", ok=False, value=100, worst=98, threshold=10, raw=16),
                SmartAttribute("9", None, ok=None, value=None, worst=None, threshold=None, raw=None),
            ),
        )
        assert state.healthy is False
        solid = await service.smart(1, ssd=True)
        assert solid == SmartState(
            temperature=30, verdict=DiskVerdict.FUNCTIONAL, test_status=SmartTestStatus.OTHER
        )
        assert solid.healthy is True
        assert await service.smart(2) is None


@pytest.mark.parametrize(
    ("passed", "verdict", "healthy"),
    [
        (None, None, None),
        (None, DiskVerdict.OTHER, None),
        (True, DiskVerdict.OTHER, True),
        (False, None, False),
        (False, DiskVerdict.FUNCTIONAL, False),
        (True, DiskVerdict.FUNCTIONAL, True),
        (None, DiskVerdict.FAULT, False),
    ],
)
def test_a_healthy_disk(*, passed: bool | None, verdict: DiskVerdict | None, healthy: bool | None) -> None:
    assert SmartState(passed=passed, verdict=verdict).healthy is healthy


async def test_a_disk_tests_itself(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    async with storage(serve, fake) as service:
        await service.start_smart_test(1)
        await service.start_smart_test(2, SmartTest.EXPANDED, ssd=True)
        busy = "<ResponseStatus><statusCode>2</statusCode><subStatusCode>deviceBusy</subStatusCode></ResponseStatus>"
        fake.responders[f"{ROOT}/hdd/3/SMARTTest/start"] = lambda _method, _body: web.Response(
            status=503, text=busy, content_type="application/xml"
        )
        with pytest.raises(DeviceRejected):
            await service.start_smart_test(3)
    (_, path, body), (method, solid_path, solid_body) = fake.writes[:2]
    assert path == f"{ROOT}/hdd/1/SMARTTest/start"
    assert parse(body).name == "HDDSMARTTest"
    assert parse(body).text("testType") == "short"
    assert (method, solid_path) == ("PUT", f"{ROOT}/ssd/2/SMARTTest/start")
    assert parse(solid_body).name == "SSDSMARTTest"
    assert parse(solid_body).text("testType") == "expanded"


async def test_a_disk_that_failed_its_test(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    path = f"{ROOT}/hdd/SMARTTest/config"
    async with storage(serve, fake) as service:
        assert await service.keeps_failing_disks() is None
        with pytest.raises(Unsupported):
            await service.keep_failing_disks(on=True)
    fake = FakeIsapiDevice("nvr")
    fake.documents[path] = f"<SMARTTestConfig {NS}><enable>false</enable></SMARTTestConfig>"
    async with storage(serve, fake) as service:
        assert await service.keeps_failing_disks() is False
        await service.keep_failing_disks(on=True)
        assert await service.keeps_failing_disks() is True
        await service.keep_failing_disks(on=False)
        assert await service.keeps_failing_disks() is False


async def test_the_search_for_bad_sectors(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[f"{ROOT}/hdd/1/BadSectorsTest/status"] = SECTORS
    async with storage(serve, fake) as service:
        test = await service.sector_test(1)
        assert test == SectorTest(
            SectorTestStatus.PAUSED,
            whole=True,
            first_block=0,
            last_block=1000,
            current_block=250,
            bad_blocks=(0, 77),
        )
        assert test.percent == 25
        assert await service.sector_test(2) is None


def test_a_search_for_bad_sectors_that_says_little() -> None:
    def of(area: str) -> SectorTest | None:
        return parsers.parse_sector_test(
            parse(f"<BadSectorsTestStatus><diskID>1</diskID>{area}</BadSectorsTestStatus>")
        )

    assert of("") is None
    assert of("<BlockAreaTestStatus/>") is None
    other = of("<BlockAreaTestStatus><testStatus>soon</testStatus></BlockAreaTestStatus>")
    assert other == SectorTest(SectorTestStatus.OTHER)
    assert other.percent is None
    metadata = of(
        "<BlockAreaTestStatus><testStatus>complete</testStatus><testType>metadata</testType>"
        "<firstBlock>5</firstBlock></BlockAreaTestStatus>"
    )
    assert metadata == SectorTest(SectorTestStatus.COMPLETE, whole=False, first_block=5)
    assert SectorTest(SectorTestStatus.NONE, first_block=0, last_block=0, current_block=0).percent is None
    beyond = SectorTest(SectorTestStatus.COMPLETE, first_block=0, last_block=10, current_block=11)
    assert beyond.percent == 100


async def test_the_share_of_each_channel(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[f"{ROOT}/quota"] = (
        f"<diskQuotaList {NS}><diskQuota><id>1</id><useVideoQuota>700</useVideoQuota>"
        "<usePictureQuota>10</usePictureQuota><totalDiskVolume>9000</totalDiskVolume><videoQuota>1000</videoQuota>"
        "<pictureQuota>100</pictureQuota><type>volume</type><freeVideoQuota>300</freeVideoQuota>"
        "<freePictureQuota>90</freePictureQuota></diskQuota>"
        "<diskQuota><id>2</id><type>ratio</type><videoQuotaRatio>40</videoQuotaRatio>"
        "<pictureQuotaRatio>5</pictureQuotaRatio></diskQuota>"
        "<diskQuota><id>3</id><type>absent-ratio</type></diskQuota><diskQuota/></diskQuotaList>"
    )
    async with storage(serve, fake) as service:
        assert await service.quotas() == (
            Quota(
                1,
                QuotaKind.VOLUME,
                video_mb=1000,
                video_used_mb=700,
                video_free_mb=300,
                picture_mb=100,
                picture_used_mb=10,
                picture_free_mb=90,
                total_mb=9000,
            ),
            Quota(2, QuotaKind.RATIO, video_percent=40, picture_percent=5),
            Quota(3, QuotaKind.OTHER),
        )


async def test_the_solid_state_disks(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.documents[f"{ROOT}/ssd"] = (
        f"<ssdList {NS}><ssd><id>1</id><ssdName>ssd1</ssdName><version>1.0</version></ssd>"
        "<ssd><id>2</id></ssd><ssd/></ssdList>"
    )
    async with storage(serve, fake) as service:
        assert await service.ssds() == (Ssd(1, "ssd1", "1.0"), Ssd(2))


async def test_how_the_device_writes_on_its_disks(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    path = f"{ROOT}/extension"
    fake.documents[path] = (
        f"<storageExtension {NS}><LoopEnable>1</LoopEnable><enableDormant>false</enableDormant>"
        "<packDuration>60</packDuration></storageExtension>"
    )
    async with storage(serve, fake) as service:
        assert await service.policy() == StoragePolicy(overwrite=True, sleep=False, file_minutes=60)
        await service.let_disks_sleep(on=True)
        assert fake.writes[-1][:2] == ("PUT", path)
        assert "<LoopEnable>1</LoopEnable>" in fake.writes[-1][2]
        policy = await service.policy()
        assert policy is not None
        assert policy.sleep is True


async def test_a_policy_the_device_does_not_keep(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    kept = "<storageExtension><enableDormant>false</enableDormant></storageExtension>"
    ok = "<ResponseStatus><statusCode>1</statusCode></ResponseStatus>"
    fake.responders[f"{ROOT}/extension"] = lambda method, _body: web.Response(
        text=ok if method == "PUT" else kept, content_type="application/xml"
    )
    async with storage(serve, fake) as service:
        with pytest.raises(VerifyMismatch):
            await service.let_disks_sleep(on=True)


async def test_a_device_without_storage(serve: Serve) -> None:
    async with storage(serve, FakeIsapiDevice("door_station")) as service:
        assert await service.disks() == ()
        assert await service.details() == ()
        assert await service.mode() is None
        assert await service.quotas() == ()
        assert await service.ssds() == ()
        assert await service.policy() is None
        assert await service.sector_test(1) is None


@pytest.mark.parametrize(
    "values",
    [
        StorageMode,
        DiskAccess,
        DiskEncryption,
        SmartTest,
        DiskVerdict,
        SmartTestStatus,
        SectorTestStatus,
        QuotaKind,
    ],
)
def test_every_value_has_its_code(values: type[CodedEnum]) -> None:
    assert [member.code for member in values] == list(range(1, len(values) + 1))
