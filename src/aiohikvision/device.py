"""A Hikvision device: who it is, what it can do, how it behaves, and its services.

Get one from :meth:`aiohikvision.HikvisionClient.connect`, or from a link of your own with
:meth:`Device.from_link`::

    async with HikvisionClient() as client:
        device = await client.connect("192.0.2.10", "admin", "password")
        print(device.identity.model, device.identity.firmware)  # DS-KD8003-IME1(B) V3.7.3 build 260915
        print(device.capabilities.domains)  # (Domain.STREAMING, Domain.EVENTS, ...)
        print(device.behaviours.talk_packet)  # 40ms

Who the device is and what it can do are read once; its behaviours come from its model and
firmware (:mod:`aiohikvision.behaviours.rules`). One device has one link: two links to one
device would add up their failed logins against its lockout.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, NoReturn

from aiohikvision.behaviours.rules import KNOWN_RULES, Source, resolve
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.models.capabilities import Domain, Support
from aiohikvision.models.identity import says_alarm_panel
from aiohikvision.report import collect_report, coverage
from aiohikvision.services.accounts import Accounts
from aiohikvision.services.alarm_panel import AlarmPanel
from aiohikvision.services.alarm_panel_config import AlarmPanelConfig
from aiohikvision.services.areas import Areas
from aiohikvision.services.counting import Counting, HeatMap, Queues
from aiohikvision.services.detections import Detections
from aiohikvision.services.events import Events
from aiohikvision.services.faces import Faces
from aiohikvision.services.intercom import Intercom
from aiohikvision.services.intercom.biometrics import Biometrics
from aiohikvision.services.intercom.indoor import Indoor
from aiohikvision.services.intercom.plans import Plans
from aiohikvision.services.intercom.readers import Readers
from aiohikvision.services.io import IO
from aiohikvision.services.logs import Logs
from aiohikvision.services.media import Image, Recordings
from aiohikvision.services.network import Network
from aiohikvision.services.overlays import Overlays
from aiohikvision.services.plates import Plates
from aiohikvision.services.privacy import Privacy
from aiohikvision.services.ptz import Ptz
from aiohikvision.services.recorder_cameras import RecorderCameras
from aiohikvision.services.recording import Recorder
from aiohikvision.services.schedules import Schedules
from aiohikvision.services.storage import Storage
from aiohikvision.services.streaming import Streaming
from aiohikvision.services.system import System
from aiohikvision.services.thermal import Thermal
from aiohikvision.uncovered import refuse

_LOGGER = scrubbed_logger(__name__)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable

    from aiohikvision.behaviours import BehaviourPatch, Behaviours
    from aiohikvision.behaviours.rules import Resolved, Rule
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.capabilities import Capabilities
    from aiohikvision.models.identity import Identity
    from aiohikvision.report import CapabilityReport


class Device:
    """A Hikvision device reached over ISAPI."""

    def __init__(
        self,
        link: IsapiLink,
        identity: Identity,
        capabilities: Capabilities,
        resolved: Resolved,
        *,
        rtsp_port: int | None = None,
    ) -> None:
        """Make a device of what was read from it; :meth:`from_link` reads it.

        ``rtsp_port`` replaces the RTSP port the device reports (:class:`Streaming`).
        """
        self.link = link
        self.identity = identity
        self.capabilities = capabilities
        self.resolved = resolved
        self.system = System(link)
        shows_video = capabilities.support(Domain.STREAMING) is Support.PRESENT and not capabilities.implied(
            Domain.STREAMING
        )
        self.streaming = self._service(
            Domain.STREAMING, lambda link: Streaming(link, rtsp_port=rtsp_port, shown=shows_video)
        )
        self.events = self._service(
            Domain.EVENTS, lambda link: Events(link, resolved.behaviours, capabilities)
        )
        self.io = self._service(Domain.IO, IO)
        self.detections = Detections(link, capabilities)
        self.storage = Storage(link)
        self.recorder = Recorder(link)
        self.recorder_cameras = RecorderCameras(link)
        self.recordings = Recordings(link, resolved.behaviours)
        self.image = Image(link)
        self.privacy = Privacy(link)
        self.overlays = Overlays(link)
        self.ptz = self._service(Domain.PTZ, Ptz)
        self.relayed_ptz = Ptz(link, proxy=True)
        self.areas = Areas(link)
        self.schedules = Schedules(link)
        self.counting = Counting(link)
        self.queues = Queues(link)
        self.heat_map = HeatMap(link)
        self.faces = Faces(link)
        self.plates = Plates(link, self.recordings)
        self.thermal = self._service(Domain.THERMAL, Thermal)
        self.network = Network(link)
        self.accounts = Accounts(link)
        self.logs = Logs(link)
        self.plans = self._service(Domain.ACCESS_CONTROL, Plans)
        self.biometrics = self._service(Domain.ACCESS_CONTROL, Biometrics)
        self.readers = self._service(Domain.ACCESS_CONTROL, Readers)
        self.intercom = self._service(Domain.VIDEO_INTERCOM, Intercom)
        # Only a panel: a device whose capabilities are missing has every domain unknown, and
        # _service would give a recorder or an indoor station a panel that answers nothing
        panel = capabilities.support(Domain.ALARM_PANEL) is Support.PRESENT or says_alarm_panel(
            identity.device_type, identity.model
        )
        self.alarm_panel = AlarmPanel(link) if panel else None
        self.alarm_panel_config = AlarmPanelConfig(link) if panel else None
        self.indoor = self._service(Domain.INDOOR_STATION, Indoor)

    def _service[S](self, domain: Domain, service: Callable[[IsapiLink], S]) -> S | None:
        """Return the service of a domain, unless the capabilities say the device has none."""
        return None if self.capabilities.support(domain) is Support.ABSENT else service(self.link)

    @classmethod
    async def from_link(
        cls,
        link: IsapiLink,
        *,
        rules: Iterable[Rule] = (),
        overrides: BehaviourPatch | None = None,
        rtsp_port: int | None = None,
    ) -> Device:
        """Read who the device is and what it can do, and resolve how it behaves.

        ``rules`` are added after :data:`~aiohikvision.behaviours.rules.KNOWN_RULES` (as specific,
        they win); ``overrides`` win over every rule. ``rtsp_port`` replaces the RTSP port the
        device reports.
        """
        system = System(link)
        identity = await system.identity()
        capabilities = await system.capabilities()
        resolved = resolve(identity, (*KNOWN_RULES, *rules), overrides)
        device = cls(link, identity, capabilities, resolved, rtsp_port=rtsp_port)
        _LOGGER.debug("%s", "\n  ".join(device.summary()))
        return device

    def summary(self) -> list[str]:
        """Return how the library recognised the device, in a few lines for a log.

        Who it is; whether it has only CGI, of before ISAPI; the domains it shows and
        how the library covers each; the behaviours that are not the defaults, with what decided
        them and where it was seen.
        """
        identity = self.identity
        lines = [
            f"Recognised {identity.model} {identity.firmware} on {self.link.endpoint.host}"
            f" (type {identity.device_type or '?'}, hardware {identity.hardware or '?'})"
        ]
        if self.link.cgi:
            lines.append("No ISAPI, only CGI: what ISAPI added later is missing")
        if not self.capabilities.tree:
            lines.append(
                "Domains: unknown, the device sent no capabilities: each service asks it,"
                " but the alarm panel (by its model)"
            )
        else:
            covered = coverage(self)
            present = ", ".join(f"{domain} ({covered[domain]})" for domain in self.capabilities.domains)
            absent = ", ".join(
                domain for domain in Domain if self.capabilities.support(domain) is Support.ABSENT
            )
            implied = ", ".join(domain for domain in Domain if self.capabilities.implied(domain))
            asked = f"; implied, asked: {implied}" if implied else ""
            lines.append(f"Domains: {present or 'none'}; absent: {absent or 'none'}{asked}")
        decided = [
            _decision_line(name, getattr(self.behaviours, name), decision.source, decision.rule)
            for name, decision in self.resolved.decisions.items()
            if decision.source is not Source.DEFAULT
        ]
        lines.extend(
            decided
            or ["Behaviours: the defaults, as nothing special was needed so far for this model and firmware"]
        )
        return lines

    @property
    def behaviours(self) -> Behaviours:
        """Return how the device behaves where devices differ."""
        return self.resolved.behaviours

    async def report(self, *, secrets: Iterable[str] = ()) -> CapabilityReport:
        """Return what the device is and answers, anonymized, to send to aiohikvision.

        GET only; the address, the account and the serial are masked, with ``secrets``.
        """
        return await collect_report(self, secrets=secrets)

    def not_yet(self, method: str, path: str) -> NoReturn:
        """Say that a write is not implemented yet: raises ``NotImplementedYet``, and logs it once.

        For the writes of :data:`aiohikvision.uncovered.UNCOVERED`, each with what it does; nothing
        is sent to the device. The message says how to get it. Raises ``ValueError`` for any other
        request: a service of this device implements it, or it is not documented.
        """
        refuse(method, path)

    async def check(self) -> None:
        """Ask the device who it is: raises the fault of a device that is down or refuses us."""
        await self.system.identity()


def _decision_line(name: str, value: object, source: Source, rule: Rule | None) -> str:
    """Return a behaviour that is not the default, with what decided it and where it was seen."""
    if rule is None:
        return f"Behaviour {name}={value}: the caller's override"
    seen = (
        f", seen on {rule.measured.model} {rule.measured.firmware} ({rule.measured.source})"
        if rule.measured
        else ""
    )
    return f"Behaviour {name}={value}: {source} {rule.match.model or 'any model'}{seen}"
