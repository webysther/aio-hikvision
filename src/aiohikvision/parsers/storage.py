"""The details and health of a device's disks, their quotas and how it writes on them."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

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

if TYPE_CHECKING:
    from collections.abc import Mapping

    from aiohikvision.isapi.wire.xmlview import XmlNode

SMART_STATUS: Final = "/ISAPI/ContentMgmt/Storage/{kind}/{disk}/SMARTTest/status"
"""The SMART state of a disk; ``kind`` is ``hdd`` or ``ssd``."""
SMART_START: Final = "/ISAPI/ContentMgmt/Storage/{kind}/{disk}/SMARTTest/start"
SMART_CONFIG: Final = "/ISAPI/ContentMgmt/Storage/hdd/SMARTTest/config"
SECTOR_TEST: Final = "/ISAPI/ContentMgmt/Storage/hdd/{disk}/BadSectorsTest/status"
QUOTAS: Final = "/ISAPI/ContentMgmt/Storage/quota"
SSDS: Final = "/ISAPI/ContentMgmt/Storage/ssd"
POLICY: Final = "/ISAPI/ContentMgmt/Storage/extension"

KEEP_FAILING: Final = "enable"
"""The element of ``SMART_CONFIG`` that keeps a disk in use once its SMART test failed."""
SLEEP: Final = "enableDormant"
"""The element of ``POLICY`` that spins idle disks down."""

_MODES: Final = {
    "group": StorageMode.GROUP,
    "quota": StorageMode.QUOTA,
    "extract": StorageMode.EXTRACT,
}
_ACCESS: Final = {
    "rw": DiskAccess.READ_WRITE,
    "ro": DiskAccess.READ_ONLY,
    "read-only": DiskAccess.READ_ONLY,
    "redund": DiskAccess.REDUNDANT,
}
_ENCRYPTION: Final = {
    "unencrypted": DiskEncryption.UNENCRYPTED,
    "encrypted": DiskEncryption.ENCRYPTED,
    # Spelled so by the devices
    "verfyfailed": DiskEncryption.LOCKED,
    "verifyfailed": DiskEncryption.LOCKED,
}
_VERDICTS: Final = {
    "functional": DiskVerdict.FUNCTIONAL,
    "badsectors": DiskVerdict.BAD_SECTORS,
    "fault": DiskVerdict.FAULT,
}
_TESTS: Final = {test.value: test for test in SmartTest}
_TEST_STATUSES: Final = {
    "ok": SmartTestStatus.OK,
    "progress": SmartTestStatus.RUNNING,
    "not_tested": SmartTestStatus.NOT_TESTED,
    "aborted": SmartTestStatus.ABORTED,
    "interrupted": SmartTestStatus.INTERRUPTED,
    "failed": SmartTestStatus.FAILED,
    "electronic_element_error": SmartTestStatus.ELECTRONICS,
    "servo_error": SmartTestStatus.SERVO,
    "read_failed": SmartTestStatus.READ,
    "not_recognized": SmartTestStatus.NOT_RECOGNIZED,
}
_SECTOR_STATUSES: Final = {
    "none": SectorTestStatus.NONE,
    "running": SectorTestStatus.RUNNING,
    "pause": SectorTestStatus.PAUSED,
    "complete": SectorTestStatus.COMPLETE,
    "exceed": SectorTestStatus.TOO_MANY,
    "abort": SectorTestStatus.ABORTED,
}
_QUOTAS: Final = {"volume": QuotaKind.VOLUME, "ratio": QuotaKind.RATIO}


def _known[T](names: Mapping[str, T], node: XmlNode, path: str, other: T) -> T | None:
    """Return what the text at a path stands for, whatever its case; None without a text."""
    written = node.text(path)
    return names.get(written.lower(), other) if written else None


def parse_mode(document: XmlNode | None) -> StorageMode | None:
    """Return how the disks are shared out, from a ``storage`` document; None when it does not say."""
    return _known(_MODES, document, "workMode", StorageMode.OTHER) if document is not None else None


def parse_disk_details(document: XmlNode | None) -> tuple[DiskDetails, ...]:
    """Return what each local disk and NAS of a ``storage`` document is."""
    if document is None:
        return ()
    return tuple(
        DiskDetails(
            number,
            nas=node.name == "nas",
            type=node.text("hddType"),
            model=node.text("hddModel"),
            serial=node.text("hddSerialNumber"),
            access=_known(_ACCESS, node, "property", DiskAccess.OTHER),
            group=node.text("group"),
            file_system=node.text("formatType"),
            # Cameras put it in a section of its own, recorders beside the rest
            encryption=_known(_ENCRYPTION, node, "encryptionStatus", DiskEncryption.OTHER)
            or _known(_ENCRYPTION, node, "Encryption/encryptionStatus", DiskEncryption.OTHER),
        )
        for node in (*document.all("hddList/hdd"), *document.all("nasList/nas"))
        if (number := node.numeric("id"))
    )


def parse_smart(document: XmlNode | None) -> SmartState | None:
    """Return the SMART state of a disk (``SMARTTestStatus``, an SSD's ``SmartTestStatus``)."""
    if document is None:
        return None
    test = document.text("testType") or ""
    return SmartState(
        # Spelled so by the devices
        temperature=document.numeric("temprature", document.numeric("temperature")),
        power_on_days=document.numeric("powerOnDay"),
        passed=_is_ok(document, "selfEvaluaingStatus"),
        verdict=_known(_VERDICTS, document, "allEvaluaingStatus", DiskVerdict.OTHER),
        test=_TESTS.get(test.lower()),
        test_status=_known(_TEST_STATUSES, document, "selfTestStatus", SmartTestStatus.OTHER),
        test_percent=document.numeric("selfTestPercent"),
        attributes=tuple(
            SmartAttribute(
                id=number,
                name=node.text("attributeName"),
                ok=_is_ok(node, "status"),
                value=node.numeric("value"),
                worst=node.numeric("worst"),
                threshold=node.numeric("thresholds"),
                raw=node.numeric("rawValue"),
            )
            for node in document.all("TestResultList/TestResult")
            if (number := node.text("attributeID"))
        ),
    )


def _is_ok(node: XmlNode, path: str) -> bool | None:
    """Return whether a status is ``ok``; None without one."""
    written = node.text(path)
    return written.lower() == "ok" if written else None


def smart_test_document(test: SmartTest, *, ssd: bool) -> str:
    """Return the request that starts a test of a disk."""
    root = "SSDSMARTTest" if ssd else "HDDSMARTTest"
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<{root} version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        f"<testType>{test}</testType></{root}>"
    )


def parse_sector_test(document: XmlNode | None) -> SectorTest | None:
    """Return the search for bad sectors of a ``BadSectorsTestStatus``; None when it has none."""
    area = document.first("BlockAreaTestStatus") if document is not None else None
    status = (
        _known(_SECTOR_STATUSES, area, "testStatus", SectorTestStatus.OTHER) if area is not None else None
    )
    if area is None or status is None:
        return None
    kind = area.text("testType")
    return SectorTest(
        status,
        whole=kind.lower() == "full" if kind else None,
        # Spelled so by the devices
        first_block=area.numeric("fistBlock", area.numeric("firstBlock")),
        last_block=area.numeric("lastBlock"),
        current_block=area.numeric("currentBlock"),
        bad_blocks=tuple(
            block
            for node in area.all("BadSectorsList/BadSectors")
            if (block := node.numeric("block")) is not None
        ),
    )


def parse_quotas(document: XmlNode | None) -> tuple[Quota, ...]:
    """Return the share of each channel of a ``diskQuotaList``."""
    if document is None:
        return ()
    return tuple(
        Quota(
            channel,
            kind=_known(_QUOTAS, node, "type", QuotaKind.OTHER),
            video_mb=node.numeric("videoQuota"),
            video_percent=node.numeric("videoQuotaRatio"),
            video_used_mb=node.numeric("useVideoQuota"),
            video_free_mb=node.numeric("freeVideoQuota"),
            picture_mb=node.numeric("pictureQuota"),
            picture_percent=node.numeric("pictureQuotaRatio"),
            picture_used_mb=node.numeric("usePictureQuota"),
            picture_free_mb=node.numeric("freePictureQuota"),
            total_mb=node.numeric("totalDiskVolume"),
        )
        for node in document.all("diskQuota")
        if (channel := node.numeric("id"))
    )


def parse_ssds(document: XmlNode | None) -> tuple[Ssd, ...]:
    """Return the solid state disks of an ``ssdList``."""
    if document is None:
        return ()
    return tuple(
        Ssd(number, node.text("ssdName"), node.text("version"))
        for node in document.all("ssd")
        if (number := node.numeric("id"))
    )


def parse_policy(document: XmlNode | None) -> StoragePolicy | None:
    """Return how the device writes on its disks, from a ``storageExtension``."""
    if document is None:
        return None
    return StoragePolicy(
        overwrite=document.flag("LoopEnable"),
        sleep=document.flag(SLEEP),
        file_minutes=document.numeric("packDuration"),
    )
