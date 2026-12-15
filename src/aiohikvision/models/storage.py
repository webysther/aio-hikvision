"""The health of a device's disks (SMART, bad sectors), how they are shared out, and their details."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Final

from aiohikvision.models._coded import CodedEnum, coded

_PERCENT: Final = 100


@coded(GROUP=1, QUOTA=2, EXTRACT=3, OTHER=4)
class StorageMode(CodedEnum):
    """How a device shares its disks out among the channels (``workMode``)."""

    GROUP = "group"
    """Each channel records on a group of disks."""
    QUOTA = "quota"
    """Each channel has its share of the disks (:class:`Quota`)."""
    EXTRACT = "extract"
    """The mode ISAPI calls ``extract``; what it does is not stated."""
    OTHER = "other"
    """A mode this library does not know."""


@coded(READ_WRITE=1, READ_ONLY=2, REDUNDANT=3, OTHER=4)
class DiskAccess(CodedEnum):
    """What a disk is used for."""

    READ_WRITE = "read_write"
    """Recorded on, and read (``RW``)."""
    READ_ONLY = "read_only"
    """Only read: nothing on it is overwritten (``RO``)."""
    REDUNDANT = "redundant"
    """A copy of the recordings of the others (``Redund``)."""
    OTHER = "other"
    """A use this library does not know."""


@coded(UNENCRYPTED=1, ENCRYPTED=2, LOCKED=3, OTHER=4)
class DiskEncryption(CodedEnum):
    """Whether a disk is encrypted."""

    UNENCRYPTED = "unencrypted"
    ENCRYPTED = "encrypted"
    """Encrypted (``encrypted``)."""
    LOCKED = "locked"
    """Encrypted, and the password the device has for it was refused (``verfyFailed``)."""
    OTHER = "other"
    """A state this library does not know."""


@dataclass(frozen=True, slots=True)
class DiskDetails:
    """What a disk is, beyond its state and space (:class:`~aiohikvision.models.system.Disk`)."""

    id: int
    """The disk's number on the device, from 1: that of its ``Disk``."""
    nas: bool
    """Whether it is a network disk; its number is then that of a NAS."""
    type: str | None = None
    """How it is connected, as the device says it: ``SATA``, ``eSATA``, ``NFS``, ``iSCSI``…"""
    model: str | None = None
    """The model of the disk; None when the device does not say."""
    serial: str | None = field(default=None, repr=False)
    """The serial number of the disk; None when the device does not say."""
    access: DiskAccess | None = None
    """What it is used for; None when the device does not say."""
    group: str | None = None
    """The group of disks it is in; None when it is in none."""
    file_system: str | None = None
    """How it is formatted, as the device says it: ``FAT32``, ``EXT4``; None when it does not say."""
    encryption: DiskEncryption | None = None
    """Whether it is encrypted; None when the device does not say."""


@coded(SHORT=1, EXPANDED=2, CONVEYANCE=3)
class SmartTest(CodedEnum):
    """A test a disk runs on itself (SMART)."""

    SHORT = "short"
    """A few minutes."""
    EXPANDED = "expanded"
    """The whole surface: hours on a large disk."""
    CONVEYANCE = "conveyance"
    """For damage in transport."""


@coded(FUNCTIONAL=1, BAD_SECTORS=2, FAULT=3, OTHER=4)
class DiskVerdict(CodedEnum):
    """What the device makes of a disk's SMART values as a whole."""

    FUNCTIONAL = "functional"
    BAD_SECTORS = "bad_sectors"
    """It works, with bad sectors."""
    FAULT = "fault"
    OTHER = "other"
    """A verdict this library does not know."""


@coded(
    OK=1,
    RUNNING=2,
    NOT_TESTED=3,
    ABORTED=4,
    INTERRUPTED=5,
    FAILED=6,
    ELECTRONICS=7,
    SERVO=8,
    READ=9,
    NOT_RECOGNIZED=10,
    OTHER=11,
)
class SmartTestStatus(CodedEnum):
    """How the last test of a disk went."""

    OK = "ok"
    RUNNING = "running"
    """It runs now (``progress``)."""
    NOT_TESTED = "not_tested"
    ABORTED = "aborted"
    """Stopped on purpose."""
    INTERRUPTED = "interrupted"
    """Stopped by a restart."""
    FAILED = "failed"
    ELECTRONICS = "electronics"
    """Failed for the electronics of the disk (``electronic_element_error``)."""
    SERVO = "servo"
    """Failed for what moves the heads (``servo_error``)."""
    READ = "read"
    """Failed reading (``read_failed``)."""
    NOT_RECOGNIZED = "not_recognized"
    """The device does not recognise the disk's answer."""
    OTHER = "other"
    """A status this library does not know, or that the device calls unknown."""


@dataclass(frozen=True, slots=True)
class SmartAttribute:
    """One of the values a disk keeps of its own health."""

    id: str
    """Its number, as the device writes it (``5``: the sectors reallocated)."""
    name: str | None
    """Its name; None when the device gives none."""
    ok: bool | None
    """Whether the device finds it normal; None when it does not say."""
    value: int | None
    """Its value now, normalized by the disk's maker: the higher, the better."""
    worst: int | None
    """The lowest value it had."""
    threshold: int | None
    """The value below which the disk is expected to fail."""
    raw: int | None
    """What was counted: hours, sectors, degrees…"""


@dataclass(frozen=True, slots=True)
class SmartState:
    """The health a disk reports (SMART), and its last test."""

    temperature: int | None = None
    """Its temperature in degrees Celsius; None when the device does not say."""
    power_on_days: int | None = None
    """How many days it has run; None when the device does not say."""
    passed: bool | None = None
    """Whether the disk finds itself healthy; None when the device does not say."""
    verdict: DiskVerdict | None = None
    """What the device makes of it as a whole; None when it does not say."""
    test: SmartTest | None = None
    """The kind of the last test; None when there was none, or of a kind the library does not know."""
    test_status: SmartTestStatus | None = None
    """How the last test went; None when the device does not say."""
    test_percent: int | None = None
    """How far the test is; None when the device does not say."""
    attributes: tuple[SmartAttribute, ...] = ()
    """Each value the disk keeps of its health."""

    @property
    def healthy(self) -> bool | None:
        """Tell whether neither the disk nor the device finds a fault; None when neither says.

        A disk with bad sectors is not healthy.
        """
        says = [self.passed] if self.passed is not None else []
        if self.verdict not in (None, DiskVerdict.OTHER):
            says.append(self.verdict is DiskVerdict.FUNCTIONAL)
        return all(says) if says else None


@coded(NONE=1, RUNNING=2, PAUSED=3, COMPLETE=4, TOO_MANY=5, ABORTED=6, OTHER=7)
class SectorTestStatus(CodedEnum):
    """What the search for bad sectors of a disk does."""

    NONE = "none"
    """It never ran."""
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETE = "complete"
    TOO_MANY = "too_many"
    """It stopped at too many bad sectors (``exceed``)."""
    ABORTED = "aborted"
    OTHER = "other"
    """A status this library does not know."""


@dataclass(frozen=True, slots=True)
class SectorTest:
    """The last search for bad sectors of a disk, or the one that runs."""

    status: SectorTestStatus
    """What it does."""
    whole: bool | None = None
    """Whether it covers the whole disk rather than only its metadata; None when it does not say."""
    first_block: int | None = None
    """The first block tested; None when the device does not say."""
    last_block: int | None = None
    """The last block to test; None when the device does not say."""
    current_block: int | None = None
    """The block it is at; None when the device does not say."""
    bad_blocks: tuple[int, ...] = ()
    """The bad blocks found."""

    @property
    def percent(self) -> int | None:
        """Return how far it is; None when the device does not give its blocks."""
        if self.first_block is None or self.last_block is None or self.current_block is None:
            return None
        blocks = self.last_block - self.first_block
        if blocks <= 0:
            return None
        done = (self.current_block - self.first_block) * _PERCENT // blocks
        return max(0, min(_PERCENT, done))


@coded(VOLUME=1, RATIO=2, OTHER=3)
class QuotaKind(CodedEnum):
    """How the share of a channel is set."""

    VOLUME = "volume"
    """As a size."""
    RATIO = "ratio"
    """As a percentage of the disks."""
    OTHER = "other"
    """In a way this library does not know."""


@dataclass(frozen=True, slots=True)
class Quota:
    """The share of the disks a channel has, in megabytes; None for what the device does not say."""

    channel: int
    """The channel, from 1."""
    kind: QuotaKind | None = None
    """How it is set."""
    video_mb: int | None = None
    """The space for its recordings (``videoQuota``)."""
    video_percent: int | None = None
    """The same, as a percentage of the disks."""
    video_used_mb: int | None = None
    """The space its recordings take (``useVideoQuota``)."""
    video_free_mb: int | None = None
    """The space its recordings have left."""
    picture_mb: int | None = None
    """The space for its pictures (``pictureQuota``)."""
    picture_percent: int | None = None
    """The same, as a percentage of the disks."""
    picture_used_mb: int | None = None
    """The space its pictures take (``usePictureQuota``)."""
    picture_free_mb: int | None = None
    """The space its pictures have left."""
    total_mb: int | None = None
    """The size of the disks."""


@dataclass(frozen=True, slots=True)
class Ssd:
    """A solid state disk the device has beside those it records on."""

    id: int
    """Its number on the device, from 1."""
    name: str | None = None
    """Its name; None when it has none."""
    firmware: str | None = None
    """Its firmware version; None when the device does not say."""


@dataclass(frozen=True, slots=True)
class StoragePolicy:
    """How the device writes on its disks; None for what it does not say."""

    overwrite: bool | None = None
    """Whether new recordings replace the oldest once the disks are full."""
    sleep: bool | None = None
    """Whether the disks not in use are spun down."""
    file_minutes: int | None = None
    """How many minutes a recorded file lasts."""


__all__ = [
    "DiskAccess",
    "DiskDetails",
    "DiskEncryption",
    "DiskVerdict",
    "Quota",
    "QuotaKind",
    "SectorTest",
    "SectorTestStatus",
    "SmartAttribute",
    "SmartState",
    "SmartTest",
    "SmartTestStatus",
    "Ssd",
    "StorageMode",
    "StoragePolicy",
]
