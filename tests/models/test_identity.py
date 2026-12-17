"""Who a device says it is: a door or an indoor station, or a recorder, beyond its ``deviceType``."""

from __future__ import annotations

import pytest

from aiohikvision.models.identity import (
    recorder_model,
    says_alarm_panel,
    says_door_station,
    says_indoor_station,
)


@pytest.mark.parametrize(
    ("device_type", "sub_type", "model", "door", "indoor"),
    [
        # An indoor station that says VIS (Hikvision-Addons #260) is no door station
        ("VIS", "indoor", "DS-KH6320-WTE1", False, True),
        ("VIS", " Indoor ", "DS-0000", False, True),
        # The subDeviceType has the last word over the model
        ("VIS", "doorStation", "DS-KH0000", True, False),
        ("VIS", "villaDoorStation", "DS-KV6113-WPE1(C)", True, False),
        ("DVR", None, "ds-kh6320-wte1", False, True),
        ("EmbeddedNetVIS", None, "REDACTED", True, False),
        ("Talkback", None, "REDACTED", True, False),
        ("IPCamera", None, "DS-2CD2347G3-LIY", False, False),
        (None, None, "Hikvision device", False, False),
    ],
)
def test_an_intercom_by_who_it_says_it_is(
    device_type: str | None, sub_type: str | None, model: str, *, door: bool, indoor: bool
) -> None:
    """Its subDeviceType first, then its model, then its deviceType: an indoor station is no door station."""
    assert says_door_station(device_type, sub_type, model) is door
    assert says_indoor_station(sub_type, model) is indoor


@pytest.mark.parametrize(
    ("model", "recorder"),
    [
        ("DS-7616NI-E2/16P", True),
        ("iDS-7208HUHI-M1/S", True),
        ("IDS-9632NXI-M8R", True),
        ("HWN-2108MH-8P", True),
        ("NVR-104MH-C/4P", True),
        ("ERI-K104-P4", True),
        ("DS-2CD2347G3-LIY", False),
        ("iDS-2CD7146G0-IZS", False),
        (None, False),
    ],
)
def test_a_recorder_by_its_model(model: str | None, *, recorder: bool) -> None:
    """The start of a recorder's model, in any case, Hikvision's and its other brands'."""
    assert recorder_model(model) is recorder


@pytest.mark.parametrize(
    ("device_type", "model", "panel"),
    [
        # The AX PRO and AX Hub of hikaxpro_hacs's issues (#178, #31), and a DS-PHA (#56)
        ("PWA", "DS-PWA64-L-WE", True),
        ("PWA", "DS-PWA32-HG", True),
        ("PHA", "DS-PHA20-P", True),
        # Either says it: the model in any case, the deviceType alone
        (None, "ds-pwa96-m2h-we", True),
        (" pwa ", "REDACTED", True),
        # A recorder, a camera, an indoor station: no panel, though an indoor station has an alarm
        ("NVR", "DS-7608NI-I2/8P", False),
        ("IPCamera", "DS-2CD2347G3-LIY", False),
        ("VIS", "DS-KH6320-WTE1", False),
        # Not a word inside another deviceType
        ("PWAX", "DS-0000", False),
        (None, None, False),
    ],
)
def test_an_alarm_panel_by_who_it_says_it_is(
    device_type: str | None, model: str | None, *, panel: bool
) -> None:
    """Its deviceType (``PWA``, ``PHA``) or the start of its model (``DS-PWA``, ``DS-PHA``)."""
    assert says_alarm_panel(device_type, model) is panel
