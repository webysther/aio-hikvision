"""A thermal camera: what it measures, its rules and alarms, fire, ships and screening.

A thermal camera usually has two channels, the visible picture on the first and the thermal one
on the second: ``channel`` is the thermal one. Temperatures are never converted: each model says
the unit of its own. What a camera does not have reads as None, or empty; changing it raises
``Unsupported``.

A change names only the settings to change: the document is read, those are replaced, the rest
is written back as the camera wrote it, and the document is read again (``VerifyMismatch`` when
the camera kept an old value).
"""

from __future__ import annotations

import asyncio
import json
from contextlib import aclosing
from typing import TYPE_CHECKING, Any, Final, Unpack

import aiohttp

from aiohikvision.isapi.wire.faults import NotIsapi, Unreachable, Unsupported
from aiohikvision.isapi.wire.feed import MultipartSplitter, Part, boundary_of
from aiohikvision.isapi.wire.xmlview import XmlError, decode, parse
from aiohikvision.models.thermal import (
    BlackBody,
    BurnPrevention,
    Compensation,
    FireDetection,
    PictureInPicture,
    Screening,
    ShipDetection,
    ThermalFeature,
    ThermometrySettings,
)
from aiohikvision.parsers.thermal import (
    ALARM_FIELDS,
    ALARM_ITEMS,
    ALARM_RULES_PATH,
    DIFFERENCE_FIELDS,
    DIFFERENCE_ITEMS,
    FUNCTION_PATH,
    HISTORY_PATH,
    LIVE_PATH,
    LIVE_RULE_PATH,
    MODE_FIELDS,
    MODE_PATH,
    PIXELS_PATH,
    PRESET_PATH,
    PRESET_TEMPERATURES_PATH,
    RULE_FIELDS,
    RULE_PATH,
    SCREENING_RESULT_PATH,
    SCREENING_RULE_FIELDS,
    SCREENING_RULE_PATH,
    SCREENING_RULES_PATH,
    SECTIONS,
    SHIP_ADVANCED_FIELDS,
    SHIP_ADVANCED_PATH,
    SHIP_BASIC_FIELDS,
    SHIP_BASIC_PATH,
    SHIP_COUNT_PATH,
    SHIP_SCENES_PATH,
    THERMAL_CAPABILITIES,
    drawing,
    edit,
    edit_item,
    find_item,
    history_query,
    parse_alarm_rules,
    parse_difference_alarms,
    parse_features,
    parse_function,
    parse_history,
    parse_limits,
    parse_measurements,
    parse_pixel_temperatures,
    parse_points,
    parse_preset,
    parse_preset_measurements,
    parse_screening_result,
    parse_screening_rules,
    parse_ship_count,
    parse_ship_scenes,
    read_fields,
)
from aiohikvision.services._untried import untried
from aiohikvision.services.write import VerifyMismatch, patch_json_and_verify
from aiohikvision.uncovered import not_yet

if TYPE_CHECKING:
    from collections.abc import AsyncGenerator, AsyncIterator, Callable, Iterable, Mapping
    from datetime import datetime

    from aiohikvision.isapi.wire.link import IsapiLink, Reply
    from aiohikvision.isapi.wire.xmlview import XmlNode
    from aiohikvision.models.thermal import (
        AlarmRule,
        AlarmRuleChanges,
        BlackBodyChanges,
        BurnPreventionChanges,
        CompensationChanges,
        DifferenceAlarm,
        DifferenceAlarmChanges,
        FireDetectionChanges,
        Limit,
        Measurement,
        MeasuringMode,
        MeasuringPreset,
        PastTemperature,
        PictureInPictureChanges,
        PixelTemperatures,
        Position,
        RuleChanges,
        ScreeningChanges,
        ScreeningResult,
        ScreeningRule,
        ScreeningRuleChanges,
        ShipCount,
        ShipDetectionChanges,
        ShipScene,
        ThermalFunction,
        ThermometryChanges,
    )
    from aiohikvision.parsers.thermal import Field

MEASUREMENT_TIMEOUT: Final = 15.0
"""How many seconds :meth:`Thermal.measurements` waits for the camera to send one: longer than a
camera takes to answer any other request, as it may wait for its next measurement."""


class Thermal:
    """What the thermal channels of a camera measure and watch for, read and changed."""

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the camera through its link."""
        self.link = link

    async def features(self) -> frozenset[ThermalFeature] | None:
        """Return what the camera says it does; None when it has no thermal capabilities.

        A recorder may leave out what the cameras behind it do.
        """
        return parse_features(await self.link.read_xml(THERMAL_CAPABILITIES, optional=True))

    async def limits(self, feature: ThermalFeature, channel: int = 1) -> dict[str, Limit]:
        """Return the choices or the range of each setting of a feature, by its name in the model.

        Empty for a feature without settings of its own (measurements, history, ships), and for one
        the camera does not have.
        """
        section = SECTIONS.get(feature)
        if section is None:
            return {}
        path = f"{section.path.format(channel=channel)}/capabilities"
        return parse_limits(await self.link.read_xml(path, optional=True), section.fields)

    async def function(self, channel: int = 1) -> ThermalFunction | None:
        """Return what the channel runs, on a camera that runs one function at a time."""
        return parse_function(await self.link.read_xml(FUNCTION_PATH.format(channel=channel), optional=True))

    # -------------------------------------------------------- temperatures

    async def measurements(self, channel: int = 1, rule: int | None = None) -> tuple[Measurement, ...]:
        """Return what the rules measure now, or one rule; empty when the camera cannot tell.

        The first answer of :meth:`watch_measurements`. One rule alone can be asked only in the
        expert mode. ``Unreachable`` when no measurement comes in 15 seconds.
        """
        try:
            async with (
                asyncio.timeout(MEASUREMENT_TIMEOUT),
                aclosing(self.watch_measurements(channel, rule)) as answers,
            ):
                async for answer in answers:
                    return answer
        except Unsupported:
            pass
        except TimeoutError as err:
            message = "the camera sent no measurement in time"
            raise Unreachable(message) from err
        return ()

    async def watch_measurements(
        self, channel: int = 1, rule: int | None = None
    ) -> AsyncGenerator[tuple[Measurement, ...]]:
        """Yield what the rules measure each time the camera sends it, until it ends the answer.

        A camera may keep the answer open and go on measuring: close the generator
        (``contextlib.aclosing``) to stop. It waits for as long as the camera is silent.
        """
        path = LIVE_PATH.format(channel=channel)
        if rule is not None:
            path = LIVE_RULE_PATH.format(channel=channel, rule=rule)
        async with self.link.open_stream(path) as response:
            try:
                async for part in _parts_as_they_come(response):
                    if measured := parse_measurements(_json(part)):
                        yield measured
            except (aiohttp.ClientError, OSError) as err:
                message = f"the measurements stopped: {type(err).__name__}"
                raise Unreachable(message) from err

    async def preset_measurements(self, preset: int, channel: int = 1) -> tuple[Measurement, ...]:
        """Return what the rules of a preset measure now, in degrees Celsius; empty when it cannot tell."""
        path = PRESET_TEMPERATURES_PATH.format(channel=channel, preset=preset)
        return parse_preset_measurements(await self.link.read_json(path, optional=True), preset)

    async def history(
        self, preset: int, since: datetime, rules: Iterable[int], channel: int = 1
    ) -> tuple[PastTemperature, ...]:
        """Return what rules of a preset measured since a time; empty when the camera keeps none.

        ``since`` is sent as it is, with its offset when it has one.
        """
        query = history_query(preset, since, rules)
        path = HISTORY_PATH.format(channel=channel)
        try:
            reply = await self.link.write_xml(path, query, "POST")
        except Unsupported:
            return ()
        return parse_history(_xml(path, reply.body))

    async def pixel_temperatures(self, channel: int = 1) -> PixelTemperatures | None:
        """Take a picture with the temperature of each pixel, as the camera packs them; None without any."""
        path = PIXELS_PATH.format(channel=channel)
        try:
            reply = await self.link.read_bytes(path)
        except Unsupported:
            return None
        description, *others = _parts(reply)
        taken = parse_pixel_temperatures(_json(description), others)
        if taken is None:
            message = f"{path}: no temperatures in the answer"
            raise NotIsapi(message)
        return taken

    # --------------------------------------------------------------- rules

    async def mode(self, channel: int = 1) -> MeasuringMode | None:
        """Return whether the channel measures the whole picture or by the rules of its presets."""
        document = await self.link.read_xml(MODE_PATH.format(channel=channel), optional=True)
        return None if document is None else read_fields(document, MODE_FIELDS)["mode"]

    @untried
    async def set_mode(self, mode: MeasuringMode, channel: int = 1) -> None:
        """Measure the whole picture (normal), or by the rules of the presets (expert)."""
        await self._change(MODE_PATH.format(channel=channel), MODE_FIELDS, {"mode": mode})

    @not_yet("PUT", "/ISAPI/Thermal/channels/<ID>/Correction")
    async def correct(self, channel: int = 1) -> None:
        """Not implemented yet: correct the thermal picture now: it freezes a moment."""

    async def preset(self, preset: int, channel: int = 1) -> MeasuringPreset | None:
        """Return the rules of a preset: where each measures, and how."""
        path = PRESET_PATH.format(channel=channel, preset=preset)
        return parse_preset(await self.link.read_xml(path, optional=True), preset)

    @untried
    async def change_rule(
        self,
        preset: int,
        rule: int,
        channel: int = 1,
        *,
        points: tuple[Position, ...] | None = None,
        **changes: Unpack[RuleChanges],
    ) -> None:
        """Change a rule of a preset: its settings, and where it is drawn (``points``).

        The points are on the screen of the preset (:attr:`MeasuringPreset.width`): one for a
        point, two for a line, three or more for an area.
        """
        path = RULE_PATH.format(channel=channel, preset=preset, rule=rule)
        await self._change(path, RULE_FIELDS, changes, points=points)

    async def alarm_rules(self, preset: int, channel: int = 1) -> tuple[AlarmRule, ...]:
        """Return when each rule of a preset raises a pre-alarm and an alarm."""
        path = ALARM_RULES_PATH.format(channel=channel, preset=preset)
        return parse_alarm_rules(await self.link.read_xml(path, optional=True))

    @untried
    async def change_alarm_rule(
        self, preset: int, rule: int, channel: int = 1, **changes: Unpack[AlarmRuleChanges]
    ) -> None:
        """Change when a rule of a preset raises its alarms."""
        path = ALARM_RULES_PATH.format(channel=channel, preset=preset)
        await self._change(path, ALARM_FIELDS, changes, item=(ALARM_ITEMS, rule))

    async def difference_alarms(self, preset: int, channel: int = 1) -> tuple[DifferenceAlarm, ...]:
        """Return when the difference between two rules of a preset raises an alarm."""
        path = ALARM_RULES_PATH.format(channel=channel, preset=preset)
        return parse_difference_alarms(await self.link.read_xml(path, optional=True))

    @untried
    async def change_difference_alarm(
        self, preset: int, alarm: int, channel: int = 1, **changes: Unpack[DifferenceAlarmChanges]
    ) -> None:
        """Change when the difference between two rules of a preset raises an alarm."""
        path = ALARM_RULES_PATH.format(channel=channel, preset=preset)
        await self._change(path, DIFFERENCE_FIELDS, changes, item=(DIFFERENCE_ITEMS, alarm))

    # ------------------------------------------------ settings of a channel

    async def thermometry(self, channel: int = 1) -> ThermometrySettings | None:
        """Return how the channel measures: its unit, range, emissivity, distance and alarms."""
        return await self._settings(ThermalFeature.THERMOMETRY, ThermometrySettings, channel)

    @untried
    async def change_thermometry(self, channel: int = 1, **changes: Unpack[ThermometryChanges]) -> None:
        """Change how the channel measures."""
        await self._change_settings(ThermalFeature.THERMOMETRY, channel, changes)

    async def fire_detection(self, channel: int = 1) -> FireDetection | None:
        """Return how the channel detects fire and smoke."""
        return await self._settings(ThermalFeature.FIRE_DETECTION, FireDetection, channel)

    @untried
    async def change_fire_detection(self, channel: int = 1, **changes: Unpack[FireDetectionChanges]) -> None:
        """Change how the channel detects fire and smoke, or switch it."""
        await self._change_settings(ThermalFeature.FIRE_DETECTION, channel, changes)

    async def burn_prevention(self, channel: int = 1) -> BurnPrevention | None:
        """Return how the channel protects its sensor from the sun and other hot sources."""
        return await self._settings(ThermalFeature.BURN_PREVENTION, BurnPrevention, channel)

    @untried
    async def change_burn_prevention(
        self, channel: int = 1, **changes: Unpack[BurnPreventionChanges]
    ) -> None:
        """Change how the channel protects its sensor; off, the sun can damage it."""
        await self._change_settings(ThermalFeature.BURN_PREVENTION, channel, changes)

    async def picture_in_picture(self, channel: int = 1) -> PictureInPicture | None:
        """Return how the thermal and the visible picture are laid over each other."""
        return await self._settings(ThermalFeature.PICTURE_IN_PICTURE, PictureInPicture, channel)

    @untried
    async def change_picture_in_picture(
        self, channel: int = 1, **changes: Unpack[PictureInPictureChanges]
    ) -> None:
        """Change how the thermal and the visible picture are laid over each other."""
        await self._change_settings(ThermalFeature.PICTURE_IN_PICTURE, channel, changes)

    # ----------------------------------------------------------- screening

    async def screening(self, channel: int = 1) -> Screening | None:
        """Return how the channel measures the temperature of the people who pass."""
        return await self._settings(ThermalFeature.SCREENING, Screening, channel)

    @untried
    async def change_screening(self, channel: int = 1, **changes: Unpack[ScreeningChanges]) -> None:
        """Change how the channel measures the temperature of people, or switch it."""
        await self._change_settings(ThermalFeature.SCREENING, channel, changes)

    async def screening_rules(self, channel: int = 1) -> tuple[ScreeningRule, ...]:
        """Return the areas where people are measured, and the temperature that raises the alarm of each."""
        path = SCREENING_RULES_PATH.format(channel=channel)
        return parse_screening_rules(await self.link.read_xml(path, optional=True))

    @untried
    async def change_screening_rule(
        self, rule: int, channel: int = 1, **changes: Unpack[ScreeningRuleChanges]
    ) -> None:
        """Change an area where people are measured."""
        path = SCREENING_RULE_PATH.format(channel=channel, rule=rule)
        await self._change(path, SCREENING_RULE_FIELDS, changes)

    async def screening_result(self, rule: int, channel: int = 1) -> ScreeningResult | None:
        """Return what an area measured last, without the pictures the camera sends with it."""
        path = SCREENING_RESULT_PATH.format(channel=channel, rule=rule)
        try:
            reply = await self.link.read_bytes(path)
        except Unsupported:
            return None
        return parse_screening_result(_xml(path, _parts(reply)[0].body))

    async def compensation(self, channel: int = 1) -> Compensation | None:
        """Return how the temperature of a body is corrected for its surroundings."""
        return await self._settings(ThermalFeature.COMPENSATION, Compensation, channel)

    @untried
    async def change_compensation(self, channel: int = 1, **changes: Unpack[CompensationChanges]) -> None:
        """Change how the temperature of a body is corrected."""
        await self._change_settings(ThermalFeature.COMPENSATION, channel, changes)

    async def black_body(self, channel: int = 1) -> BlackBody | None:
        """Return the black body the camera calibrates itself on."""
        return await self._settings(ThermalFeature.BLACK_BODY, BlackBody, channel)

    @untried
    async def change_black_body(self, channel: int = 1, **changes: Unpack[BlackBodyChanges]) -> None:
        """Change what the camera knows of its black body: a wrong value makes every temperature wrong."""
        await self._change_settings(ThermalFeature.BLACK_BODY, channel, changes)

    # --------------------------------------------------------------- ships

    async def ship_detection(self, channel: int = 1) -> ShipDetection | None:
        """Return how the channel detects ships."""
        basic = await self.link.read_json(SHIP_BASIC_PATH.format(channel=channel), optional=True)
        if not isinstance(basic, dict):
            return None
        advanced = await self.link.read_json(SHIP_ADVANCED_PATH.format(channel=channel), optional=True)
        return ShipDetection(
            channel,
            **read_fields(basic.get("basicParam"), SHIP_BASIC_FIELDS),
            **read_fields(
                advanced.get("advanceParam") if isinstance(advanced, dict) else None, SHIP_ADVANCED_FIELDS
            ),
        )

    @untried
    async def change_ship_detection(self, channel: int = 1, **changes: Unpack[ShipDetectionChanges]) -> None:
        """Change how the channel detects ships, or switch it."""
        _something(changes)
        for path, root, fields in (
            (SHIP_BASIC_PATH, "basicParam", SHIP_BASIC_FIELDS),
            (SHIP_ADVANCED_PATH, "advanceParam", SHIP_ADVANCED_FIELDS),
        ):
            edits = {fields[name].element: value for name, value in changes.items() if name in fields}
            if edits:
                await patch_json_and_verify(self.link, path.format(channel=channel), root, edits)

    async def ship_scenes(self, channel: int = 1) -> tuple[ShipScene, ...]:
        """Return the views where the channel detects ships."""
        path = SHIP_SCENES_PATH.format(channel=channel)
        return parse_ship_scenes(await self.link.read_json(path, optional=True))

    async def ship_count(self, scene: int, channel: int = 1) -> ShipCount | None:
        """Return how many ships a scene counted, by the way they went."""
        path = SHIP_COUNT_PATH.format(channel=channel, scene=scene)
        return parse_ship_count(await self.link.read_json(path, optional=True))

    # ------------------------------------------------------------- helpers

    async def _settings[M](self, feature: ThermalFeature, model: Callable[..., M], channel: int) -> M | None:
        """Read the settings of a feature as their model; None when the channel does not have it."""
        section = SECTIONS[feature]
        document = await self.link.read_xml(section.path.format(channel=channel), optional=True)
        return None if document is None else model(channel, **read_fields(document, section.fields))

    async def _change_settings(
        self, feature: ThermalFeature, channel: int, changes: Mapping[str, Any]
    ) -> None:
        section = SECTIONS[feature]
        await self._change(section.path.format(channel=channel), section.fields, changes)

    async def _change(
        self,
        path: str,
        fields: Mapping[str, Field],
        changes: Mapping[str, Any],
        *,
        item: tuple[str, int] | None = None,
        points: tuple[Position, ...] | None = None,
    ) -> None:
        """Replace settings of a document, or of one ``item`` of its list, and check that they took.

        An item is the path of the list's elements and the id of one. ``points`` draws the rule
        the document holds.
        """
        if points is None:
            _something(changes)
        text = (await self.link.call("GET", path)).text
        texts = {fields[name].element: fields[name].write(value) for name, value in changes.items()}
        if item is not None:
            written = edit_item(text, *item, texts)
        elif points is not None:
            drawn, blocks = drawing(_xml(path, text), points)
            written = edit(text, {**texts, **drawn}, blocks)
        else:
            written = edit(text, texts)
        await self.link.write_xml(path, written)
        kept = _xml(path, (await self.link.call("GET", path)).text)
        _check(path, kept if item is None else find_item(kept, *item), fields, texts)
        if points is not None and parse_points(kept) != tuple(points):
            message = f"{path} kept its old points"
            raise VerifyMismatch(message, 200, "verify", element="RegionCoordinatesList")


def _something(changes: Mapping[str, Any]) -> None:
    """Raise ``ValueError`` for a change that names no setting: nothing would be written."""
    if not changes:
        message = "name at least one setting to change"
        raise ValueError(message)


def _check(path: str, kept: XmlNode | None, fields: Mapping[str, Field], texts: Mapping[str, str]) -> None:
    """Raise ``VerifyMismatch`` for a setting the camera reads back otherwise.

    Compared as values: ``0.90`` is what ``0.9`` was written as, and case does not count. A
    setting it no longer shows is not checked.
    """
    for field in fields.values():
        actual = kept.text(field.element) if kept is not None else None
        if actual is None or field.element not in texts:
            continue
        if str(field.read(actual)).lower() != str(field.read(texts[field.element])).lower():
            message = f"{path} kept its old {field.element}"
            raise VerifyMismatch(message, 200, "verify", element=field.element)


def _xml(path: str, document: str | bytes) -> XmlNode:
    """Parse an answer; raise ``NotIsapi`` when it is not XML."""
    try:
        return parse(document)
    except XmlError as err:
        message = f"{path}: {err}"
        raise NotIsapi(message) from err


def _json(part: Part) -> Any:  # noqa: ANN401  # JSON of any shape
    """Return the JSON of a part; None for a part that is something else."""
    try:
        return json.loads(decode(part.body))
    except ValueError:
        return None


def _parts(reply: Reply) -> list[Part]:
    """Return the parts of an answer; the answer itself when it has only one."""
    boundary = boundary_of(reply.content_type)
    found = list(MultipartSplitter(boundary).push(reply.body)) if boundary else []
    return found or [Part({"content-type": reply.content_type}, reply.body)]


async def _parts_as_they_come(response: aiohttp.ClientResponse) -> AsyncIterator[Part]:
    """Yield the parts of an answer as they arrive; the answer itself when it is not in parts."""
    content_type = response.headers.get("Content-Type", "")
    boundary = boundary_of(content_type)
    if boundary is None:
        yield Part({"content-type": content_type}, await response.read())
        return
    splitter = MultipartSplitter(boundary)
    async for chunk in response.content.iter_any():
        for part in splitter.push(chunk):
            yield part
