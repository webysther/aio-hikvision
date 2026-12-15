"""How an alarm panel (an AX PRO, a security control panel) is configured: read, and changed a little.

The reads give the zones, partitions, sirens, outputs, keypads, card readers, remote controls,
cards and users, the arming schedule, the panel's options, its log and how an arming went. Codes,
passwords and card numbers are never kept.

The changes are the everyday ones another change undoes: names, delays, volumes, the chime, the
beeps and LEDs, the hour the panel arms by itself, and whether something is in use. Each reads
the configuration, changes only what is asked, writes that entry back whole and reads it again;
one the panel answers OK to without keeping raises
:class:`~aiohikvision.services.write.VerifyMismatch`. Some of them make the panel guard less (a
zone or a partition out of use, a long entry delay, a muted siren): their methods say so.
Nothing here enrols or removes anything, gives a permission, or writes a user or a code.
"""

from __future__ import annotations

import asyncio
import json
import uuid
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import NotIsapi, Unsupported
from aiohikvision.models.alarm_panel_config import (
    PanelDevice,
    PanelDeviceKind,
    PanelPart,
    PartitionConfig,
    ZoneConfig,
)
from aiohikvision.parsers.alarm_panel_config import (
    ARM_SCHEDULE_PATH,
    ARM_STATUS_PATH,
    DETECTORS,
    FAULT_CHECKS,
    LOG_PATH,
    MUTE_SCHEDULE_PATH,
    RESOURCES,
    USERS,
    Resource,
    arm_status_query,
    edits_of,
    find_entry,
    log_query,
    panel_device,
    parse_arm_progress,
    parse_arm_schedule,
    parse_arming_options,
    parse_detectors,
    parse_devices,
    parse_fault_checks,
    parse_limits,
    parse_log,
    parse_mute_schedule,
    parse_options,
    parse_partition_configs,
    parse_timers,
    parse_users,
    parse_zone_configs,
    partition_config,
    partition_timers,
    zone_config,
)
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime, time

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.alarm_panel_config import (
        ArmingOptions,
        ArmProgress,
        DetectorConfig,
        FaultChecks,
        Limits,
        MuteSchedule,
        PanelLogEntry,
        PanelOptions,
        PanelUser,
        PartitionTimers,
        SchedulePeriod,
    )
    from aiohikvision.models.logs import LogCategory

LOG_PAGE: Final = 50
"""Entries of the log asked for at once: a page a small panel can make; it sends fewer if it must."""
LOG_LIMIT: Final = 200
"""Entries of the log read unless more are asked for."""


class AlarmPanelConfig:
    """The configuration of an alarm panel, read over its link, and its everyday changes."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the panel through its link."""
        self.link = link

    # --------------------------------------------------------------- reads

    async def zones(self) -> tuple[ZoneConfig, ...]:
        """Return how each zone is configured: its name, type, partition, delay, chime."""
        return parse_zone_configs(await self._read(RESOURCES[PanelPart.ZONE]))

    async def detectors(self) -> tuple[DetectorConfig, ...]:
        """Return the settings of the detectors that have some: sensitivity, LED.

        One request for each type of detector (:data:`~aiohikvision.parsers.alarm_panel_config.DETECTORS`);
        the types a panel does not know are asked for once.
        """
        documents = await asyncio.gather(*(self._read(resource) for resource in DETECTORS.values()))
        return tuple(
            detector
            for name, document in zip(DETECTORS, documents, strict=True)
            for detector in parse_detectors(document, name)
        )

    async def partitions(self) -> tuple[PartitionConfig, ...]:
        """Return how each partition is configured: whether it is in use, and its zones."""
        return parse_partition_configs(await self._read(RESOURCES[PanelPart.PARTITION]))

    async def timers(self) -> tuple[PartitionTimers, ...]:
        """Return each partition's entry and exit delays, and the hours it is armed and disarmed by itself."""
        return parse_timers(await self._read(RESOURCES[PanelPart.TIMERS]))

    async def devices(self, *kinds: PanelDeviceKind) -> tuple[PanelDevice, ...]:
        """Return how the panel's devices of these kinds are configured, or of every kind.

        Sirens, outputs, keypads, card readers, remote controls, cards, repeaters and modules;
        a request for each kind.
        """
        wanted = kinds or tuple(PanelDeviceKind)
        documents = await asyncio.gather(*(self._read(RESOURCES[kind]) for kind in wanted))
        return tuple(
            device
            for kind, document in zip(wanted, documents, strict=True)
            for device in parse_devices(document, kind)
        )

    async def users(self) -> tuple[PanelUser, ...]:
        """Return the panel's users, by name, and what they may do."""
        return parse_users(await self._read(USERS))

    async def arming_schedule(self) -> tuple[SchedulePeriod, ...]:
        """Return the periods of the week of the arming schedule."""
        return parse_arm_schedule(await self.link.read_json(ARM_SCHEDULE_PATH, optional=True))

    async def mute_schedule(self) -> MuteSchedule | None:
        """Return when the panel keeps its voice quiet; None when it has no such schedule."""
        return parse_mute_schedule(await self.link.read_json(MUTE_SCHEDULE_PATH, optional=True))

    async def options(self) -> PanelOptions | None:
        """Return the panel's own options: its volume and voice, its button, how it treats faults."""
        return parse_options(await self._read(RESOURCES[PanelPart.OPTIONS]))

    async def arming_options(self) -> ArmingOptions | None:
        """Return what the panel checks when arming, and its arming LED."""
        return parse_arming_options(await self._read(RESOURCES[PanelPart.ARMING_OPTIONS]))

    async def fault_checks(self) -> FaultChecks | None:
        """Return which faults the panel looks for by itself."""
        return parse_fault_checks(await self._read(FAULT_CHECKS))

    async def limits(self, part: PanelPart | PanelDeviceKind) -> dict[str, Limits]:
        """Return what the fields of a part take, by the name of the field in its model.

        ``limits(PanelDeviceKind.SIREN)["volume"]`` has the lowest and the highest volume, and
        ``["name"]`` the shortest and the longest name. A field the panel does not describe is
        missing; the dict is empty when it describes none.
        """
        resource = RESOURCES[part]
        document = await self.link.read_json(resource.url("capabilities"), optional=True)
        return parse_limits(document, resource)

    async def arm_progress(self, *partitions: int) -> tuple[ArmProgress, ...]:
        """Return how the arming of these partitions went, or of every partition in use.

        Asked after an arming, it tells whether the exit delay runs, and the faults that kept a
        partition from being armed. Empty when the panel does not tell.
        """
        wanted = partitions or tuple(
            partition.id for partition in await self.partitions() if partition.enabled is not False
        )
        if not wanted:
            return ()
        return parse_arm_progress(await self._ask(ARM_STATUS_PATH, arm_status_query(wanted)))

    async def log(
        self, start: datetime, end: datetime, *, category: LogCategory | None = None, limit: int = LOG_LIMIT
    ) -> tuple[PanelLogEntry, ...]:
        """Return the entries of the panel's log between two moments, in the panel's order.

        ``category`` keeps one class of them (alarms, operations…); ``limit`` is how many are
        read at most, a page at a time. Times should carry their time zone. Empty when the
        panel has no log of its own to search.
        """
        search_id = uuid.uuid4().hex
        entries: list[PanelLogEntry] = []
        position = 0
        while position < limit:
            count = min(LOG_PAGE, limit - position)
            query = log_query(search_id, start, end, category, position, count)
            page = parse_log(await self._ask(LOG_PATH, query))
            entries.extend(page.entries)
            position += page.found
            if not page.found or not page.more:
                break
        return tuple(entries[:limit])

    # -------------------------------------------------------------- changes

    @untried
    async def change_zone(
        self,
        zone: ZoneConfig | int,
        *,
        name: str | None = None,
        enabled: bool | None = None,
        delay: int | None = None,
        chime: bool | None = None,
    ) -> ZoneConfig:
        """Change a zone (its configuration or its ``id``), and return it as the panel keeps it.

        ``delay`` is which entry delay of its partition it waits for, 1 or 2; only a zone of the
        type ``Delay`` has one. A zone with ``enabled=False`` guards nothing until it is enabled
        again, armed or not: to leave it out of one arming, bypass it instead.
        """
        number = zone.id if isinstance(zone, ZoneConfig) else zone
        changes = {"name": name, "enabled": enabled, "delay": delay, "chime": chime}
        return zone_config(number, await self._change(RESOURCES[PanelPart.ZONE], number, changes))

    @untried
    async def change_partition(
        self, partition: PartitionConfig | int, *, name: str | None = None, enabled: bool | None = None
    ) -> PartitionConfig:
        """Change a partition (its configuration or its ``id``), and return it as the panel keeps it.

        Not every panel keeps the name with the rest: one that does not raises ``Unsupported``.
        With ``enabled=False`` its zones guard nothing.
        """
        number = _partition(partition)
        changes = {"name": name, "enabled": enabled}
        return partition_config(number, await self._change(RESOURCES[PanelPart.PARTITION], number, changes))

    @untried
    async def change_timers(
        self,
        partition: PartitionConfig | int,
        *,
        entry_delay_1: int | None = None,
        entry_delay_2: int | None = None,
        exit_delay: int | None = None,
        siren_duration: int | None = None,
        auto_arm: bool | None = None,
        auto_arm_at: time | None = None,
    ) -> PartitionTimers:
        """Change the delays of a partition, in seconds, and the hour it arms by itself.

        ``auto_arm_at`` is on the panel's clock. An entry delay is also the time an intruder has
        before the alarm, a short ``siren_duration`` may end it before anyone hears, and
        ``auto_arm=False`` leaves the arming to people.
        """
        number = _partition(partition)
        changes = {
            "entry_delay_1": entry_delay_1,
            "entry_delay_2": entry_delay_2,
            "exit_delay": exit_delay,
            "siren_duration": siren_duration,
            "auto_arm": auto_arm,
            "auto_arm_at": auto_arm_at,
        }
        return partition_timers(number, await self._change(RESOURCES[PanelPart.TIMERS], number, changes))

    @untried
    async def change_device(
        self,
        device: PanelDevice,
        *,
        name: str | None = None,
        enabled: bool | None = None,
        volume: int | None = None,
        duration: int | None = None,
        led: bool | None = None,
        buzzer: bool | None = None,
        arming_beep: bool | None = None,
        arming_light: bool | None = None,
    ) -> PanelDevice:
        """Change a device of :meth:`devices`, and return it as the panel keeps it.

        Every device has a name. ``enabled`` is for a card reader, a remote control or a card: a
        lost remote or card switched off no longer arms or disarms, and one switched on does again,
        with the permissions it had. A siren has ``volume`` (0 mutes its alarms too),
        ``duration`` (how long it sounds), ``led``, ``arming_beep`` and ``arming_light``; a card
        reader ``buzzer`` and ``led``; a keypad ``buzzer``. Anything else its kind does not
        have, or is not for this to change (how long an output stays on, a siren's buzzer),
        raises ``Unsupported`` and writes nothing.
        """
        changes = {
            "name": name,
            "enabled": enabled,
            "volume": volume,
            "duration": duration,
            "led": led,
            "buzzer": buzzer,
            "arming_beep": arming_beep,
            "arming_light": arming_light,
        }
        taken = _CHANGEABLE.get(device.kind, ("name",))
        refused = [field for field, value in changes.items() if value is not None and field not in taken]
        if refused:
            message = f"The {', '.join(refused)} of a device of the kind {device.kind} is not changed here"
            raise Unsupported(message)
        entry = await self._change(RESOURCES[device.kind], device.id, changes)
        return panel_device(device.kind, device.id, entry)

    @untried
    async def change_options(
        self,
        *,
        volume: int | None = None,
        voice_prompts: bool | None = None,
        faults_on_disarm: bool | None = None,
    ) -> None:
        """Change how loud the panel is, and what it says; its alarm sound is not a voice prompt."""
        changes = {
            "volume": volume,
            "voice_prompts": voice_prompts,
            "faults_on_disarm": faults_on_disarm,
        }
        await self._change(RESOURCES[PanelPart.OPTIONS], None, changes)

    @untried
    async def keep_arming_light(self, *, on: bool) -> None:
        """Keep the panel's arming LED lit while it is armed, or not."""
        await self._change(RESOURCES[PanelPart.ARMING_OPTIONS], None, {"light_stays_on": on})

    @not_yet("POST", "/ISAPI/SecurityCP/Configuration/users")
    async def add_user(self, name: str, password: str) -> None:
        """Not implemented yet: add a user of the panel."""

    @not_yet("PUT", "/ISAPI/SecurityCP/Configuration/users/<ID>")
    async def change_user(self, user: int, *, name: str | None = None, password: str | None = None) -> None:
        """Not implemented yet: change a user of the panel (:meth:`users`)."""

    @not_yet("DELETE", "/ISAPI/SecurityCP/Configuration/users/<ID>")
    async def remove_user(self, user: int) -> None:
        """Not implemented yet: remove a user of the panel."""

    # -------------------------------------------------------------- requests

    async def _read(self, resource: Resource) -> object:
        """Return the document of a resource; None when the panel does not have it."""
        return await self.link.read_json(resource.url(), optional=True)

    async def _ask(self, path: str, query: dict[str, Any]) -> object:
        """Return the answer to a read that takes a body; None when the panel does not know it."""
        try:
            reply = await self.link.call(
                "POST", path, body=json.dumps(query), content_type="application/json"
            )
        except Unsupported:
            return None
        try:
            return reply.json()
        except ValueError as err:
            message = f"{path}: invalid JSON"
            raise NotIsapi(message) from err

    async def _change(
        self, resource: Resource, number: int | None, changes: Mapping[str, object]
    ) -> dict[str, Any]:
        """Give the fields of an entry the values that are not None; return the entry as it is then.

        The entry is found in the list of them all: a panel need not read one at ``path/<id>``,
        where it is written. Nothing is written when the entry has the values already. Raises
        ``Unsupported``, before any write, for an entry or a field the panel does not have, and
        ``VerifyMismatch`` for one that did not stick.
        """
        wanted = {name: value for name, value in changes.items() if value is not None}
        document = await self.link.read_json(resource.url())
        entry = find_entry(document, resource, number)
        if entry is None:
            message = f"{resource.path} has no {resource.root} {'' if number is None else number}".rstrip()
            raise Unsupported(message)
        try:
            edits = edits_of(entry, resource, wanted)
        except KeyError as err:
            message = f"{resource.root} has no {err.args[0]}"
            raise Unsupported(message) from err
        if not edits:
            return entry
        for edit in edits:
            edit.apply()
        body = json.dumps({resource.root: entry} if resource.listed else document)
        await self.link.call("PUT", resource.url(number), body=body, content_type="application/json")
        kept = find_entry(await self.link.read_json(resource.url()), resource, number) or {}
        for edit in edits:
            if not edit.kept_by(kept):
                # Only named: a name may be a person's
                message = f"{resource.root}: {edit.key} did not stick"
                raise VerifyMismatch(message, 200, "verify", element=edit.key)
        return kept


_CHANGEABLE: Final[Mapping[PanelDeviceKind, tuple[str, ...]]] = {
    PanelDeviceKind.SIREN: ("name", "volume", "duration", "led", "arming_beep", "arming_light"),
    PanelDeviceKind.KEYPAD: ("name", "buzzer"),
    PanelDeviceKind.CARD_READER: ("name", "enabled", "led", "buzzer"),
    PanelDeviceKind.REMOTE: ("name", "enabled"),
    PanelDeviceKind.CARD: ("name", "enabled"),
}
"""What :meth:`AlarmPanelConfig.change_device` changes of each kind; of any other, its name alone.

Left out though a panel would take it: a siren's buzzer, lamp and tamper alarm, which are part of
the alarm; how long an output stays on, which may be how long a door or a gate stays open; what a
card or a remote control may do; and whether a keypad's keys arm and disarm."""


def _partition(partition: PartitionConfig | int) -> int:
    """Return the number of a partition."""
    return partition.id if isinstance(partition, PartitionConfig) else partition
