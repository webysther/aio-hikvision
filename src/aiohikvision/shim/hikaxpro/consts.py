"""The names of hikaxpro's ``consts`` that its users read: the paths of an AX PRO, and the methods."""

from __future__ import annotations

from typing import Final


class Endpoints:
    """The paths of the panel; ``{}`` is an area, or an output."""

    Session_Capabilities: Final = "/ISAPI/Security/sessionLogin/capabilities?username="
    Session_Login: Final = "/ISAPI/Security/sessionLogin"
    Session_Logout: Final = "/ISAPI/Security/sessionLogout"
    Alarm_Disarm: Final = "/ISAPI/SecurityCP/control/disarm/{}"
    Alarm_ArmAway: Final = "/ISAPI/SecurityCP/control/arm/{}?ways=away"
    Alarm_ArmHome: Final = "/ISAPI/SecurityCP/control/arm/{}?ways=stay"
    SubSystemStatus: Final = "/ISAPI/SecurityCP/status/subSystems"
    AlertStream: Final = "/ISAPI/Event/notification/alertStream"
    DetectorConfig: Final = "/ISAPI/SecurityCP/BasicParam/DetectorCfg"
    DetectorConfigCap: Final = "/ISAPI/SecurityCP/BasicParam/DetectorCfg/capabilities"
    Caps: Final = "/ISAPI/SecurityCP/capabilities"
    CheckResultCap: Final = "/ISAPI/SecurityCP/CheckResult/capabilities"
    CheckResult: Final = "/ISAPI/SecurityCP/CheckResult"
    ConfCap: Final = "/ISAPI/SecurityCP/Configuration/capabilities"
    ZonesConfig: Final = "/ISAPI/SecurityCP/Configuration/zones"
    DeviceTime: Final = "/ISAPI/SecurityCP/Configuration/deviceTime"
    EventRecordCap: Final = "/ISAPI/SecurityCP/Configuration/eventRecord/channels/2/capabilities"
    EventRecord: Final = "/ISAPI/SecurityCP/Configuration/eventRecord/channels/1"
    FaultCheck: Final = "/ISAPI/SecurityCP/Configuration/faultCheckCfg"
    GlassBreakDetector: Final = "/ISAPI/SecurityCP/Configuration/glassBreakDetector/zone/5"
    MagneticContact: Final = "/ISAPI/SecurityCP/Configuration/magneticContact/zone/0"
    PublicSubSystem: Final = "/ISAPI/SecurityCP/Configuration/publicSubSys"
    ZonesCap: Final = "/ISAPI/SecurityCP/Configuration/zones/capabilities"
    Zones: Final = "/ISAPI/SecurityCP/Configuration/zones/"
    ArmStatus: Final = "/ISAPI/SecurityCP/status/armStatus"
    StatusCap: Final = "/ISAPI/SecurityCP/status/capabilities"
    HostStatus: Final = "/ISAPI/SecurityCP/status/host"
    PeripheralsStatus: Final = "/ISAPI/SecurityCP/status/exDevStatus"
    ZoneStatus: Final = "/ISAPI/SecurityCP/status/zones"
    BypassZone: Final = "/ISAPI/SecurityCP/control/bypass/"
    RecoverBypassZone: Final = "/ISAPI/SecurityCP/control/Recoverbypass/"
    InterfaceInfo: Final = "/ISAPI/System/Network/interfaces"
    AreaArmStatus: Final = "/ISAPI/SecurityCP/status/armStatus"
    SirenStatus: Final = "/ISAPI/SecurityCP/status/sirenStatus"
    RepeaterStatus: Final = "/ISAPI/SecurityCP/status/repeaterStatus"
    KeypadStatus: Final = "/ISAPI/SecurityCP/status/keypadStatus"
    OutputStatus: Final = "/ISAPI/SecurityCP/status/outputStatus"
    BatteriesStatus: Final = "/ISAPI/SecurityCP/status/batteries"
    HostCapabilities: Final = "/ISAPI/SecurityCP/control/capabilities"
    SystemDeviceInfo: Final = "/ISAPI/System/deviceInfo"
    OutputConfig: Final = "/ISAPI/SecurityCP/Configuration/outputs"
    SirensConfig: Final = "/ISAPI/SecurityCP/Configuration/wirelessSiren"
    OutputControl: Final = "/ISAPI/SecurityCP/control/outputs/{}"


class Method:
    """The methods of HTTP."""

    GET: Final = "GET"
    POST: Final = "POST"
    PUT: Final = "PUT"
    DELETE: Final = "DELETE"
