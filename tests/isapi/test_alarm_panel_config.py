"""The configuration of an alarm panel: what is read, and the everyday changes.

No panel was measured: every answer below is made up, with the documented fields, the loose types
panels use (flags and numbers as text), fields left out, and refusals.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime, time, timedelta, timezone
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.models.alarm_panel import PeripheralKind
from aiohikvision.models.alarm_panel_config import (
    ArmFault,
    ArmingOptions,
    ArmProgress,
    ArmStage,
    DetectorConfig,
    FaultChecks,
    Limits,
    MuteSchedule,
    PanelDevice,
    PanelDeviceKind,
    PanelLogEntry,
    PanelOptions,
    PanelPart,
    PanelUser,
    PartitionConfig,
    PartitionTimers,
    Permission,
    SchedulePeriod,
    ZoneConfig,
)
from aiohikvision.models.logs import LogCategory
from aiohikvision.parsers import alarm_panel_config as parse
from aiohikvision.services.alarm_panel_config import LOG_PAGE, AlarmPanelConfig
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
type Answer = dict[str, Any]

BASE = "/ISAPI/SecurityCP/Configuration"
SECRET = "0n1y-in-the-answer"
"""A made-up password and card number: never in a model nor in the log."""

ZONES: Answer = {
    "List": [
        {
            "Zone": {
                "id": 0,
                "enable": True,
                "zoneName": "REDACTED",
                "zoneType": "Delay",
                "detectorType": "magneticContact",
                "subSystemNo": 1,
                "delayTime": 1,
                "stayAwayEnabled": False,
                "chimeEnabled": False,
                "silentEnabled": False,
                "relateDetector": True,
                "detectorSeq": "REDACTED",
                "zoneAttrib": "wireless",
                "checkTime": 4,
                "relay": "1,3",
            }
        },
        {
            "Zone": {
                "id": "1",
                "enable": "true",
                "zoneType": "Timeout",
                "subSystemNo ": "2",
                "delayTime": "entryDelay1",
                "chimeEnabled ": "false",
                "timeout": "30",
                "timeoutType": "tigger",
                "sensitivity": 250,
                "tamperType": "normalClose",
                "zoneAttrib": "wired",
            }
        },
        {"Zone": {"zoneName": "no number"}},
        "not an entry",
    ]
}
PARTITIONS: Answer = {
    "List": [
        {"SubSys": {"id": 1, "enabled": True, "linkageZones": [0, "1", True], "oneKeyArmEnabled": "true"}},
        {"SubSys": {"id": 2, "name": "REDACTED", "enabled": False, "linkageZones": "[2,3]"}},
        {"SubSys": {"id": 3, "linkageZones": 7, "isPublicSubSys": True}},
    ]
}
TIMERS: Answer = {
    "List": [
        {
            "SubSysTime": {
                "id": 1,
                "enteyDelay1": 30,
                "enteyDelay2": 45,
                "exitDelay": "60",
                "permeterDelayTime": 0,
                "sounderTime": 90,
                "autoArmingEnable": True,
                "autoArming": "22:30:00",
                "autoDisarmingEnable": False,
                "autoDisarming": "24:00",
                "lateWarningEnable": True,
                "lateWarning": "09:00",
                "weekendsExceptEnable": True,
                "WeekCfg": [{"dayOfWeek": "Saturday"}, {"dayOfWeek": "Sunday"}, {"dayOfWeek": "x"}, 5],
            }
        },
        {
            "SubSysTime": {
                "id": 2,
                "entryDelay1": 10,
                "autoArmingEnable": "false",
                "autoDisarming": "25:00",
                "lateWarning": "soon",
            }
        },
    ]
}
SIRENS: Answer = {
    "List": [
        {
            "Siren": {
                "id": 1,
                "name": "REDACTED",
                "volume": 3,
                "related": True,
                "seq": "REDACTED",
                "linkage": "alarm,arming",
                "subSystem": [1, 2],
                "LEDEnabled": True,
                "location": "indoor",
                "ArmAndDisarmIndicatorCfg": {"LEDEnabled": True, "buzzerEnabled": True},
                "tamperEnabled": True,
                "buzzEnabled": True,
                "alarmStrobeFlashEnabled": False,
                "sounderAlarmDuration": 90,
            }
        },
        {"Siren": {"id": 2, "related": "false", "volume": "2", "ArmAndDisarmIndicatorCfg": "x"}},
    ]
}
OTHER_DEVICES: dict[PanelDeviceKind, Answer] = {
    PanelDeviceKind.KEYPAD: {
        "List": [
            {
                "Keypad": {
                    "id": 1,
                    "related": True,
                    "name": "REDACTED",
                    "subSystem": [1],
                    "buzzerEnabled": True,
                    "swipingCardEnabled": True,
                    "armByKeyEnabled": False,
                }
            }
        ]
    },
    PanelDeviceKind.REPEATER: {"List": [{"Repeater": {"id": 1, "name": "REDACTED", "related": False}}]},
    PanelDeviceKind.OUTPUT: {
        "List": [
            {
                "Output": {
                    "id": 0,
                    "name": "REDACTED",
                    "related": True,
                    "linkage": ["alarm", " ", "manualCtrl"],
                    "durationConstOutputEnable": False,
                    "duration": 5,
                }
            }
        ]
    },
    PanelDeviceKind.OUTPUT_MODULE: {"List": [{"OutputModule": {"id": 0, "related": True}}]},
    PanelDeviceKind.CARD_READER: {
        "List": [{"CardReader": {"id": 1, "enabled": True, "buzzerEnabled": "true", "LEDEnabled": False}}]
    },
    PanelDeviceKind.EXTENSION_MODULE: {"List": [{"ExtensionModule": {"id": 1, "name": "REDACTED"}}]},
    PanelDeviceKind.REMOTE: {
        "List": [
            {
                "RemoteCtrl": {
                    "id": 1,
                    "enabled": True,
                    "seq": "REDACTED",
                    "name": "REDACTED",
                    "right": ["awayArming", "disarming", "mutePA"],
                    "subSystem": [1],
                    "relatedNetUserName": "REDACTED",
                }
            },
            {"RemoteCtrl": {"id": 2, "enabled": False, "right": 5}},
        ]
    },
    PanelDeviceKind.CARD: {
        "List": [
            {
                "Card": {
                    "id": 1,
                    "enabled": True,
                    "seq": SECRET,
                    "name": "REDACTED",
                    "armEnabled": "true",
                    "disarmEnabled": False,
                    "cardType": "operateCard",
                }
            },
            {"Card": {"id": 2, "enabled": True, "armEnabled": True, "disarmEnabled": True}},
            {"Card": {"id": 3, "enabled": True}},
        ]
    },
}
OPTIONS: Answer = {
    "Manage": {
        "sysVolume": 7,
        "wordVoiceEnabled": True,
        "disArmAndClearAlarmVoicePrompt": "true",
        "mandatoryArmEnabled": False,
        "tamperLinkageAlarmEnabled": True,
        "oneKeyLockEnabled": False,
        "autoUpgrade": False,
    }
}
ARMING_OPTIONS: Answer = {
    "AdvancedParameter": {
        "armProcessEnabled": True,
        "preventionOfArm": ["tamperEvident", "offline"],
        "armWithFault": ["offline"],
        "armIndicatorLightAlwaysOnEnabled": False,
        "armFaultTipsEnabled": True,
        "preAlarmEnabled": True,
        "delayTime": 15,
    }
}


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Yield a session for the links of a test."""
    async with aiohttp.ClientSession() as client:
        yield client


async def config_of(serve: Serve, session: aiohttp.ClientSession, fake: FakeIsapiDevice) -> AlarmPanelConfig:
    """Return the configuration service on a link to a fake panel."""
    server = await serve(fake)
    return AlarmPanelConfig(
        IsapiLink(session, Endpoint("127.0.0.1", server.port), fake.username, fake.password)
    )


def panel(answers: dict[str, Answer] | None = None) -> FakeIsapiDevice:
    """Return a fake panel with these documents, by path; it keeps what is written to an entry or a document."""
    fake = FakeIsapiDevice("camera_noio")
    for path, answer in (answers or {}).items():
        serve_document(fake, path, json.loads(json.dumps(answer)))
    return fake


def serve_document(fake: FakeIsapiDevice, path: str, document: Answer) -> None:
    """Answer a document at a path, and take its writes: of an entry at ``path/<id>``, or of it all."""

    def whole(method: str, body: str) -> web.Response:
        if method == "PUT":
            document.clear()
            document.update(json.loads(body))
        return web.json_response(document)

    fake.responders[path] = whole
    for position, item in enumerate(document.get("List", [])):
        if isinstance(item, dict):
            (entry,) = item.values()
            fake.responders[f"{path}/{entry.get('id')}"] = replacer(document["List"], position)


def replacer(entries: list[Any], position: int) -> Callable[[str, str], web.Response]:
    """Return a responder that keeps what an entry of a list is written as."""

    def keep(method: str, body: str) -> web.Response:
        assert method == "PUT"
        entries[position] = json.loads(body)
        return web.json_response({"statusCode": 1, "subStatusCode": "ok"})

    return keep


def written(fake: FakeIsapiDevice) -> list[tuple[str, Any]]:
    """Return what was written: the path and the document."""
    return [(path, json.loads(body)) for method, path, body in fake.writes if method == "PUT"]


# -------------------------------------------------------------------- reads


async def test_the_zones(serve: Serve, session: aiohttp.ClientSession) -> None:
    config = await config_of(serve, session, panel({f"{BASE}/zones": ZONES}))
    door, wired = await config.zones()  # the entry without a number, and what is no entry, left out
    assert door == ZoneConfig(
        0,
        name="REDACTED",
        enabled=True,
        zone_type="Delay",
        detector="magneticContact",
        linked=True,
        wireless=True,
        partition=1,
        delay=1,
        stay_bypass=False,
        chime=False,
        silent=False,
        offline_after=4,
    )
    # Flags and numbers as text, keys with spaces
    assert wired == ZoneConfig(
        1,
        enabled=True,
        zone_type="Timeout",
        wireless=False,
        partition=2,
        delay=1,
        chime=False,
        sensitivity=250,
        timeout=30,
        timeout_type="tigger",
        tamper_contact="normalClose",
    )


async def test_the_detectors_with_settings(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Each type at its own path; a panel without one still gives the others, and is asked once for it."""
    fake = panel(
        {
            f"{BASE}/magneticContact": {
                "List": [
                    {"MagneticContact": {"zoneNo": 0, "LEDEnabled": True, "sensitivityLevel": "middle"}},
                    {"MagneticContact": {"checkEnabled": "false"}},
                ]
            },
            f"{BASE}/pircam/zone": {
                "List": [{"pircam": {"zoneNo": 3, "LEDEnable": False, "sensitivityLevel": "antiPet"}}]
            },
        }
    )
    config = await config_of(serve, session, fake)
    assert await config.detectors() == (
        DetectorConfig("magneticContact", 0, "middle", led=True),
        DetectorConfig("magneticContact", self_test=False),
        DetectorConfig("pircam", 3, "antiPet", led=False),
    )


async def test_the_partitions_and_their_timers(serve: Serve, session: aiohttp.ClientSession) -> None:
    config = await config_of(
        serve, session, panel({f"{BASE}/subSys": PARTITIONS, f"{BASE}/subSysTime": TIMERS})
    )
    assert await config.partitions() == (
        PartitionConfig(1, enabled=True, zones=(0, 1), one_key_arming=True),
        PartitionConfig(2, "REDACTED", enabled=False, zones=(2, 3)),
        PartitionConfig(3, public=True),
    )
    assert await config.timers() == (
        PartitionTimers(
            1,
            entry_delay_1=30,
            entry_delay_2=45,
            exit_delay=60,
            perimeter_delay=0,
            siren_duration=90,
            auto_arm=True,
            auto_arm_at=time(22, 30),
            auto_disarm=False,
            auto_disarm_at=time(0, 0),
            late_warning=True,
            late_warning_at=time(9, 0),
            days_off=True,
            skipped_days=(6, 7),
        ),
        # The other spelling of a delay; times that are none
        PartitionTimers(2, entry_delay_1=10, auto_arm=False),
    )


async def test_every_kind_of_device(serve: Serve, session: aiohttp.ClientSession) -> None:
    paths = {kind: parse.RESOURCES[kind].path for kind in PanelDeviceKind}
    fake = panel(
        {
            paths[PanelDeviceKind.SIREN]: SIRENS,
            **{paths[kind]: answer for kind, answer in OTHER_DEVICES.items()},
        }
    )
    config = await config_of(serve, session, fake)
    devices = await config.devices()
    by_kind = {kind: [device for device in devices if device.kind is kind] for kind in PanelDeviceKind}
    assert by_kind[PanelDeviceKind.SIREN] == [
        PanelDevice(
            PanelDeviceKind.SIREN,
            1,
            "REDACTED",
            linked=True,
            partitions=(1, 2),
            volume=3,
            duration=90,
            triggers=("alarm", "arming"),
            led=True,
            buzzer=True,
            strobe=False,
            arming_beep=True,
            arming_light=True,
            tamper=True,
            location="indoor",
        ),
        PanelDevice(PanelDeviceKind.SIREN, 2, linked=False, volume=2),
    ]
    (keypad,) = by_kind[PanelDeviceKind.KEYPAD]
    assert (keypad.buzzer, keypad.card_swiping, keypad.function_keys) == (True, True, False)
    (output,) = by_kind[PanelDeviceKind.OUTPUT]
    assert (output.id, output.duration, output.continuous, output.triggers) == (
        0,
        5,
        False,
        ("alarm", "manualCtrl"),
    )
    (reader,) = by_kind[PanelDeviceKind.CARD_READER]
    assert (reader.enabled, reader.buzzer, reader.led, reader.partitions) == (True, True, False, None)
    assert [len(by_kind[kind]) for kind in PanelDeviceKind] == [2, 1, 1, 1, 1, 1, 1, 2, 3]
    only = await config.devices(PanelDeviceKind.REPEATER, PanelDeviceKind.KEYPAD)
    assert [device.kind for device in only] == [PanelDeviceKind.REPEATER, PanelDeviceKind.KEYPAD]


async def test_what_remotes_and_cards_may_do(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Their permissions and their user; a card's number is never kept."""
    kinds = (PanelDeviceKind.REMOTE, PanelDeviceKind.CARD)
    config = await config_of(
        serve, session, panel({parse.RESOURCES[kind].path: OTHER_DEVICES[kind] for kind in kinds})
    )
    remote, unknown, arms_only, both, untold = await config.devices(*kinds)
    assert remote.permissions == (Permission.ARM_AWAY, Permission.DISARM, Permission.OTHER)
    assert (remote.user, remote.partitions) == ("REDACTED", (1,))
    assert unknown.permissions is None
    assert (arms_only.permissions, arms_only.card_type) == ((Permission.ARM,), "operateCard")
    assert both.permissions == (Permission.ARM, Permission.DISARM)
    assert untold.permissions is None
    assert SECRET not in repr(arms_only)


async def test_the_users_without_their_passwords(
    serve: Serve, session: aiohttp.ClientSession, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    users: Answer = {
        "List": [
            {
                "UserCfg": {
                    "id": 1,
                    "userName": "REDACTED",
                    "password": SECRET,
                    "keypadPassword": SECRET,
                    "messageSendEnabled": True,
                    "bypassEnabled": "false",
                    "duressEnabled": False,
                }
            },
            {"UserCfg": {"id": 2}},
        ]
    }
    config = await config_of(serve, session, panel({f"{BASE}/users": users}))
    found = await config.users()
    assert found == (
        PanelUser(1, "REDACTED", may_bypass=False, notified=True, duress=False),
        PanelUser(2),
    )
    assert SECRET not in repr(found)
    assert SECRET not in caplog.text


async def test_the_schedules(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = panel(
        {
            f"{BASE}/armSchedule": {
                "Schedule": {
                    "TimeBlockList": [
                        {
                            "TimeBlock": {
                                "dayOfWeek": 1,
                                "TimeRange": {"beginTime": "00:00", "endTime": "24:00"},
                            }
                        },
                        {"TimeBlock": {"dayOfWeek": "7"}},
                        {"TimeBlock": {"dayOfWeek": 8}},
                        {"TimeBlock": {}},
                    ]
                }
            },
            f"{BASE}/muteVoicePlanCFG": {
                "MuteVoicePlanCFG": {
                    "enable": True,
                    "WeekPlanCfg": [
                        {
                            "week": "Friday",
                            "id": 1,
                            "enable": True,
                            "TimeSegment": {"beginTime": "22:00", "endTime": "23:00"},
                        },
                        "not a period",
                    ],
                }
            },
        }
    )
    config = await config_of(serve, session, fake)
    assert await config.arming_schedule() == (SchedulePeriod(1, "00:00", "24:00"), SchedulePeriod(7))
    assert await config.mute_schedule() == MuteSchedule(
        enabled=True, periods=(SchedulePeriod(5, "22:00", "23:00", enabled=True),)
    )
    assert parse.parse_mute_schedule({"MuteVoicePlanCFG": {"enable": False}}) == MuteSchedule(enabled=False)


async def test_the_options(serve: Serve, session: aiohttp.ClientSession) -> None:
    checks = {
        "FaultCheckParameter": {"LANDetectionEnabled": True, "ipcDetectEnabled": "x", "ACcheckTime": 10}
    }
    fake = panel(
        {
            f"{BASE}/systemManage": OPTIONS,
            f"{BASE}/advanceCfg": ARMING_OPTIONS,
            f"{BASE}/faultCheckCfg": checks,
        }
    )
    config = await config_of(serve, session, fake)
    assert await config.options() == PanelOptions(
        volume=7,
        voice_prompts=True,
        faults_on_disarm=True,
        forced_arming=False,
        tamper_alarm=True,
        lock_button=False,
        auto_upgrade=False,
    )
    assert await config.arming_options() == ArmingOptions(
        checks=True,
        checked_faults=("tamperEvident", "offline"),
        accepted_faults=("offline",),
        tells_faults=True,
        light_stays_on=False,
        early_alarm=True,
        early_alarm_delay=15,
    )
    assert await config.fault_checks() == FaultChecks(wired_network=True, mains_after=10)


async def test_a_panel_without_any_of_it(serve: Serve, session: aiohttp.ClientSession) -> None:
    config = await config_of(serve, session, panel())
    assert await config.zones() == ()
    assert await config.detectors() == ()
    assert await config.partitions() == ()
    assert await config.timers() == ()
    assert await config.devices() == ()
    assert await config.users() == ()
    assert await config.arming_schedule() == ()
    assert await config.mute_schedule() is None
    assert await config.options() is None
    assert await config.arming_options() is None
    assert await config.fault_checks() is None
    assert await config.limits(PanelPart.ZONE) == {}
    assert await config.arm_progress() == ()


@pytest.mark.parametrize("document", [None, [], "text", {"List": "x", "Manage": "x"}])
def test_an_answer_of_another_shape_says_nothing(document: object) -> None:
    assert parse.parse_zone_configs(document) == ()
    assert parse.parse_options(document) is None
    assert parse.parse_limits(document, parse.RESOURCES[PanelPart.OPTIONS]) == {}
    assert parse.parse_arm_schedule(document) == ()
    assert parse.parse_log(document) == parse.LogPage((), 0, more=False)


async def test_what_a_setting_takes(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = panel(
        {
            f"{BASE}/wirelessSiren/capabilities": {
                "SirenCap": {
                    "name": {"@min": 1, "@max": "32"},
                    "volume": {"@min": 0, "@max": 3},
                    "linkage": {"@opt": ["alarm", "zone"]},
                    "ArmAndDisarmIndicatorCfg": {"buzzerEnabled": {"@opt": [True, False]}},
                }
            },
            f"{BASE}/zones/capabilities": {
                "WiredZonesCap": {"delayTime": {"@opt": "1, 2"}, "chimeEnabled": "true,false"}
            },
            f"{BASE}/systemManage/capabilities": {"ManageCap": {"wordVoiceEnabled": True}},
            f"{BASE}/card/capabilities": {"CardCap": {"armEnabled": {"@opt": "true,false"}}},
        }
    )
    config = await config_of(serve, session, fake)
    assert await config.limits(PanelDeviceKind.SIREN) == {
        "name": Limits(1, 32),
        "volume": Limits(0, 3),
        "triggers": Limits(options=("alarm", "zone")),
        "arming_beep": Limits(options=("true", "false")),
    }
    assert await config.limits(PanelPart.ZONE) == {
        "delay": Limits(options=("1", "2")),
        "chime": Limits(options=("true", "false")),
    }
    assert await config.limits(PanelPart.OPTIONS) == {"voice_prompts": Limits()}
    assert await config.limits(PanelDeviceKind.CARD) == {}  # permissions are no single setting


async def test_how_an_arming_went(serve: Serve, session: aiohttp.ClientSession) -> None:
    answer = {
        "ArmStatusList": [
            {"ArmStatus": {"id": 1, "name": "REDACTED", "status": "arming", "exitDelayTime": 30}},
            {
                "ArmStatus": {
                    "id": 2,
                    "status": "armFailed",
                    "SysFault": {
                        "FaultList": [
                            {"Fault": {"id": 1, "info": "wirelessSirenOffline", "List": [{"id": 1}, 5]}},
                            {"Fault": {"id": 2, "info": "ACLoss"}},
                            {"Fault": {"id": 3}},
                        ]
                    },
                    "FaultList": [
                        {
                            "Fault": {
                                "id": 1,
                                "type": "shortCircuit",
                                "ZoneList": [{"Zone": {"id": 4}}, {"Zone": {}}],
                            }
                        }
                    ],
                }
            },
            {"ArmStatus": {"id": 3, "status": "halfArmed"}},
            {"ArmStatus": {"status": "armed"}},
        ]
    }
    fake = panel({f"{BASE}/subSys": PARTITIONS, "/ISAPI/SecurityCP/status/armStatus": answer})
    config = await config_of(serve, session, fake)
    progress = await config.arm_progress(1, 2, 3)
    assert progress == (
        ArmProgress(1, "REDACTED", ArmStage.ARMING, 30),
        ArmProgress(
            2,
            stage=ArmStage.FAILED,
            panel_faults=(ArmFault("wirelessSirenOffline", (1,)), ArmFault("ACLoss")),
            zone_faults=(ArmFault("shortCircuit", (4,)),),
        ),
        ArmProgress(3, stage=ArmStage.OTHER),
    )
    assert await config.arm_progress() == progress  # every partition not out of use: 1 and 3
    asked = [json.loads(body) for method, path, body in fake.writes if method == "POST"]
    assert asked == [
        {"SubSysList": [{"SubSys": {"id": 1}}, {"SubSys": {"id": 2}}, {"SubSys": {"id": 3}}]},
        {"SubSysList": [{"SubSys": {"id": 1}}, {"SubSys": {"id": 3}}]},
    ]


# ---------------------------------------------------------------------- log

START = datetime(2026, 1, 1, tzinfo=UTC)
END = datetime(2026, 1, 2, 12, 30, 5, 999, tzinfo=timezone(timedelta(hours=1)))


def log_item(meta: str = "log.hikvision.com/Operation/guard", **fields: Any) -> Answer:
    """Return an entry of the log as a panel sends it."""
    return {"searchMatchItem": {"logDescriptor": {"metaId": meta, **fields}}}


async def test_the_log_a_page_at_a_time(serve: Serve, session: aiohttp.ClientSession) -> None:
    pages = [
        {
            "responseStatusStrg": "MORE",
            "matchList": [
                log_item(
                    startDateTime="2026-01-01T10:31:26+01:00",
                    userName="REDACTED",
                    ipAddress="192.0.2.7",
                    object="network",
                    params="1",
                    attachInfo="x",
                ),
                log_item("log.hikvision.com/Infomation/BackupInfo", startDateTime="yesterday"),
            ],
        },
        {"responseStatusStrg": "OK", "matchList": [log_item("log.hikvision.com/Party"), log_item("")]},
    ]
    fake = panel()
    replies = iter(pages)
    fake.responders["/ISAPI/SecurityCP/Log/search"] = lambda method, body: web.json_response(
        {"SearchResult": next(replies)}
    )
    config = await config_of(serve, session, fake)
    entries = await config.log(START, END)
    assert entries == (
        PanelLogEntry(
            datetime(2026, 1, 1, 9, 31, 26, tzinfo=UTC),
            LogCategory.OPERATION,
            "guard",
            "network",
            "REDACTED",
            "192.0.2.7",
            "1",
            "x",
        ),
        PanelLogEntry(None, LogCategory.INFORMATION, "BackupInfo"),
        PanelLogEntry(None, LogCategory.OTHER, None),
        PanelLogEntry(None, LogCategory.OTHER, None),
    )
    first, second = (json.loads(body)["SearchDescription"] for _, _, body in fake.writes)
    end = "2026-01-02T12:30:05+01:00"
    assert first["timeSpanList"] == [
        {"timeSpan": {"startTime": "2026-01-01T00:00:00+00:00", "endTime": end, "endTIme": end}}
    ]
    assert (first["metaID"], first["searchResultPostion"], first["maxResults"]) == (
        "log.hikvision.com",
        0,
        LOG_PAGE,
    )
    assert (second["searchID"], second["searchResultPostion"]) == (first["searchID"], 2)


async def test_the_log_up_to_a_limit(serve: Serve, session: aiohttp.ClientSession) -> None:
    """A class of entries only; a panel that sends more than asked for is cut, an empty page ends it."""
    fake = panel()
    page: dict[str, Any] = {"responseStatusStrg": "MORE", "matchList": [log_item()] * 4}
    fake.responders["/ISAPI/SecurityCP/Log/search"] = lambda method, body: web.json_response(
        {"SearchResult": page}
    )
    config = await config_of(serve, session, fake)
    assert len(await config.log(START, END, category=LogCategory.ALARM, limit=6)) == 6
    queries = [json.loads(body)["SearchDescription"] for _, _, body in fake.writes]
    assert [(query["metaID"], query["maxResults"]) for query in queries] == [
        ("log.hikvision.com/Alarm", 6),
        ("log.hikvision.com/Alarm", 2),
    ]
    page["matchList"] = []
    assert await config.log(START, END) == ()
    assert len(fake.writes) == 3


async def test_a_panel_without_a_log(serve: Serve, session: aiohttp.ClientSession) -> None:
    """None to search is an empty log; a search it refuses, or answers with something else, raises."""
    fake = panel()
    path = "/ISAPI/SecurityCP/Log/search"
    refusal = {"statusCode": 4, "subStatusCode": "notSupport"}
    fake.responders[path] = lambda method, body: web.json_response(refusal, status=403)
    config = await config_of(serve, session, fake)
    assert await config.log(START, END) == ()
    refusal["subStatusCode"] = "badParameters"
    fake.responders[path] = lambda method, body: web.json_response(refusal, status=400)
    with pytest.raises(DeviceRejected):
        await config.log(START, END)
    fake.responders[path] = lambda method, body: web.Response(text="<html>")
    with pytest.raises(NotIsapi):
        await config.log(START, END)


# ------------------------------------------------------------------ changes


async def test_changing_a_zone(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Only what is asked changes; the rest of the entry goes back as it came."""
    fake = panel({f"{BASE}/zones": ZONES})
    config = await config_of(serve, session, fake)
    door, _ = await config.zones()
    changed = await config.change_zone(door, name="Front", enabled=False, delay=2, chime=True)
    assert (changed.name, changed.enabled, changed.delay, changed.chime) == ("Front", False, 2, True)
    assert written(fake) == [
        (
            f"{BASE}/zones/0?format=json",
            {
                "Zone": {
                    **ZONES["List"][0]["Zone"],
                    "zoneName": "Front",
                    "enable": False,
                    "delayTime": 2,
                    "chimeEnabled": True,
                }
            },
        )
    ]


async def test_a_value_is_written_as_the_panel_writes_it(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    """Text stays text, and a key keeps its spaces."""
    fake = panel({f"{BASE}/zones": ZONES, f"{BASE}/wirelessSiren": SIRENS})
    config = await config_of(serve, session, fake)
    await config.change_zone(1, enabled=False, delay=2, chime=True)
    (_, body), *_ = written(fake)
    assert (body["Zone"]["enable"], body["Zone"]["delayTime"], body["Zone"]["chimeEnabled "]) == (
        "false",
        "entryDelay2",
        "true",
    )
    changed = await config.change_device(PanelDevice(PanelDeviceKind.SIREN, 2), volume=10)
    assert changed.volume == 10
    assert written(fake)[-1][1]["Siren"]["volume"] == "10"


async def test_nothing_is_written_for_what_is_so_already(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    fake = panel({f"{BASE}/zones": ZONES})
    config = await config_of(serve, session, fake)
    assert (await config.change_zone(1, enabled=True, chime=False)).enabled is True
    assert (await config.change_zone(0)).name == "REDACTED"
    assert written(fake) == []


async def test_changing_a_partition(serve: Serve, session: aiohttp.ClientSession) -> None:
    """One whose panel keeps no name with the rest has none to change."""
    fake = panel({f"{BASE}/subSys": PARTITIONS})
    config = await config_of(serve, session, fake)
    first, second, _ = await config.partitions()
    assert await config.change_partition(second, name="Garage", enabled=True) == PartitionConfig(
        2, "Garage", enabled=True, zones=(2, 3)
    )
    with pytest.raises(Unsupported, match="SubSys has no name"):
        await config.change_partition(first, name="House", enabled=False)
    with pytest.raises(Unsupported, match="has no SubSys 9"):
        await config.change_partition(9, enabled=False)
    assert [path for path, _ in written(fake)] == [f"{BASE}/subSys/2?format=json"]


async def test_changing_the_timers(serve: Serve, session: aiohttp.ClientSession) -> None:
    """Times keep the panel's format; the hour is added where it was left out."""
    fake = panel({f"{BASE}/subSysTime": TIMERS})
    config = await config_of(serve, session, fake)
    changed = await config.change_timers(
        1, entry_delay_1=20, entry_delay_2=25, exit_delay=40, siren_duration=60, auto_arm_at=time(23, 15)
    )
    assert (changed.entry_delay_1, changed.exit_delay, changed.auto_arm_at) == (20, 40, time(23, 15))
    other = await config.change_timers(
        PartitionConfig(2), entry_delay_1=15, auto_arm=True, auto_arm_at=time(21)
    )
    assert (other.entry_delay_1, other.auto_arm, other.auto_arm_at) == (15, True, time(21))
    (_, first), (_, second) = written(fake)
    assert first["SubSysTime"] == {
        **TIMERS["List"][0]["SubSysTime"],
        "enteyDelay1": 20,
        "enteyDelay2": 25,
        "exitDelay": "40",
        "sounderTime": 60,
        "autoArming": "23:15:00",
    }
    assert second["SubSysTime"] == {
        **TIMERS["List"][1]["SubSysTime"],
        "entryDelay1": 15,
        "autoArmingEnable": "true",
        "autoArming": "21:00",
    }


async def test_changing_a_device(serve: Serve, session: aiohttp.ClientSession) -> None:
    cards = parse.RESOURCES[PanelDeviceKind.CARD].path
    fake = panel({f"{BASE}/wirelessSiren": SIRENS, cards: OTHER_DEVICES[PanelDeviceKind.CARD]})
    config = await config_of(serve, session, fake)
    siren, _ = await config.devices(PanelDeviceKind.SIREN)
    quiet = await config.change_device(
        siren, name="Hall", volume=1, duration=60, led=False, arming_beep=False, arming_light=False
    )
    assert (quiet.name, quiet.volume, quiet.duration, quiet.led) == ("Hall", 1, 60, False)
    assert (quiet.arming_beep, quiet.arming_light, quiet.strobe) == (False, False, False)
    lost = await config.change_device(PanelDevice(PanelDeviceKind.CARD, 1), enabled=False)
    assert lost.enabled is False
    assert [path for path, _ in written(fake)] == [
        f"{BASE}/wirelessSiren/1?format=json",
        f"{BASE}/card/1?format=json",
    ]


@pytest.mark.parametrize(
    ("kind", "change"),
    [
        (PanelDeviceKind.SIREN, {"buzzer": False}),
        (PanelDeviceKind.SIREN, {"enabled": False}),
        (PanelDeviceKind.OUTPUT, {"duration": 600}),
        (PanelDeviceKind.REPEATER, {"led": False}),
        (PanelDeviceKind.KEYPAD, {"name": "Hall", "volume": 1}),
    ],
)
async def test_what_is_not_changed_of_a_device(
    serve: Serve, session: aiohttp.ClientSession, kind: PanelDeviceKind, change: dict[str, Any]
) -> None:
    fake = panel()
    config = await config_of(serve, session, fake)
    with pytest.raises(Unsupported, match="is not changed here"):
        await config.change_device(PanelDevice(kind, 1), **change)
    assert fake.requests == []


async def test_changing_the_panels_options(serve: Serve, session: aiohttp.ClientSession) -> None:
    fake = panel({f"{BASE}/systemManage": OPTIONS, f"{BASE}/advanceCfg": ARMING_OPTIONS})
    config = await config_of(serve, session, fake)
    await config.change_options(volume=3, voice_prompts=False, faults_on_disarm=False)
    await config.keep_arming_light(on=True)
    assert written(fake) == [
        (
            f"{BASE}/systemManage?format=json",
            {
                "Manage": {
                    **OPTIONS["Manage"],
                    "sysVolume": 3,
                    "wordVoiceEnabled": False,
                    "disArmAndClearAlarmVoicePrompt": "false",
                }
            },
        ),
        (
            f"{BASE}/advanceCfg?format=json",
            {
                "AdvancedParameter": {
                    **ARMING_OPTIONS["AdvancedParameter"],
                    "armIndicatorLightAlwaysOnEnabled": True,
                }
            },
        ),
    ]


async def test_a_change_the_panel_does_not_keep(serve: Serve, session: aiohttp.ClientSession) -> None:
    """It answers OK and keeps the old value: the field is named, never what it holds."""
    fake = panel({f"{BASE}/zones": ZONES, f"{BASE}/systemManage": OPTIONS})
    fake.responders[f"{BASE}/zones/0"] = lambda method, body: web.json_response({"statusCode": 1})
    config = await config_of(serve, session, fake)
    with pytest.raises(VerifyMismatch) as kept:
        await config.change_zone(0, name="Front")
    assert kept.value.element == "zoneName"
    assert "Front" not in str(kept.value)
    assert "REDACTED" not in str(kept.value)


async def test_a_change_the_panel_refuses_or_does_not_know(
    serve: Serve, session: aiohttp.ClientSession
) -> None:
    fake = panel({f"{BASE}/zones": ZONES})
    refusal = {"statusCode": 6, "subStatusCode": "badParameters"}
    fake.responders[f"{BASE}/zones/0"] = lambda method, body: web.json_response(refusal, status=400)
    config = await config_of(serve, session, fake)
    with pytest.raises(DeviceRejected) as refused:
        await config.change_zone(0, delay=9)
    assert refused.value.sub_status == "badParameters"
    with pytest.raises(Unsupported):  # a panel without the resource
        await config.change_options(volume=3)
    fake.responders[f"{BASE}/systemManage"] = lambda method, body: web.json_response({})
    with pytest.raises(Unsupported, match=r"systemManage has no Manage$"):
        await config.change_options(volume=3)


def test_the_kinds_the_panels_state_has_too() -> None:
    """A device is the same kind, with the same code, in the configuration and in the state.

    A transmitter is in the state only: its code is none of the configuration's.
    """
    for kind in set(PeripheralKind) - {PeripheralKind.TRANSMITTER}:
        assert PanelDeviceKind(kind.value).code == kind.code
    assert PeripheralKind.TRANSMITTER.code not in {kind.code for kind in PanelDeviceKind}
    assert set(parse.RESOURCES) == {*PanelPart, *PanelDeviceKind}
