"""The CGI name of each path of ISAPI."""

from __future__ import annotations

import pytest

from aiohikvision.cgi.paths import cgi_path

VIDEO = "/ISAPI/System/Video/inputs/channels/1"


@pytest.mark.parametrize(
    ("path", "name"),
    [
        # Only the prefix goes, whatever the case it was written in
        ("/ISAPI/System/deviceInfo", "/System/deviceInfo"),
        ("/ISAPI/system/DeviceInfo", "/System/deviceInfo"),
        ("/ISAPI/System/reboot", "/System/reboot"),
        ("/ISAPI/System/time/ntpServers/1", "/System/time/ntpServers/1"),
        ("/ISAPI/Streaming/channels", "/Streaming/channels"),
        (
            "/ISAPI/Streaming/channels/101/picture?videoResolutionWidth=640&videoResolutionHeight=480",
            "/Streaming/channels/101/picture?videoResolutionWidth=640&videoResolutionHeight=480",
        ),
        ("/ISAPI/PTZCtrl/channels/1/presets/2/goto", "/PTZCtrl/channels/1/presets/2/goto"),
        ("/ISAPI/Event/triggers", "/Event/triggers"),
        ("/ISAPI/Event/triggers/VMD-1", "/Event/triggers/VMD-1"),
        ("/ISAPI/Event/notification/alertStream", "/Event/notification/alertStream"),
        # Another place
        (f"{VIDEO}/motionDetection", "/MotionDetection/1"),
        ("/ISAPI/System/Video/Inputs/channels/12/motionDetection", "/MotionDetection/12"),
        (f"{VIDEO}/motionDetection/capabilities", "/MotionDetection/1/capabilities"),
        ("/ISAPI/System/IO/outputs/1/trigger", "/IO/outputs/1/trigger"),
        ("/ISAPI/System/Audio/channels", "/Audio/channels"),
        ("/ISAPI/System/Network/interfaces/1/ipAddress", "/Network/interfaces/1/ipAddress"),
        ("/ISAPI/System/Network/mailing", "/Event/notification/mailing"),
        ("/ISAPI/System/Serial/ports/1", "/Serial/ports/1"),
        (f"{VIDEO}/overlays/text/1", "/Video/inputs/channels/1/overlays/text/1"),
        (f"{VIDEO}/overlays/channelNameOverlay", "/Video/inputs/channels/1/overlays/channelNameOverlay"),
        # Another name
        (f"{VIDEO}/tamperDetection", "/Video/inputs/channels/1/shelterAlarm"),
        (f"{VIDEO}/overlays/dateTimeOverlay", "/Video/inputs/channels/1/osdDatetime"),
        (f"{VIDEO}/privacyMask/privacyMaskCap", "/Video/inputs/channels/1/privacyMask/capabilities"),
        (f"{VIDEO}/focus", "/Image/channels/1/Focus"),
        ("/ISAPI/Image/channels/1", "/Image/channels/1"),
        ("/ISAPI/Image/channels/1/capabilities", "/Image/channels/1/capabilities"),
        ("/ISAPI/Image/channels/1/WDR", "/Image/channels/1/WDRExt"),
        ("/ISAPI/Image/channels/1/whiteBalance", "/Image/channels/1/WhiteBlance"),
        ("/ISAPI/System/TwoWayAudio/channels/1/open", "/TwowayAudio/open"),
        ("/ISAPI/System/TwoWayAudio/channels/1/audioData", "/TwowayAudio/sendData"),
        (
            "/ISAPI/System/Network/interfaces/2/wireless/accessPointList",
            "/Network/interfaces/2/detectedWirelessList",
        ),
        ("/ISAPI/Security/adminAccesses/1", "/Security/adminAccess/1"),
        ("/ISAPI/ContentMgmt/Storage", "/System/Storage/volumes"),
        ("/ISAPI/ContentMgmt/Storage/hdd/1/format", "/System/Storage/volumes/1/format"),
        # What CGI does not have keeps its name, also where it begins as one it has
        ("/ISAPI/Event/triggersCap", "/ISAPI/Event/triggersCap"),
        ("/ISAPI/Event/notification/httpHosts", "/ISAPI/Event/notification/httpHosts"),
        ("/ISAPI/System/capabilities", "/ISAPI/System/capabilities"),
        ("/ISAPI/Smart/FieldDetection/1", "/ISAPI/Smart/FieldDetection/1"),
        (
            "/ISAPI/ContentMgmt/Storage/hdd/1/smartTest/config",
            "/ISAPI/ContentMgmt/Storage/hdd/1/smartTest/config",
        ),
        # A path of CGI itself
        ("/Record/schedule", "/Record/schedule"),
    ],
)
def test_the_cgi_name_of_a_path(path: str, name: str) -> None:
    """Most only lose their prefix; some have another place or name; one CGI lacks stays."""
    assert cgi_path(path) == name
