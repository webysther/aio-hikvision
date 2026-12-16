"""How a camera writes the date and its channel's name over the picture, and where."""

from __future__ import annotations

from typing import TYPE_CHECKING

from aiohikvision.cgi.resources import (
    DATE_OVERLAY,
    DATE_STYLE,
    NAME_OVERLAY,
    date_style,
    date_style_code,
)
from aiohikvision.parsers.overlays import (
    DATE,
    NAME,
    OVERLAYS,
    TWELVE_HOURS,
    TWENTY_FOUR_HOURS,
    parse_overlay_parts,
    parse_overlays,
    position_edits,
)
from aiohikvision.services._untried import untried
from aiohikvision.services.write import patch_and_verify

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.overlays import PictureOverlays


class Overlays:
    """The date and name overlays of the channels of a device.

    Showing or hiding them is the settings ``date_overlay`` and ``name_overlay``
    (:class:`~aiohikvision.services.settings.Settings`); the texts are
    :class:`~aiohikvision.services.media.Image`'s.
    """

    def __init__(self, link: IsapiLink) -> None:
        """Talk to the device through its link."""
        self.link = link

    async def read(self, channel: int = 1) -> PictureOverlays | None:
        """Return the date and name overlays of a channel; None when the device has none."""
        if self.link.cgi:
            date = await self.link.read_xml(DATE_OVERLAY.format(channel=channel), optional=True)
            name = await self.link.read_xml(NAME_OVERLAY.format(channel=channel), optional=True)
            if date is None and name is None:
                return None
            style = date_style(date.text(DATE_STYLE)) if date is not None else None
            return parse_overlay_parts(date, name, None, style=style)
        document = await self.link.read_xml(OVERLAYS.format(channel=channel), optional=True)
        return parse_overlays(document) if document is not None else None

    async def date_styles(self, channel: int = 1) -> tuple[str, ...]:
        """Return the ways a channel can write the date; empty when it does not say."""
        if self.link.cgi:
            path = f"{DATE_OVERLAY.format(channel=channel)}/capabilities"
            document = await self.link.read_xml(path, optional=True)
            codes = document.options(DATE_STYLE) if document is not None else []
            return tuple(style for code in codes if (style := date_style(code)) is not None)
        path = f"{OVERLAYS.format(channel=channel)}/capabilities"
        document = await self.link.read_xml(path, optional=True)
        return tuple(document.options(f"{DATE}/dateStyle")) if document is not None else ()

    @untried
    async def change_date(
        self,
        channel: int = 1,
        *,
        style: str | None = None,
        twelve_hours: bool | None = None,
        weekday: bool | None = None,
        position: tuple[int, int] | None = None,
    ) -> None:
        """Change how the date and time are written, or where, and read them back.

        Raises ``Unsupported`` when the channel does not have what is asked, and
        ``VerifyMismatch`` when the device kept its old value.
        """
        edits = position_edits(DATE, position)
        if style is not None and self.link.cgi:
            edits[f"{DATE}/{DATE_STYLE}"] = date_style_code(style)
        elif style is not None:
            edits[f"{DATE}/dateStyle"] = style
        if twelve_hours is not None:
            edits[f"{DATE}/timeStyle"] = TWELVE_HOURS if twelve_hours else TWENTY_FOUR_HOURS
        if weekday is not None:
            edits[f"{DATE}/displayWeek"] = "true" if weekday else "false"
        await self._write(channel, edits)

    @untried
    async def change_name(
        self, channel: int = 1, *, name: str | None = None, position: tuple[int, int] | None = None
    ) -> None:
        """Change the name of the channel over the picture, or where it is; errors as the date's."""
        edits = position_edits(NAME, position)
        if name is not None:
            edits[f"{NAME}/name"] = name
        await self._write(channel, edits)

    async def _write(self, channel: int, edits: dict[str, str]) -> None:
        """Write elements of the overlays of a channel, if any; those of one overlay at a time."""
        if edits and self.link.cgi:
            path = DATE_OVERLAY if next(iter(edits)).startswith(DATE) else NAME_OVERLAY
            alone = {element.partition("/")[2]: value for element, value in edits.items()}
            await patch_and_verify(self.link, path.format(channel=channel), alone)
        elif edits:
            await patch_and_verify(self.link, OVERLAYS.format(channel=channel), edits)
