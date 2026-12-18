"""A device seen from a browser, as ESPHome's ``web_server`` shows one (``aiohikvision[api]``).

``python -m aiohikvision api <host>`` serves a page with what the library reads of a device, each as
an entity of a table (its name, its state, and a control for what can be changed), next to the log of
the library as it works: each request, each event. The page is the one of ESPHome's ``web_server``
(``esphome-webserver``, version 2, MIT), which reads its entities and its log from ``/events``
(server-sent events) and changes one with ``POST /<domain>/<name>/<action>``: this module answers
those, so the page runs as it does on an ESP. ``/report`` gives the device's anonymized report, and
``/log`` the log of the session, both to attach to an issue.

Started without a device, the page asks for its address and account first (``/connect``). Changes
are refused unless the server was started with ``allow_writes``: an entity that changes the device
says so in the log instead.
"""

from __future__ import annotations

import asyncio
import contextlib
import ipaddress
import itertools
import json
import logging
import re
from collections import Counter, deque
from collections.abc import Awaitable, Callable, Mapping
from contextvars import ContextVar
from dataclasses import dataclass, field
from enum import StrEnum
from html import escape
from typing import TYPE_CHECKING, Any, Final

import yarl
from aiohttp import web

from aiohikvision._uncovered_table import FLAGS, PRODUCT_LINES, WRITES
from aiohikvision.errors import HikvisionError, MissingExtra
from aiohikvision.generic import TRUE_WORDS, Element, covered, elements, is_status, place, resource_of
from aiohikvision.generic import Kind as GenericKind
from aiohikvision.generic import write as generic_write
from aiohikvision.isapi.wire.anonymize import Anonymizer
from aiohikvision.isapi.wire.faults import BadCredentials, LockedOut, detail
from aiohikvision.isapi.wire.link import as_written
from aiohikvision.models.io import PortKind
from aiohikvision.models.settings import SettingKind
from aiohikvision.models.streaming import StreamId
from aiohikvision.patterns.hikvision import Connecting, Kind
from aiohikvision.probe import (
    STREAM_SCAN_SECONDS,
    Protocol,
    announced,
    announcements,
    cgi_report,
    is_capabilities,
    known_by,
    profile_of,
    read_one,
    read_stream,
    reading,
    rtsp_report,
    scan_targets,
)
from aiohikvision.report import NEVER_READ, REPORT_PATHS
from aiohikvision.services.settings import (
    DOOR_STATION_SOURCES,
    PICTURE_SOURCES,
    SOURCES,
    Setting,
    Settings,
    source_of,
)

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Coroutine
    from contextlib import AbstractAsyncContextManager

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.events import EventSource
    from aiohikvision.models.io import Port
    from aiohikvision.models.settings import SettingValue
    from aiohikvision.patterns.hikvision import Hikvision

type Handler = Callable[[web.Request], Awaitable[web.StreamResponse]]
type Action = Callable[[str, Mapping[str, str]], Awaitable[None]]
"""Runs an action of an entity: its name (``set``, ``turn_on``, ``press``) and its parameters."""

_LOGGER = logging.getLogger(__name__)
_SCANNING: ContextVar[Page | None] = ContextVar("scanning", default=None)
"""The page whose scan runs in this task: its "Only log answered" keeps the library's lines of each
request out of the log."""
LIBRARY_LOGGER: Final = "aiohikvision"
"""The logger whose records the page shows: the library's, every module of it."""
CDN_PAGE: Final = "https://oi.esphome.io/v2/www.js"
"""The page of ESPHome's ``web_server`` version 2, as ESPHome publishes it: used when no copy of it
was built next to the server (``www``)."""
PING_SECONDS: Final = 10.0
"""How often the page is told the server is alive: its heart beats at each ping."""
REFRESH_SECONDS: Final = 30.0
"""How often the states read from the device (settings, inputs, outputs) are read again."""
LOG_LINES: Final = 5000
"""How many lines of the log ``/log`` keeps: the newest, of a session of a few hours."""
LEVELS: Final = {
    logging.ERROR: ("\033[1;31m", "E"),
    logging.WARNING: ("\033[0;33m", "W"),
    logging.INFO: ("\033[0;32m", "I"),
    logging.DEBUG: ("\033[0;36m", "D"),
}
"""The colour and letter of each level, as ESPHome writes a line of its log (the page reads them)."""
RESET: Final = "\033[0m"
SCAN_DELAY_MS: Final = 500
"""Milliseconds between two requests of a scan, until the page's slider changes it: the most it offers.
A device answers a scan of some 1,500 paths in about 13 minutes this way, instead of being asked one
after the other as fast as it answers."""
SCAN_DELAY_RANGE_MS: Final = (100, 500)
"""The fewest and the most milliseconds the slider offers: 100 ms still leaves a device a tenth of a
second between two requests (a whole scan in under 3 minutes of pauses), 500 ms is the gentle default."""
SCAN_DELAY_STEP_MS: Final = 10
"""The slider's step: finer than 10 ms changes nothing a device notices."""
PRODUCT_LINES_OF: Final[Mapping[Kind, frozenset[str]]] = {
    Kind.CAMERA: frozenset(
        {
            "General",
            "Intelligent Analysis",
            "Thermal",
            "Facial",
            "ANPR",
            "Traffic",
            "Heat Map Application",
            "People Counting",
            "Queue Management",
            "Metadata",
        }
    ),
    Kind.RECORDER: frozenset(
        {
            "General",
            "Intelligent Analysis",
            "Thermal",
            "Facial",
            "ANPR",
            "Heat Map Application",
            "People Counting",
            "Queue Management",
            "Metadata",
        }
    ),
    Kind.DOOR_STATION: frozenset({"General", "Video Intercom", "Person-Based Access Control"}),
    Kind.INDOOR_STATION: frozenset({"General", "Video Intercom", "Security Control"}),
}
"""The lines of products whose documented paths a kind of device is expected to answer: ``General`` for
every device, then its own (a recorder finds its cameras' detections through their channels; a door
station is an access controller too, an indoor station an alarm panel). Another kind
(:attr:`Kind.OTHER`) has none: its scan reads every path."""
ACTS: Final = (
    "reboot",
    "factoryreset",
    "shutdown",
    "activate",
    "challenge",
    "updatefirmware",
    "onlineupgrade",
    "eaglefocusing",
    "ptzctrl",
    "/search",
    "download",
    "audiodata",
    "alertstream",
)
"""Words (in lower case) of the paths a scan never reads: their GET acts (restarts, resets, moves, calibrates)
or opens a stream that does not end."""
PRIVATE: Final = tuple(word for word in NEVER_READ if word not in ACTS)
"""Words of the paths whose answer is personal data or a secret: a scan reads them, to know whether the
device has them, but keeps only how they answered, never what."""
_PLACEHOLDER: Final = re.compile(r"<[^>]+>")


class Scope(StrEnum):
    """What a scan reads of the paths of its category."""

    PATHS = "paths"
    """Each one."""
    CAPABILITIES = "capabilities"
    """Only the capability documents, which say what the device has."""
    ANNOUNCED = "announced"
    """The capability documents, then the paths their flags announce and those no flag is known for."""


@dataclass(slots=True)
class Entity:
    """A row of the page's table: what ESPHome calls an entity, of one of its domains."""

    domain: str
    """``text_sensor``, ``binary_sensor``, ``sensor``, ``switch``, ``number``, ``select``, ``text`` or
    ``button``: the page draws its control by it."""
    name: str
    """Its name, which the page shows and puts in the path of its actions."""
    state: str = ""
    """What the page shows as its state."""
    value: Any = None
    """Its value, for the control of a number, a choice or a text."""
    extra: dict[str, Any] = field(default_factory=dict)
    """What the control needs: ``option`` of a choice, ``min_value`` and ``max_value`` of a number."""
    action: Action | None = None
    """Runs its actions; None for an entity that only shows."""
    writes: bool = True
    """Whether its actions change the device (all but those of the server itself)."""
    group: str = ""
    """The table the page draws it in: ``tool`` what maps the device (the protocol, the scans, the
    checks), above the device's; ``map`` what "Map every resource" made of its resources
    (:mod:`aiohikvision.generic`), below them; empty, the device's own as the library shows it."""

    @property
    def path(self) -> str:
        """Its id, as the page finds it among the others: ``<domain>/<name>``."""
        return f"{self.domain}/{self.name}"

    def payload(self) -> dict[str, Any]:
        """Return what a ``state`` event says of it, as ESPHome writes one."""
        return {
            "name_id": self.path,
            "domain": self.domain,
            "name": self.name,
            "state": self.state,
            "value": self.value,
            **({"group": self.group} if self.group else {}),
            **self.extra,
        }


def entity_name(text: str) -> str:
    """Return a name the page can put in a path: no slash, the first letter upper case."""
    cleaned = text.replace("/", "-").replace("_", " ").strip()
    return cleaned[:1].upper() + cleaned[1:]


def log_line(record: logging.LogRecord) -> str:
    """Return a record as a line of ESPHome's log: ``<colour>[I][module:line]: message<reset>``."""
    colour, letter = LEVELS.get(record.levelno, LEVELS[logging.DEBUG])
    module = record.name.rsplit(".", 1)[-1]
    message = record.getMessage()
    if record.exc_info and record.exc_info[1] is not None:
        message = f"{message} ({type(record.exc_info[1]).__name__}: {record.exc_info[1]})"
    return f"{colour}[{letter}][{module}:{record.lineno}]: {message}{RESET}"


class LogStream(logging.Handler):
    """Hands each line of the library's log to the pages open, and keeps the newest for ``/log``."""

    def __init__(self) -> None:
        """Keep no line yet, and tell no page."""
        super().__init__(logging.DEBUG)
        self.lines: deque[str] = deque(maxlen=LOG_LINES)
        self.listeners: set[Callable[[str], None]] = set()

    def emit(self, record: logging.LogRecord) -> None:
        """Keep a record's line and tell every page; within a quiet scan, only the page's own lines."""
        scanning = _SCANNING.get()
        if scanning is not None and scanning.only_log_answered and record.name != __name__:
            return
        try:
            line = log_line(record)
        except Exception:  # noqa: BLE001 - logging never breaks the server
            return
        self.lines.append(line)
        for listener in tuple(self.listeners):
            listener(line)

    def text(self) -> str:
        """Return the lines kept, without their colours."""
        return "\n".join(line[len(LEVELS[logging.DEBUG][0]) : -len(RESET)] for line in self.lines) + "\n"


class Page:
    """The entities of one device, their states kept up to date, and the pages that show them."""

    def __init__(
        self,
        hik: Hikvision,
        *,
        allow_writes: bool,
        sdk: bool,
        reopen: Callable[[bool], Connecting],
        cloud: Callable[[str], AbstractAsyncContextManager[Hikvision]] | None = None,
        allow_generic_writes: bool = False,
        map_on_start: bool = True,
    ) -> None:
        """Show ``hik``; its changes are refused unless ``allow_writes``.

        Its settings are the library's; below them, what "Map every resource" makes of the device's
        resources (:mod:`aiohikvision.generic`), mapped once at the start unless not ``map_on_start``.
        Of those, the elements the library's settings show change with ``allow_writes``; the others
        only with ``allow_generic_writes`` too, an experiment.

        ``sdk`` says whether ``hik`` came through port 8000; ``reopen`` connects to the same device the
        other way, and ``cloud`` through Hikvision's cloud by its serial number (None without an account
        of the Hik-Connect app), for the report and the scan of another protocol.
        """
        self.hik = hik
        self.allow_writes = allow_writes
        self.allow_generic_writes = allow_generic_writes and allow_writes
        self.sdk = sdk
        self.reopen = reopen
        self.cloud = cloud
        self.protocol = Protocol.ISAPI
        """The protocol the report, the profile and the scans go through."""
        self.scan_protocol = Protocol.ISAPI
        """The protocol the last scan went through."""
        self.only_log_answered = True
        """Whether a scan logs only the paths that answered, not the library's line of each request."""
        self.log_documents = False
        """Whether a scan logs each document that answered, anonymized as the scan's file keeps it."""
        self.log_reading = False
        """Whether a scan logs how each document that answered reads, and which modules of the library
        read its path."""
        self.entities: dict[str, Entity] = {}
        self._settings: dict[str, tuple[Settings, Setting, SettingValue | None]] = {}
        self.listeners: set[Callable[[str, str], None]] = set()
        self.scan: dict[str, dict[str, Any]] = {}
        """What each path of the last scan answered: its outcome, and its document when not private."""
        self.divergences: dict[str, list[str]] = {}
        """The paths of the last scan whose capabilities and answers disagree, by how."""
        self.scan_delay_ms = SCAN_DELAY_MS
        """Milliseconds between two requests of a scan; a change counts from the next request."""
        self.scan_kind = hik.kind
        """The kind of device whose paths "Scan the category's GETs" reads: the one the device seems."""
        self._scanning: asyncio.Task[None] | None = None
        self._checking: asyncio.Task[None] | None = None
        self._tasks: set[asyncio.Task[None]] = set()
        self._adding_tools = False
        """Whether the entities added now are tools (:attr:`Entity.group`)."""
        self._mapped: dict[str, Element] = {}
        """The element of each entity the map made, by its path, as last read: what a change writes."""
        self._resources: dict[str, str | None] = {}
        """The capabilities of each resource the map read, None for a status: what a reading again needs."""
        self.map_on_start = map_on_start

    @property
    def config(self) -> dict[str, Any]:
        """Say what the page shows above its table: the device, and what the server offers."""
        hik = self.hik
        return {
            "title": " ".join(str(part) for part in (hik.model, hik.firmware) if part),
            "comment": f"{hik.kind.value}, changes {self._changes()}",
            "ota": True,  # the section of the report, in place of ESPHome's update
            "log": True,
            "lang": "en",
        }

    def add(self, entity: Entity) -> Entity:
        """Add an entity, and show it on every page open."""
        if self._adding_tools:
            entity.group = "tool"
        self.entities[entity.path] = entity
        self.tell("state", json.dumps(entity.payload()))
        return entity

    def mark(self, entity: Entity, error: str | None) -> None:
        """Show whether an entity's last check failed (its row red, the error over it), when that changed."""
        failed, said = error is not None, error or ""
        if (entity.extra.get("failed", False), entity.extra.get("error", "")) == (failed, said):
            return
        entity.extra["failed"], entity.extra["error"] = failed, said
        self.tell("state", json.dumps(entity.payload()))

    def update(self, entity: Entity, state: str, value: Any = None) -> None:  # noqa: ANN401 - any JSON
        """Change what an entity shows, and tell the pages when it changed."""
        if (entity.state, entity.value) == (state, value):
            return
        entity.state, entity.value = state, value
        self.tell("state", json.dumps(entity.payload()))

    def tell(self, event: str, data: str) -> None:
        """Send an event to every page open."""
        for listener in tuple(self.listeners):
            listener(event, data)

    async def start(self) -> None:
        """Read what the device offers, make its entities, and keep their states up to date."""
        hik = self.hik
        # The report and the scan first: the page lists the entities in the order they come, and they are
        # what a person sent to the page comes for
        self._adding_tools = True
        self._add_protocol()
        self._add_scan()
        self._add_quiet()
        self._add_checks()
        self._adding_tools = False
        for label, text in (
            ("Model", hik.model),
            ("Serial number", hik.serial),
            ("Firmware", str(hik.firmware or "")),
            ("Kind", hik.kind.value),
        ):
            self.add(Entity("text_sensor", label, text or ""))
        await self._add_ports()
        await self._add_doors()
        await self._add_settings()
        self._add_events()
        self._show_total()
        if self.map_on_start:
            self._run_check(self._map)
        self._spawn(self._refresh_forever())

    async def stop(self) -> None:
        """Stop keeping the states up to date."""
        for task in tuple(self._tasks):
            task.cancel()
        for task in tuple(self._tasks):
            with contextlib.suppress(asyncio.CancelledError):
                await task

    def _spawn(self, work: Coroutine[Any, Any, None]) -> None:
        task = asyncio.create_task(work)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _add_ports(self) -> None:
        """Show each input as a binary sensor, and each output as a switch."""
        door = self.hik.door_station
        uses = {each.number: each.use for each in door.info.inputs} if door is not None else {}
        for port in self.hik.ports:
            name = entity_name(port.name or f"{port.kind.value} {port.id}")
            if port.kind is PortKind.INPUT and port.id in uses:
                # A door station does not say whether an input is on: what it is wired as, instead
                self.add(Entity("text_sensor", name, uses[port.id].value.replace("_", " ")))
                continue
            if port.kind is PortKind.INPUT:
                self.add(Entity("binary_sensor", name))
                continue

            async def switch(action: str, _: Mapping[str, str], port: Port = port) -> None:
                await self.hik.set_output(port, on=action == "turn_on")

            self.add(Entity("switch", name, action=switch))  # its state once read: none until then
        await self._read_ports()

    async def _read_ports(self) -> None:
        for port, on in (await self.hik.io_states()).items():
            entity = self.entities.get(_port_path(port))
            if entity is not None:
                self.update(entity, "ON" if on else "OFF")

    async def _add_doors(self) -> None:
        """Add a button that opens each door of a door station."""
        door = self.hik.door_station
        if door is None:
            return
        for number in door.info.doors:

            async def press(_: str, __: Mapping[str, str], number: int = number) -> None:
                await door.open_door(number)

            self.add(Entity("button", f"Open door {number}", action=press))

    async def _add_settings(self) -> None:
        """Each setting the device offers, as the control of its kind."""
        hik = self.hik
        if hik.door_station is not None:
            settings = hik.door_station.settings
            offered = await hik.door_station.read_settings()
        else:
            settings = Settings(hik.device.link)
            channels = tuple(str(camera.channel) for camera in hik.cameras)
            offered = await settings.offered(dict.fromkeys(SOURCES, channels)) if channels else ()
        repeated = {key for key, count in Counter(setting.key for setting in offered).items() if count > 1}
        for setting in offered:
            name = entity_name(setting.key + (f" {setting.channel}" if setting.key in repeated else ""))
            entity = self.add(self._setting_entity(setting, name))
            self._settings[entity.path] = (settings, setting, None)
        await self._read_settings()

    def _setting_entity(self, setting: Setting, name: str) -> Entity:
        kind, capability = setting.spec.kind, setting.capability
        extra: dict[str, Any]

        async def change(action: str, params: Mapping[str, str]) -> None:
            await self._write_setting(f"{domain}/{name}", action, params)

        if kind is SettingKind.SWITCH:
            domain, extra = "switch", {}
        elif kind is SettingKind.NUMBER:
            domain = "number"
            extra = {"min_value": capability.minimum, "max_value": capability.maximum, "step": 1}
        elif kind is SettingKind.TEXT:
            domain, extra = "text", {"min_length": capability.minimum, "max_length": capability.maximum}
        else:
            domain, extra = "select", {"option": list(capability.options)}
        return Entity(domain, name, extra=extra, action=change)

    async def _write_setting(self, path: str, action: str, params: Mapping[str, str]) -> None:
        settings, setting, current = self._settings[path]
        kind = setting.spec.kind
        value: bool | int | str
        if kind is SettingKind.SWITCH:
            value = action == "turn_on" if action != "toggle" else self.entities[path].state != "ON"
        elif kind is SettingKind.NUMBER:
            value = int(float(params["value"]))
        elif kind is SettingKind.TEXT:
            value = params["value"]
        else:
            value = params["option"]
        await settings.write(setting, value, current=current)
        await self._read_settings()

    async def _read_settings(self) -> None:
        by_settings: dict[int, tuple[Settings, list[tuple[str, Setting]]]] = {}
        for path, (settings, setting, _) in self._settings.items():
            by_settings.setdefault(id(settings), (settings, []))[1].append((path, setting))
        for settings, paths in by_settings.values():
            values = await settings.values(tuple(setting for _, setting in paths))
            for path, setting in paths:
                current = values.get(setting.ref)
                self._settings[path] = (settings, setting, current)
                if current is not None:
                    self._show_setting(path, current)

    def _show_setting(self, path: str, current: SettingValue) -> None:
        """Show a setting's value as read, and keep it to write the same element."""
        settings, setting, _ = self._settings[path]
        self._settings[path] = (settings, setting, current)
        read = setting.read(current)
        entity = self.entities[path]
        if setting.spec.kind is SettingKind.SWITCH:
            self.update(entity, "ON" if read else "OFF")
        else:
            self.update(entity, "" if read is None else str(read), read)

    def _add_events(self) -> None:
        """Each event the device notifies as a binary sensor, its changes in the log too."""
        events = self.hik.events
        if events is None:
            return
        for source in events.sources:
            entity = self.add(Entity("binary_sensor", entity_name(f"event {source}"), "OFF"))

            def changed(source: EventSource = source, entity: Entity = entity) -> None:
                state = events.state(source)
                shown = "ON" if state.active else "OFF"
                if shown == entity.state:
                    return  # the stream connected or dropped: the event did not change
                self.update(entity, shown)
                target = f" ({state.target})" if state.target else ""
                _LOGGER.info("event %s %s%s", source, shown.lower(), target)

            events.subscribe(changed, source)
        self._spawn(events.run())

    async def _refresh_forever(self) -> None:
        while True:
            await asyncio.sleep(REFRESH_SECONDS)
            try:
                await self._read_ports()
                await self._read_settings()
                if self._checking is None or self._checking.done():  # a map or a check reads them now
                    await self._read_mapped()
            except HikvisionError:
                _LOGGER.warning("the device could not be read again", exc_info=True)

    def anonymizer(self) -> Anonymizer:
        """Return what masks the device's address, account, serial number and MAC, as its report does."""
        device = self.hik.device
        identity = device.identity
        return Anonymizer(
            (*device.link.secrets, identity.serial, identity.mac or "", identity.device_id or "")
        )

    def _anonymizer_for(self, hik: Hikvision) -> Anonymizer:
        """Return the page's anonymizer, masking the account of another connection to the device too."""
        device = self.hik.device
        identity = device.identity
        secrets = (*device.link.secrets, *hik.device.link.secrets)
        return Anonymizer((*secrets, identity.serial, identity.mac or "", identity.device_id or ""))

    def _add_protocol(self) -> None:
        """Add the choice of the protocol of the report, the profile and the scans: ISAPI at first."""

        async def choose(_: str, params: Mapping[str, str]) -> None:
            self.protocol = Protocol(params["option"])
            self.update(self.entities["select/Protocol"], params["option"], params["option"])
            self._show_total()

        chosen = self.protocol.value
        options = {"option": [each.value for each in Protocol]}
        self.add(Entity("select", "Protocol", chosen, chosen, options, action=choose, writes=False))

    @contextlib.asynccontextmanager
    async def _connection(self, protocol: Protocol) -> AsyncIterator[Hikvision]:
        """Give the device as a protocol reaches it: the page's own connection, or another opened for it.

        CGI and RTSP go with HTTP; the cloud needs an account of the Hik-Connect app.
        """
        if protocol is Protocol.CLOUD:
            if self.cloud is None:
                message = (
                    "no account of the Hik-Connect app was given (the connection page, --cloud-username)"
                )
                raise HikvisionError(message)
            async with self.cloud(self.hik.serial or "") as hik:
                yield hik
            return
        through_sdk = protocol.through_sdk
        if through_sdk == self.sdk:
            yield self.hik
            return
        async with self.reopen(through_sdk) as other:
            yield other

    async def report(self, protocol: Protocol) -> str:
        """Return the anonymized report of a protocol, as JSON."""
        async with self._connection(protocol) as hik:
            with as_written():  # what the protocol answers, without the link's turn to the other
                if protocol.cgi:
                    return json.dumps(await cgi_report(hik, self._anonymizer_for(hik), protocol), indent=1)
                if protocol is Protocol.RTSP:
                    return json.dumps(await rtsp_report(hik, self._anonymizer_for(hik)), indent=1)
                return (await hik.report()).to_json()

    def _targets(self, kind: Kind | None, paths: tuple[str, ...] | None = None) -> tuple[str, ...]:
        """Return what a scan reads through the protocol chosen: those paths, else a kind's (None: all)."""
        channels = tuple(camera.channel for camera in self.hik.cameras)
        return scan_targets(self.protocol, scan_paths(kind) if paths is None else paths, channels)

    def _show_total(self) -> None:
        """Show how much a scan would read through the protocol chosen, while none runs."""
        if self._scanning is not None and not self._scanning.done():
            return
        paths = scan_paths(self.scan_kind)
        category, every = len(self._targets(self.scan_kind)), len(self._targets(None))
        capabilities = len(self._targets(self.scan_kind, tuple(filter(is_capabilities, paths))))
        self.update(
            self.entities["text_sensor/Scan"],
            f"not run: {category} for the {category_name(self.scan_kind)} ({capabilities} capabilities),"
            f" {every} for every GET, through {self.protocol.value}",
        )

    def _add_scan(self) -> None:
        """Add what scans the documented paths with GET: every one or a category's, its delay, stop, progress.

        The category comes chosen as the kind the device seems; another (``other``: every path) may be
        chosen when the device seems what it is not.
        """
        categories = {category_name(each): each for each in Kind}

        def starter(scope: Scope, *, every: bool = False) -> Action:
            """Start a scan of the category chosen when it starts, or of ``every`` path."""

            async def start(_: str, __: Mapping[str, str]) -> None:
                if self._scanning is None or self._scanning.done():
                    kind = None if every else self.scan_kind
                    self._scanning = asyncio.create_task(self._scan(kind, scope))
                    self._tasks.add(self._scanning)
                    self._scanning.add_done_callback(self._tasks.discard)

            return start

        async def stop(_: str, __: Mapping[str, str]) -> None:
            if self._scanning is not None:
                self._scanning.cancel()

        async def set_delay(_: str, params: Mapping[str, str]) -> None:
            fewest, most = SCAN_DELAY_RANGE_MS
            milliseconds = int(float(params["value"]))
            if not fewest <= milliseconds <= most:
                message = f"the delay is from {fewest} to {most} ms"
                raise ValueError(message)
            self.scan_delay_ms = milliseconds
            self.update(self.entities["number/Scan delay (ms)"], str(milliseconds), milliseconds)

        async def choose(_: str, params: Mapping[str, str]) -> None:
            self.scan_kind = categories[params["option"]]
            self.update(self.entities["select/Scan category"], params["option"], params["option"])
            self._show_total()

        # A scan only reads, and what it reads is the server's own choice: allowed whether changes are or not
        chosen = category_name(self.scan_kind)
        self.add(
            Entity(
                "button", "Scan every documented GET", action=starter(Scope.PATHS, every=True), writes=False
            )
        )
        self.add(
            Entity(
                "select",
                "Scan category",
                chosen,
                chosen,
                {"option": list(categories)},
                action=choose,
                writes=False,
            )
        )
        for name, scope in (
            ("Scan the category's GETs", Scope.PATHS),
            ("Scan the category's capabilities", Scope.CAPABILITIES),
            ("Scan what the capabilities announce", Scope.ANNOUNCED),
        ):
            self.add(Entity("button", name, action=starter(scope), writes=False))
        self.add(Entity("button", "Stop the scan", action=stop, writes=False))
        fewest, most = SCAN_DELAY_RANGE_MS
        self.add(
            Entity(
                "number",
                "Scan delay (ms)",
                str(self.scan_delay_ms),
                self.scan_delay_ms,
                {"min_value": fewest, "max_value": most, "step": SCAN_DELAY_STEP_MS},
                action=set_delay,
                writes=False,
            )
        )
        self.add(Entity("text_sensor", "Scan", "not run"))

    def _add_quiet(self) -> None:
        """Add the switches of what a scan logs: only what answered (on at first), documents, readings."""
        for name, attribute in (
            ("Only log answered", "only_log_answered"),
            ("Log each document", "log_documents"),
            ("Log how it is read", "log_reading"),
        ):
            self.add(
                Entity(
                    "switch",
                    name,
                    "ON" if getattr(self, attribute) else "OFF",
                    action=self._switcher(name, attribute),
                    writes=False,
                )
            )

    def _switcher(self, name: str, attribute: str) -> Action:
        """Return the action of a switch of the page itself, which turns one of its attributes."""

        async def switch(action: str, _: Mapping[str, str]) -> None:
            on = action == "turn_on" if action != "toggle" else not getattr(self, attribute)
            setattr(self, attribute, on)
            self.update(self.entities[f"switch/{name}"], "ON" if on else "OFF")

        return switch

    def _add_checks(self) -> None:
        """Add the buttons that map, check the entities, and map the library's other settings."""

        def starter(work: Callable[[], Coroutine[Any, Any, None]]) -> Action:
            async def start(_: str, __: Mapping[str, str]) -> None:
                self._run_check(work)

            return start

        # They only read: allowed whether changes are or not
        self.add(Entity("button", "Map every resource", action=starter(self._map), writes=False))
        self.add(Entity("text_sensor", "Map", "not run"))
        self.add(Entity("button", "Check the mapped entities", action=starter(self._check), writes=False))
        self.add(
            Entity("button", "Map the library's other settings", action=starter(self._map_more), writes=False)
        )
        self.add(Entity("text_sensor", "Check", "not run"))

    def _run_check(self, work: Callable[[], Coroutine[Any, Any, None]]) -> None:
        """Run a map or a check, unless one runs already: both read the device one request at a time."""
        if self._checking is None or self._checking.done():
            self._checking = asyncio.create_task(work())
            self._tasks.add(self._checking)
            self._checking.add_done_callback(self._tasks.discard)

    async def _check(self) -> None:
        """Read again each setting, resource and port of the tables, one at a time; paint red what fails."""
        progress = self.entities["text_sensor/Check"]
        counts = [0, 0]  # checked, failed

        def counted(entity: Entity, error: str | None) -> None:
            counts[0] += 1
            counts[1] += error is not None
            self.mark(entity, error)
            if error is not None:
                _LOGGER.warning("check: %s failed: %s", entity.name, error)
            self.update(progress, f"{counts[0]} checked, {counts[1]} failed")

        await self._check_settings(counted)
        await self._read_mapped(counted)
        await self._check_ports(counted)
        self.update(progress, f"{counts[0]} checked, {counts[1]} failed, done")
        _LOGGER.info("check done: %s checked, %s failed", *counts)

    async def _check_settings(self, counted: Callable[[Entity, str | None], None]) -> None:
        """Read each setting alone: one the device does not answer, or answers with a fault, failed."""
        anonymizer = self.anonymizer()
        for path, (settings, setting, _) in tuple(self._settings.items()):
            error: str | None = None
            try:
                current = (await settings.values((setting,))).get(setting.ref)
            except (BadCredentials, LockedOut):
                raise
            except HikvisionError as err:
                error = anonymizer.text(detail(err))
            else:
                if current is None:
                    error = "the device did not answer its value"
                else:
                    self._show_setting(path, current)
            counted(self.entities[path], error)
            await asyncio.sleep(self.scan_delay_ms / 1000)

    async def _check_ports(self, counted: Callable[[Entity, str | None], None]) -> None:
        """Read the inputs and outputs of the table: one whose state the device does not say failed."""
        ports = {port: entity for port in self.hik.ports if (entity := self.entities.get(_port_path(port)))}
        if not ports:
            return
        said = "the device did not say its state"
        try:
            states = await self.hik.io_states()
        except (BadCredentials, LockedOut):
            raise
        except HikvisionError as err:
            states, said = {}, self.anonymizer().text(detail(err))
        for port, entity in ports.items():
            if port in states:
                self.update(entity, "ON" if states[port] else "OFF")
            counted(entity, None if port in states else said)

    async def _map_more(self) -> None:
        """Ask the device for every setting the library knows that the table lacks, and add those it has.

        Each source of settings is asked on the channels it may have (the cameras', the doors', the
        streams'...), whatever kind the device seems: a door station is a camera too.
        """
        hik = self.hik
        progress = self.entities["text_sensor/Check"]
        settings = hik.door_station.settings if hik.door_station is not None else Settings(hik.device.link)
        mapped = {(setting.key, setting.channel) for _, setting, _ in self._settings.values()}
        added: list[str] = []
        for source, channels in self._all_channels().items():
            for channel in channels:
                self.update(progress, f"mapping: {source} {channel}, {len(added)} found")
                try:
                    capabilities = await source_of(source).read_capabilities(hik.device.link, channel)
                except (BadCredentials, LockedOut):
                    raise
                except HikvisionError as err:
                    _LOGGER.debug("map: %s %s: %s", source, channel, type(err).__name__)
                    capabilities = {}
                for key, capability in capabilities.items():
                    if (key, channel) in mapped:
                        continue
                    setting = Setting(key, channel, capability)
                    entity = self._setting_entity(setting, entity_name(f"{key} {channel}"))
                    if entity.path in self.entities:
                        continue
                    self.add(entity)
                    self._settings[entity.path] = (settings, setting, None)
                    added.append(entity.name)
                await asyncio.sleep(self.scan_delay_ms / 1000)
        await self._read_settings()
        self.update(progress, f"{len(added)} more settings mapped, done")
        _LOGGER.info("map done: %s more settings: %s", len(added), ", ".join(added) or "none")

    async def _map(self) -> None:
        """Read every resource of the category chosen with its capabilities, and make the table of the map.

        Each capability document the category documents is read, then its resource; each element of
        the resource becomes the entity it is (:mod:`aiohikvision.generic`), named by the library's
        setting that shows it when one does. The status documents are read too, shown only. A path
        whose answer is personal, or whose GET acts, is not read. A map again adds what is new and
        shows the values now.
        """
        progress = self.entities["text_sensor/Map"]
        link = self.hik.device.link
        paths = scan_paths(self.scan_kind)
        pairs: list[tuple[str, str | None]] = [
            (resource, path) for path in paths if (resource := resource_of(path)) is not None
        ]
        pairs += [(path, None) for path in paths if is_status(path)]
        pairs = [(resource, caps) for resource, caps in pairs if _readable_here(resource)]
        await asyncio.to_thread(known_by, "/")  # the library's paths, read once out of the loop
        counts = {"entities": 0, "the library's": 0, "read": 0}
        for done, (resource, caps) in enumerate(pairs, 1):
            self.update(
                progress, f"{done}/{len(pairs)}: " + ", ".join(f"{n} {what}" for what, n in counts.items())
            )
            capabilities = None
            if caps is not None:
                capabilities = await self._answer(link, caps)
                if capabilities is None:
                    continue  # the device has no such resource, or does not describe it
            document = await self._answer(link, resource)
            if document is None:
                continue
            counts["read"] += 1
            self._resources[resource] = capabilities
            added = 0
            for element in elements(resource, document, capabilities):
                entity, new = self._mapped_entity(element)
                added += new
                counts["the library's"] += new and entity.name != element.key
            counts["entities"] += added
            _LOGGER.info("map: %s: %s entities", resource, added)
        summary = ", ".join(f"{n} {what}" for what, n in counts.items())
        self.update(progress, f"{len(pairs)}/{len(pairs)}: {summary}, done")
        _LOGGER.info("map done: %s", summary)

    async def _read_mapped(self, counted: Callable[[Entity, str | None], None] | None = None) -> None:
        """Read again each resource the map read, and show its elements' values; ``counted`` each entity."""
        link = self.hik.device.link
        anonymizer = self.anonymizer()
        for resource, capabilities in tuple(self._resources.items()):
            paths = [path for path, element in self._mapped.items() if element.resource == resource]
            error: str | None = None
            now: dict[str, Element] = {}
            try:
                document = await link.read_text(resource)
            except (BadCredentials, LockedOut):
                raise
            except HikvisionError as err:
                error = anonymizer.text(detail(err))
            else:
                if document is None:
                    error = "the device did not answer it"
                else:
                    now = {element.key: element for element in elements(resource, document, capabilities)}
            for path in paths:
                element = now.get(self._mapped[path].key)
                if element is not None:
                    self._mapped[path] = element
                    self._show(self.entities[path], element)
                if counted is not None:
                    counted(
                        self.entities[path], error or (None if element else "the device no longer shows it")
                    )
            if counted is not None:
                await asyncio.sleep(self.scan_delay_ms / 1000)

    def _changes(self) -> str:
        """Say which changes the page makes: none, those of the library's settings, or all the map's."""
        if not self.allow_writes:
            return "off"
        return "allowed, all the map's (an experiment)" if self.allow_generic_writes else "allowed"

    def _mapped_entity(self, element: Element) -> tuple[Entity, bool]:
        """Return the entity of an element the map found, and whether it is new; show its value now.

        It is named by the library's setting that shows the element (``Door name 1``), else by the
        element (:attr:`Element.key`). An element that a person changes is the control of its kind.
        """
        key = covered(element)
        name = entity_name(f"{key} {place(element)}".strip()) if key is not None else element.key
        path = f"{element.kind.value}/{name}"
        taken = path in self._mapped and self._mapped[path].key != element.key
        if key is not None and (taken or (path in self.entities and path not in self._mapped)):
            name, path = element.key, f"{element.kind.value}/{element.key}"  # the name is another's
        entity = self.entities.get(path)
        new = entity is None
        if entity is None:
            extra: dict[str, Any] = {}
            if element.kind is GenericKind.NUMBER:
                extra = {"min_value": element.minimum, "max_value": element.maximum, "step": 1}
            elif element.kind is GenericKind.TEXT:
                extra = {"min_length": element.minimum, "max_length": element.maximum}
            elif element.kind is GenericKind.SELECT:
                extra = {"option": list(element.options)}
            entity = Entity(element.kind.value, name, extra=extra, group="map")
            if element.kind.changes:
                entity.action = self._change(entity, library=key is not None)
            self.add(entity)
        self._mapped[path] = element
        self._show(entity, element)
        return entity, new

    def _change(self, entity: Entity, *, library: bool) -> Action:
        """Return the action that changes an element the map found, painting it red when that fails.

        One a setting of the library shows changes with the device's changes; another, only with the
        map's too (``allow_generic_writes``): an experiment.
        """

        async def change(action: str, params: Mapping[str, str]) -> None:
            element = self._mapped[entity.path]
            if not library and not self.allow_generic_writes:
                message = "the library does not show it: start the server with --allow-generic-writes"
                raise ValueError(message)
            if element.kind is GenericKind.SWITCH:
                on = action == "turn_on" if action != "toggle" else entity.state != "ON"
                value = "on" if on else "off"
            else:
                value = params.get("option", params.get("value", ""))
            try:
                element = await generic_write(self.hik.device.link, element, value)
            except (HikvisionError, ValueError) as err:
                said = detail(err) if isinstance(err, HikvisionError) else str(err)
                self.mark(entity, self.anonymizer().text(said))
                raise
            self._mapped[entity.path] = element
            self.mark(entity, None)
            self._show(entity, element)
            if not library:
                _LOGGER.warning("map: %s changed, an experiment: undo it the same way", element.key)

        return change

    def _show(self, entity: Entity, element: Element) -> None:
        """Show an element's value now on its entity."""
        if element.kind in {GenericKind.SWITCH, GenericKind.BINARY_SENSOR}:
            self.update(entity, "ON" if element.value.lower() in TRUE_WORDS else "OFF")
        elif element.kind is GenericKind.NUMBER:
            number = int(element.value) if element.value.lstrip("-").isdigit() else None
            self.update(entity, element.value, number)
        else:
            self.update(entity, element.value, element.value)

    async def _answer(self, link: IsapiLink, path: str) -> str | None:
        """Read a path for the map, then wait the scan's delay; None when the device does not answer it."""
        try:
            return await link.read_text(path)
        except (BadCredentials, LockedOut):
            raise
        except HikvisionError as err:
            _LOGGER.debug("map: %s: %s", path, type(err).__name__)
            return None
        finally:
            await asyncio.sleep(self.scan_delay_ms / 1000)

    def _all_channels(self) -> dict[str, tuple[str, ...]]:
        """Return the channels each source of settings is asked on: those the device says, else the usual."""
        hik = self.hik
        cameras = [str(camera.channel) for camera in hik.cameras] or ["1"]
        streams = [str(stream.id) for camera in hik.cameras for stream in camera.streams] or ["101"]
        door = hik.door_station
        said = door._setting_channels() if door is not None else {}  # noqa: SLF001 - the door station's own
        usual = {
            "stream": tuple(streams),
            "door": ("1",),
            "button": ("1",),
            "screen": ("1",),
            "reader": ("1",),
        }
        names = (*SOURCES, *DOOR_STATION_SOURCES, *PICTURE_SOURCES)
        return {name: said.get(name) or usual.get(name, tuple(cameras)) for name in dict.fromkeys(names)}

    async def _scan(self, kind: Kind | None, scope: Scope = Scope.PATHS) -> None:
        """Read what a scan of the protocol chosen reads, one every :attr:`scan_delay_ms`; keep what came.

        A scan of the capabilities reads only them; one of what they announce reads them first, then the
        paths their flags announce and those no flag is known for. Whatever it read, each path a flag is
        known for says whether it was announced, and where the device says one thing and does another
        is told (:attr:`divergences`).
        """
        protocol = self.protocol
        progress = self.entities["text_sensor/Scan"]
        if protocol is Protocol.RTSP and scope is not Scope.PATHS:
            self.update(progress, "not run: the capabilities are read over ISAPI, CGI or the cloud")
            return
        paths = scan_paths(kind)
        targets = self._targets(
            kind, paths if scope is Scope.PATHS else tuple(filter(is_capabilities, paths))
        )
        _SCANNING.set(self)  # this task's own context: the page's other work keeps its lines
        self.scan, self.scan_protocol, self.divergences = {}, protocol, {}
        counts = [0, len(targets)]  # done, to do
        _LOGGER.info(
            "scan of %s through %s, one every %s ms", len(targets), protocol.value, self.scan_delay_ms
        )
        self.update(progress, f"0/{len(targets)} through {protocol.value}")
        try:
            async with self._connection(protocol) as hik:
                anonymizer = self._anonymizer_for(hik)
                with as_written():  # this task's own: every path as the protocol writes it
                    await self._read_targets(protocol, hik, targets, anonymizer, counts)
                    if scope is Scope.ANNOUNCED:
                        targets = self._announced_targets(kind, paths)
                        counts[1] += len(targets)
                        await self._read_targets(protocol, hik, targets, anonymizer, counts)
        except (BadCredentials, LockedOut) as err:
            _LOGGER.error("scan stopped, the device refused the account: %s", type(err).__name__)  # noqa: TRY400
            self.update(progress, f"{progress.state}, stopped: the account was refused")
            return
        except (HikvisionError, OSError) as err:
            said = self.anonymizer().text(detail(err))
            _LOGGER.error("scan stopped, %s could not be reached: %s", protocol.value, said)  # noqa: TRY400
            self.update(progress, f"{progress.state}, stopped: {said}")
            return
        except asyncio.CancelledError:
            self.update(progress, f"{progress.state}, stopped")
            raise
        self.update(progress, f"{progress.state}, done{self._compare_announced()}")
        _LOGGER.info("scan done: download it from /scan")

    async def _read_targets(
        self,
        protocol: Protocol,
        hik: Hikvision,
        targets: tuple[str, ...],
        anonymizer: Anonymizer,
        counts: list[int],
    ) -> None:
        """Read each target not read yet, keep what it answered, and show how far the scan is."""
        progress = self.entities["text_sensor/Scan"]
        for target in targets:
            if target in self.scan:
                continue  # two paths of one name in CGI
            counts[0] += 1
            lowered = target.lower()
            if any(word in lowered for word in ACTS):
                self.scan[target] = {"outcome": "skipped: its GET acts"}
                continue
            found = self.scan[target] = await _read_target(protocol, hik, target, anonymizer)
            answered = sum(1 for each in self.scan.values() if each["outcome"] == "answered")
            self.update(progress, f"{counts[0]}/{counts[1]} through {protocol.value}, {answered} answered")
            if found["outcome"] == "answered":
                await self._tell_answered(protocol, target, found)
            await asyncio.sleep(self.scan_delay_ms / 1000)

    async def _tell_answered(self, protocol: Protocol, target: str, found: dict[str, Any]) -> None:
        """Log that a target answered; its document and how it reads, as the page's switches ask.

        A path of ISAPI is kept with the modules of the library that read it (``read_by``): none, and
        the library does not read it yet.
        """
        _LOGGER.info("scan: %s answered", target)
        if protocol is Protocol.RTSP or protocol.cgi:
            return
        # Read from the library's source once, out of the loop of the page
        found["read_by"] = [
            module.removeprefix("aiohikvision.") for module in await asyncio.to_thread(known_by, target)
        ]
        document = found.get("document")
        if not isinstance(document, str) or "bytes" in found:  # withheld: personal data
            return
        if self.log_documents:
            _LOGGER.info("scan: the document of %s:\n%s", target, document.strip())
        if self.log_reading:
            read_by = ", ".join(found["read_by"]) or "no module of the library: not read yet"
            _LOGGER.info(
                "scan: how %s reads (read by %s):\n%s", target, read_by, "\n".join(reading(document))
            )

    def _announcements(self) -> dict[str, bool]:
        """Return the capability flags the documents of the scan say, those withheld included."""
        said = announcements(
            each.get("document", "") for each in self.scan.values() if each["outcome"] == "answered"
        )
        for each in self.scan.values():
            for flag, value in each.get("announces", {}).items():
                said[flag] = said.get(flag, False) or value
        return said

    def _announced_targets(self, kind: Kind | None, paths: tuple[str, ...]) -> tuple[str, ...]:
        """Return the targets the capabilities read announce, and those no flag is known for.

        A path whose flags the documents read do not announce is left out, and kept as such in the scan.
        """
        said = self._announcements()
        chosen: list[str] = []
        for path in paths:
            if is_capabilities(path):
                continue
            if path in FLAGS and not announced(path, said):
                if not self.protocol.cgi:
                    self.scan[path] = {"outcome": "skipped: not announced"}
                continue
            chosen.append(path)
        left_out = sum(1 for each in self.scan.values() if each["outcome"] == "skipped: not announced")
        _LOGGER.info("scan: %s paths announced or without a known flag, %s left out", len(chosen), left_out)
        return self._targets(kind, tuple(chosen))

    def _compare_announced(self) -> str:
        """Mark each path a flag is known for as announced or not; return what diverges, for the progress.

        Announced but not answering, or answering but not announced: where the device's capabilities and
        its answers disagree, and the library would guess wrong from either alone.
        """
        said = self._announcements()
        silent: list[str] = []
        unannounced: list[str] = []
        for target, found in self.scan.items():
            says = announced(target, said)
            if says is None:
                continue
            found["announced"] = says
            if says and found["outcome"] in {"unsupported", "forbidden", "failed"}:
                silent.append(target)
                _LOGGER.info("scan: %s is announced, but answered %s", target, found["outcome"])
            elif not says and found["outcome"] == "answered":
                unannounced.append(target)
                _LOGGER.info("scan: %s answered, but is not announced", target)
        self.divergences = {"announced, not answering": silent, "answering, not announced": unannounced}
        known = sum(1 for each in self.scan.values() if "announced" in each)
        if not known:
            return ""
        return (
            f"; of {known} with a known flag, {len(silent)} announced but silent,"
            f" {len(unannounced)} not announced but answering"
        )

    async def act(self, path: str, action: str, params: Mapping[str, str]) -> web.Response:
        """Run an action of an entity, as the page asks for it."""
        entity = self.entities.get(path)
        if entity is None or entity.action is None:
            raise web.HTTPNotFound(text=f"no entity {path} with actions")
        if entity.writes and not self.allow_writes:
            _LOGGER.warning(
                "%s %s refused: changes are off (start the server with --allow-writes)", path, action
            )
            raise web.HTTPForbidden(text="changes are off")
        _LOGGER.info("%s %s %s", path, action, dict(params) or "")
        try:
            await entity.action(action, params)
        except (HikvisionError, ValueError, KeyError) as err:
            _LOGGER.error("%s %s failed: %s: %s", path, action, type(err).__name__, err)  # noqa: TRY400
            raise web.HTTPBadRequest(text=str(err)) from err
        return web.Response(text="ok")


@dataclass(slots=True)
class Server:
    """The web server: the connection page, then the page of the device and the answers it reads."""

    connect: Callable[[str, str, str, bool], Connecting]
    """Makes the connection to a device: its address, account, password, and whether through port
    8000."""
    allow_writes: bool = False
    """Whether the page may change the device."""
    allow_generic_writes: bool = False
    """Whether it may change what the library's settings do not show too, an experiment; only with
    :attr:`allow_writes`."""
    map_on_start: bool = True
    """Whether the page maps the device's resources as it opens (its settings): a minute or more."""
    www: str | None = None
    """The folder of a copy of ESPHome's page built next to the server (``index.html``); None: the
    page is the one ESPHome publishes."""
    allowed_hosts: frozenset[str] = frozenset()
    """The names the server answers under besides an address and ``localhost``, in lower case: that of
    a proxy in front of it; ``*`` answers under any name (a test)."""
    log: LogStream = field(default_factory=LogStream)
    cloud_username: str | None = None
    """The account of the Hik-Connect app the Cloud protocol goes through; None: it is not offered."""
    cloud_password: str | None = None
    page: Page | None = None
    _exit: contextlib.AsyncExitStack = field(default_factory=contextlib.AsyncExitStack)
    _ids: itertools.count[int] = field(default_factory=itertools.count)

    def __post_init__(self) -> None:
        """Take the library's log from the start: the connection to a device is in it too."""
        if self.allow_generic_writes and not self.allow_writes:
            message = "the map's changes need the device's: allow_writes"
            raise ValueError(message)
        library = logging.getLogger(LIBRARY_LOGGER)
        library.setLevel(logging.DEBUG)
        if self.log not in library.handlers:
            library.addHandler(self.log)

    def app(self) -> web.Application:
        """Return the application that answers the page."""
        app = web.Application(middlewares=[self.same_site])
        app.router.add_get("/", self.index)
        app.router.add_post("/connect", self.connect_page)
        app.router.add_get("/events", self.events)
        app.router.add_get("/report", self.report)
        app.router.add_get("/profile", self.profile)
        app.router.add_get("/log", self.log_file)
        app.router.add_post("/log/clear", self.clear_log)
        app.router.add_get("/scan", self.scan_file)
        app.router.add_get("/www.js", self.script)
        app.router.add_get("/logo.png", self.logo)
        app.router.add_post("/{domain}/{name:.+}/{action}", self.action)
        app.on_cleanup.append(self._close)
        return app

    @web.middleware
    async def same_site(self, request: web.Request, handler: Handler) -> web.StreamResponse:
        """Answer only the page itself: never another site open in the same browser.

        A site could otherwise make the browser post to this server (open a door, with changes
        allowed), and one whose name it points at this server's address could read the device's
        page and report. So the server answers only under an address or ``localhost`` (no name
        another site controls), and takes a change only from its own page: a browser says where a
        request comes from (``Sec-Fetch-Site``, else ``Origin``). A request with neither comes from
        no browser, as from a terminal.
        """
        if not served_name(request.host, self.allowed_hosts):
            raise web.HTTPForbidden(
                text="only under an address or localhost: allow another name with --allowed-host"
            )
        if request.method != "GET" and not from_this_site(request):
            _LOGGER.warning("%s %s refused: it came from another site", request.method, request.path)
            raise web.HTTPForbidden(text="only from this page")
        return await handler(request)

    async def open(self, host: str, username: str, password: str, *, sdk: bool) -> None:
        """Connect to a device and make its page; a device already open is closed first."""
        await self._close()
        hik = await self._exit.enter_async_context(self.connect(host, username, password, sdk))
        page = Page(
            hik,
            allow_writes=self.allow_writes,
            allow_generic_writes=self.allow_generic_writes,
            map_on_start=self.map_on_start,
            sdk=sdk,
            reopen=lambda through_sdk: self.connect(host, username, password, through_sdk),
            cloud=self._cloud(),
        )
        self._exit.push_async_callback(page.stop)
        await page.start()
        self.page = page
        _LOGGER.info("showing %s %s", hik.model, hik.firmware)

    def _cloud(self) -> Callable[[str], AbstractAsyncContextManager[Hikvision]] | None:
        """Return what connects to a device through the cloud by its serial number; None without an account.

        The account is the Hik-Connect app's; its password is kept only in memory.
        """
        username, password = self.cloud_username, self.cloud_password
        if not username or not password:
            return None

        @contextlib.asynccontextmanager
        async def cloud(serial: str) -> AsyncIterator[Hikvision]:
            from aiohikvision.cloud.account import CloudAccount  # noqa: PLC0415 - needs aiohikvision[cloud]
            from aiohikvision.patterns.hikvision import connect_cloud  # noqa: PLC0415

            async with CloudAccount(username, password) as account, connect_cloud(account, serial) as hik:
                yield hik

        return cloud

    async def _close(self, _: web.Application | None = None) -> None:
        self.page = None
        await self._exit.aclose()
        self._exit = contextlib.AsyncExitStack()

    async def index(self, _: web.Request) -> web.StreamResponse:
        """Serve the page of the device; the connection page while none is open."""
        if self.page is None:
            return web.Response(text=connect_form(), content_type="text/html")
        if self.www is not None:
            return web.FileResponse(f"{self.www}/index.html")
        return web.Response(text=esphome_page(), content_type="text/html")

    async def logo(self, _: web.Request) -> web.StreamResponse:
        """Serve the picture the copy of ESPHome's page shows in place of its logo."""
        if self.www is None:
            raise web.HTTPNotFound
        return web.FileResponse(f"{self.www}/logo.png")

    async def script(self, _: web.Request) -> web.StreamResponse:
        """Serve the script of the copy of ESPHome's page, which its ``index.html`` loads."""
        if self.www is None:
            raise web.HTTPNotFound
        return web.FileResponse(f"{self.www}/www.js")

    async def connect_page(self, request: web.Request) -> web.Response:
        """Connect to the device the connection page names, then show it."""
        form = await request.post()
        host, username = str(form.get("host", "")).strip(), str(form.get("username", "admin")).strip()
        if form.get("cloud_username") and form.get("cloud_password"):
            self.cloud_username = str(form["cloud_username"]).strip()
            self.cloud_password = str(form["cloud_password"])
        try:
            await self.open(host, username, str(form.get("password", "")), sdk="sdk" in form)
        except (HikvisionError, OSError, TimeoutError) as err:
            _LOGGER.warning("could not connect: %s: %s", type(err).__name__, err)
            return web.Response(
                text=connect_form(host, username, f"{type(err).__name__}: {err}"), content_type="text/html"
            )
        page = "."  # relative, so that the page works behind a proxy's path too
        raise web.HTTPFound(page)

    async def events(self, request: web.Request) -> web.StreamResponse:
        """Send the events the page reads: its config, each entity, then each change and line."""
        page = self.page
        if page is None:
            raise web.HTTPConflict(text="no device open")
        response = web.StreamResponse(
            headers={"Content-Type": "text/event-stream", "Cache-Control": "no-cache"}
        )
        await response.prepare(request)
        queue: asyncio.Queue[tuple[str, str]] = asyncio.Queue()

        def to_page(event: str, data: str) -> None:
            queue.put_nowait((event, data))

        def line_to_page(line: str) -> None:
            queue.put_nowait(("log", line))

        page.listeners.add(to_page)
        self.log.listeners.add(line_to_page)
        try:
            await self._send(response, "ping", json.dumps(page.config))
            for entity in tuple(page.entities.values()):
                await self._send(response, "state", json.dumps(entity.payload()))
            for line in tuple(self.log.lines)[-50:]:
                await self._send(response, "log", line)
            while True:
                try:
                    event, data = await asyncio.wait_for(queue.get(), PING_SECONDS)
                except TimeoutError:
                    event, data = "ping", ""
                await self._send(response, event, data)
        except (ConnectionResetError, asyncio.CancelledError):
            pass
        finally:
            page.listeners.discard(to_page)
            self.log.listeners.discard(line_to_page)
        return response

    async def _send(self, response: web.StreamResponse, event: str, data: str) -> None:
        # A line of its own for each line of the data: the browser joins them back with newlines
        lines = "".join(f"data: {line}\n" for line in data.split("\n"))
        await response.write(f"event: {event}\nid: {next(self._ids)}\n{lines}\n".encode())

    async def action(self, request: web.Request) -> web.Response:
        """Run an action of an entity: ``POST /<domain>/<name>/<action>?<parameter>=<value>``."""
        if self.page is None:
            raise web.HTTPConflict(text="no device open")
        info = request.match_info
        return await self.page.act(f"{info['domain']}/{info['name']}", info["action"].strip(), request.query)

    async def report(self, request: web.Request) -> web.Response:
        """Give the device's anonymized report of a protocol, as a file to attach to an issue.

        The protocol is the page's choice, or ``?protocol=`` (``ISAPI``, ``ISAPI through SDK``, ``CGI``,
        ``CGI through SDK``, ``RTSP``,
        ``Cloud (Hik-Connect)``).
        """
        page = self.page
        if page is None:
            raise web.HTTPConflict(text="no device open")
        try:
            protocol = Protocol(request.query.get("protocol", page.protocol.value))
        except ValueError as err:
            raise web.HTTPBadRequest(text=str(err)) from err
        try:
            text = await page.report(protocol)
        except MissingExtra as err:
            raise web.HTTPConflict(text=str(err)) from err
        except (HikvisionError, OSError) as err:
            _LOGGER.error("the %s report failed: %s", protocol.value, type(err).__name__)  # noqa: TRY400
            raise web.HTTPBadGateway(text=page.anonymizer().text(detail(err))) from err
        model = "".join(c if c.isalnum() or c in ".-" else "-" for c in page.hik.model or "device")
        suffix = "" if protocol is Protocol.ISAPI else f"-{protocol.name.lower()}"
        return web.Response(
            text=text + "\n",
            content_type="application/json",
            headers={
                "Content-Disposition": f'attachment; filename="aiohikvision-report-{model}{suffix}.json"'
            },
        )

    async def profile(self, _: web.Request) -> web.Response:
        """Give the profile of the device's ISAPI report: the file the library's tests serve it from.

        Through port 8000 when the page's report is chosen so; through HTTP otherwise.
        """
        page = self.page
        if page is None:
            raise web.HTTPConflict(text="no device open")
        # A profile is ISAPI's documents: CGI and RTSP have none
        protocol = page.protocol if page.protocol in {Protocol.ISAPI_SDK, Protocol.CLOUD} else Protocol.ISAPI
        try:
            name, text = profile_of(await page.report(protocol))
        except (HikvisionError, OSError) as err:
            _LOGGER.error("the profile failed: %s", type(err).__name__)  # noqa: TRY400
            raise web.HTTPBadGateway(text=page.anonymizer().text(detail(err))) from err
        return web.Response(
            text=text,
            content_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{name}.json"'},
        )

    async def scan_file(self, _: web.Request) -> web.Response:
        """Give what the last scan found, as a file: each path, its outcome, its document anonymized."""
        if self.page is None:
            raise web.HTTPConflict(text="no device open")
        hik = self.page.hik
        status = self.page.entities["text_sensor/Scan"].state
        found = {
            "model": hik.model,
            "firmware": str(hik.firmware or ""),
            "protocol": self.page.scan_protocol.value,
            "status": status,
            "divergences": self.page.divergences,
            "paths": self.page.scan,
        }
        return web.Response(
            text=json.dumps(found, indent=1) + "\n",
            content_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="aiohikvision-scan.json"'},
        )

    async def clear_log(self, _: web.Request) -> web.Response:
        """Empty the log of the session, and every page's: the button above the log.

        The server's own log, not the device: allowed whether changes are or not.
        """
        self.log.lines.clear()
        if self.page is not None:
            self.page.tell("clear_log", "{}")
        return web.Response(text="ok")

    async def log_file(self, _: web.Request) -> web.Response:
        """Give the log of the session, anonymized as the report is, as a file to attach to an issue."""
        anonymizer = self.page.anonymizer() if self.page is not None else Anonymizer(())
        return web.Response(
            text=anonymizer.text(self.log.text()),
            headers={"Content-Disposition": 'attachment; filename="aiohikvision-log.txt"'},
        )


async def _read_target(
    protocol: Protocol, hik: Hikvision, target: str, anonymizer: Anonymizer
) -> dict[str, Any]:
    """Return what one target of a scan answered: a path read with GET, or a stream opened."""
    if protocol is not Protocol.RTSP:
        lowered = target.lower()
        return await read_one(
            hik.device.link, target, anonymizer, private=any(word in lowered for word in PRIVATE)
        )
    if not hik.cameras:
        return {"outcome": "failed", "error": "the device has no camera"}
    try:
        url = await hik.cameras[0].stream_url(StreamId.parse(target))
    except (BadCredentials, LockedOut):
        raise
    except HikvisionError as err:
        return {"outcome": "failed", "error": anonymizer.text(detail(err))}
    read = await read_stream(url, STREAM_SCAN_SECONDS)
    if "error" in read:
        read["error"] = anonymizer.text(read["error"])
    return read


def _readable_here(path: str) -> bool:
    """Return whether the map reads a path: not one whose answer is personal, nor whose GET acts."""
    lowered = path.lower()
    return not any(word in lowered for word in (*PRIVATE, *ACTS))


def _port_path(port: Port) -> str:
    """Return the id of a port's entity: a binary sensor for an input, a switch for an output."""
    domain = "binary_sensor" if port.kind is PortKind.INPUT else "switch"
    return f"{domain}/{entity_name(port.name or f'{port.kind.value} {port.id}')}"


def category_name(kind: Kind) -> str:
    """Return how the page names a kind of device: ``door station``."""
    return kind.value.replace("_", " ")


def documented_paths() -> dict[str, tuple[str, ...]]:
    """Return every path a scan may read, with the lines of products it is documented for.

    Each documented write's path, and its capabilities, then the report's, which every device is read
    with (no line). A placeholder of an id (``<ID>``, ``<doorID>``) is 1, the first of everything a
    device numbers.
    """
    found: dict[str, tuple[str, ...]] = {}
    for documented in WRITES:
        path = _PLACEHOLDER.sub("1", documented)
        lines = PRODUCT_LINES.get(documented, ())
        found.setdefault(path, lines)
        if not path.lower().endswith("/capabilities"):
            found.setdefault(f"{path}/capabilities", lines)
    for path, _ in REPORT_PATHS:
        found.setdefault(path, ())
    return found


def scan_paths(kind: Kind | None = None) -> tuple[str, ...]:
    """Return the paths a scan reads: every documented one, or those a kind of device is expected to answer.

    A kind of :data:`PRODUCT_LINES_OF` keeps the paths documented for one of its lines, and those documented
    for none (the report's, a few others): nothing is left out for want of knowing.
    """
    paths = documented_paths()
    expected = PRODUCT_LINES_OF.get(kind) if kind is not None else None
    if expected is None:
        return tuple(paths)
    return tuple(path for path, lines in paths.items() if not lines or expected.intersection(lines))


def served_name(host: str, allowed: frozenset[str] = frozenset()) -> bool:
    """Return whether the server answers under a ``Host``: an address, ``localhost``, or a name allowed.

    Another name is refused (DNS rebinding: a site's own name, pointed at this server, would make it
    the same site as the page); a proxy in front of the server that keeps its own name is allowed by it.
    """
    try:
        name = (yarl.URL(f"http://{host}").host or "").lower()
    except ValueError:
        return False
    if name == "localhost" or name in allowed or "*" in allowed:
        return True
    try:
        ipaddress.ip_address(name)
    except ValueError:
        return False
    return True


def from_this_site(request: web.Request) -> bool:
    """Return whether a request that changes something comes from the page itself, or from no browser."""
    fetch_site = request.headers.get("Sec-Fetch-Site")
    if fetch_site is not None:
        return fetch_site in {"same-origin", "none"}
    origin = request.headers.get("Origin")
    if origin is None:
        return True  # no browser: every browser says where a POST comes from
    return yarl.URL(origin).authority == request.host


def esphome_page() -> str:
    """Return the page of ESPHome's ``web_server`` as ESPHome publishes it, for a server without a copy."""
    return (
        '<!DOCTYPE html><html><head><meta charset="UTF-8"><link rel="icon" href="data:,">'
        f'<script type="module" src="{CDN_PAGE}"></script></head><body><esp-app></esp-app></body></html>'
    )


def connect_form(host: str = "", username: str = "admin", error: str = "") -> str:
    """Return the connection page: the address and account of the device to show."""
    message = f'<p class="error">{escape(error)}</p>' if error else ""
    return f"""<!DOCTYPE html>
<html><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>aiohikvision</title><style>
body{{font-family:sans-serif;max-width:24rem;margin:3rem auto;padding:0 1rem;color-scheme:light dark}}
h1{{border-bottom:1px solid #eaecef}}label{{display:block;margin:.75rem 0 .25rem}}
input[type=text],input[type=password]{{width:100%;padding:.4rem;box-sizing:border-box}}
button{{margin-top:1rem;padding:.5rem 1.5rem}}.error{{color:#d33}}
</style></head><body>
<h1>Connect a device</h1>{message}
<form method="POST" action="connect">
<label for="host">Address</label><input type="text" id="host" name="host" value="{escape(host)}" required>
<label for="username">User</label><input type="text" id="username" name="username" value="{escape(username)}">
<label for="password">Password</label><input type="password" id="password" name="password">
<label><input type="checkbox" name="sdk"> Through port 8000 (its web server off or out of reach)</label>
<details><summary>Hik-Connect (only for the Cloud protocol)</summary>
<label for="cloud_username">User of the Hik-Connect app</label>
<input type="text" id="cloud_username" name="cloud_username" autocomplete="off">
<label for="cloud_password">Its password</label>
<input type="password" id="cloud_password" name="cloud_password" autocomplete="off">
</details>
<button type="submit">Connect</button>
</form></body></html>
"""


async def serve(server: Server, host: str, port: int) -> None:
    """Run the server until cancelled: the command of the terminal."""
    runner = web.AppRunner(server.app())
    await runner.setup()
    try:
        await web.TCPSite(runner, host, port).start()
        shown = "localhost" if host in {"0.0.0.0", "::"} else host  # noqa: S104 - only compared
        _LOGGER.info("open http://%s:%s in a browser", shown, port)
        await asyncio.Event().wait()
    finally:
        await runner.cleanup()
