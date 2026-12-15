"""What a video intercom takes in each of its settings: its capability documents, read one way.

Every setting of ``/ISAPI/VideoIntercom/`` has a document of its capabilities: the range of a
number, the length of a text, the options of a choice. :func:`read_limits` reads any of them::

    limits = await read_limits(device.link, IntercomSetting.BUTTON, 1)
    limits["callNumber"].maximum  # 9999
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING

from aiohikvision.parsers.ids import seg
from aiohikvision.parsers.intercom import parse_limits

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.intercom import FieldLimits


class IntercomSetting(StrEnum):
    """A setting or a command of a video intercom, by the path of its capabilities.

    Those with ``{number}`` are asked of one button, sub module or lift.
    """

    AUTO_SYNC = "Configuration/autoSync/capabilities?format=json"
    BACKLIGHT = "SubModuleBacklight/capabilities?format=json"
    BUTTON = "keyCfg/{number}/capabilities"
    BUTTON_HOLIDAY_GROUPS = "keyCfg/holidayGroup/capabilities?format=json"
    BUTTON_HOLIDAY_PLANS = "keyCfg/holidayPlan/capabilities?format=json"
    BUTTON_TEMPLATES = "keyCfg/planTemplate/capabilities?format=json"
    BUTTON_WEEK_PLANS = "keyCfg/weekPlan/capabilities?format=json"
    BUTTONS = "keyCfg/capabilities"
    CALL_CAMERA = "streamSwitch/capabilities?format=json"
    CALL_PRIORITY = "callPriority/capabilities?format=json"
    CALL_SIGNAL = "callSignal/capabilities?format=json"
    CALL_STATUS = "callStatus/capabilities?format=json"
    CALL_TIMES = "operationTime/capabilities"
    CALLER = "callerInfo/capabilities?format=json"
    CLOUD_CALLS = "callCfg/capabilities?format=json"
    DOOR_PASSWORDS = "PrivilegePasswordCfg/capabilities?format=json"
    INTERCOM_PASSWORD = "passwordAuthentication/capabilities"  # noqa: S105  # a path
    LIFT_CALL = "callElevator/capabilities"
    LIFT_CONTROL = "Elevators/{number}/ControlCfg/capabilities?format=json"
    LINKS = "relatedDeviceAddress/capabilities"
    MODULE_PICTURE = "SubModuleMgr/GetSubModulePicture/capabilities?format=json"
    NAMETAGS = "SubModules/{number}/CallCfg/capabilities?format=json"
    PHONE_BOOK = "PhoneNumberRecords/capabilities?format=json"
    PRIVATE_SIP = "deviceCommunication/capabilities?format=json"
    PROTOCOL = "IntercomProtocolType/capabilities"
    REMOTE_DOOR = "remoteOpenDoor/capabilities"
    RINGBACK = "ringBackTone/capabilities?format=json"
    RINGS = "ring/capabilities"
    STATION_NUMBER = "deviceId/capabilities"
    SUB_MODULE = "SubModules/{number}/Configurations/capabilities?format=json"
    SUB_MODULES = "SubModules/capabilities?format=json"
    VOICE = "Configurations/voice/capabilities?format=json"
    WORK_MODE = "workMode/capabilities"

    def path(self, number: int | None = None) -> str:
        """Return the path of the document; ``ValueError`` when it needs a number and has none."""
        if ("{number}" in self.value) is not (number is not None):
            msg = f"{self.name} is asked {'of one, by its number' if number is None else 'without a number'}"
            raise ValueError(msg)
        return "/ISAPI/VideoIntercom/" + self.value.format(number=seg(str(number)))


async def read_limits(
    link: IsapiLink, setting: IntercomSetting, number: int | None = None
) -> dict[str, FieldLimits] | None:
    """Read what the device takes in each field of a setting, by its name; None when it does not say.

    A field within another is named by its path (``ServerAddressList/id``).
    """
    document = await link.read_text(setting.path(number), optional=True)
    return None if document is None else parse_limits(document) or None


__all__ = ["IntercomSetting", "read_limits"]
