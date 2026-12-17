"""The events of a device by subscription: asked for, they come in the answer, as on its alert stream.

Some devices post there what their alert stream does not bring (the door contacts of a DS-KV6124,
firmware V3.9.0). A device sends a heartbeat as often as asked, so a silence means it went away;
and it holds a subscription cut without a word for three heartbeats, refusing another meanwhile.
What happens until the next one is taken is never sent: ``on_state`` is told of every end.
"""

from __future__ import annotations

import asyncio
from contextlib import asynccontextmanager, suppress
from http import HTTPStatus
from typing import TYPE_CHECKING, Final

from aiohikvision.isapi.wire.faults import DeviceRejected, classify, read_status, says_failure
from aiohikvision.isapi.wire.feed import AlarmFeed, Reconnects
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.isapi.wire.xmlview import XmlError, decode, parse
from aiohikvision.parsers.subscriptions import SUBSCRIBE, parse_refused_events, subscription_document

if TYPE_CHECKING:
    from collections.abc import AsyncIterator

    import aiohttp

    from aiohikvision.errors import HikvisionError
    from aiohikvision.isapi.wire.feed import FrameFixer, FrameHandler, Part, StateHandler
    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.models.events import Subscription

_LOGGER = scrubbed_logger(__name__)

HEARTBEATS_HELD: Final = 3
"""How many heartbeats the device holds a subscription that was cut (measured on a DS-KV6124, V3.9.0)."""
HELD_MARGIN: Final = 3.0
"""Seconds added to that before subscribing again."""
SILENCE_MARGIN: Final = 4.0
"""Seconds added to that many heartbeats before a silent device counts as gone."""
ANSWER_WITHIN: Final = 15.0
"""Seconds to wait for what the device says when it answers with no stream."""
ANSWER_BYTES: Final = 64 * 1024
"""As much of that answer as is read."""


class SubscriptionFeed(AlarmFeed):
    """Keeps a subscription to the events of a device, and delivers them as :class:`AlarmFeed` does."""

    def __init__(
        self,
        link: IsapiLink,
        subscription: Subscription,
        on_frame: FrameHandler,
        on_state: StateHandler,
        *,
        fix: FrameFixer | None = None,
    ) -> None:
        """Subscribe through ``link``, once run; the handlers and ``fix`` are those of :class:`AlarmFeed`.

        Unlike there, ``on_state`` is told each time a subscription ends and the next one is taken, even
        when it worked: read again then what may have changed in between.
        """
        super().__init__(link, on_frame, on_state, SUBSCRIBE, fix=fix)
        self.subscription = subscription
        self.refused: tuple[str, ...] = ()
        """The types the device said it will not send, at the last connection."""

    @property
    def silence_limit(self) -> float:
        """Return how long the device may say nothing before it counts as gone, in seconds."""
        return self.subscription.heartbeat * HEARTBEATS_HELD + SILENCE_MARGIN

    def _reconnects(self) -> Reconnects:
        """Subscribe again only once the device let go of the subscription that ended: every end is a drop."""
        released = self.subscription.heartbeat * HEARTBEATS_HELD + HELD_MARGIN
        return Reconnects(first=released, after_quiet=released, every_end_drops=True)

    @asynccontextmanager
    async def _stream(self) -> AsyncIterator[aiohttp.ClientResponse]:
        """Subscribe; raise what the device says instead, which it may do with a 200."""
        document = subscription_document(self.subscription)
        async with self._link.open_stream(
            self._path, method="POST", body=document, content_type="application/xml"
        ) as response:
            if not response.headers.get("Content-Type", "").lower().startswith("multipart/"):
                raise self._refusal(await _said(response))
            yield response

    def _refusal(self, answer: str) -> HikvisionError:
        """Return the fault of an answer that is no stream of events."""
        status = read_status(answer)
        return classify(HTTPStatus.OK, answer) or DeviceRejected(
            status.status_string or "the device did not take the subscription",
            HTTPStatus.OK,
            status_code=status.status_code,
        )

    def _answered(self, part: Part) -> None:
        """Read what the device says of the subscription: the events it will not send, or its refusal."""
        answer = decode(part.body)
        if says_failure(read_status(answer)):
            raise self._refusal(answer)
        try:
            document = parse(answer)
        except XmlError:
            return
        self.refused = parse_refused_events(document)
        if self.refused:
            _LOGGER.warning(
                "%s will not send these events: %s", self._link.endpoint.host, ", ".join(self.refused)
            )


async def _said(response: aiohttp.ClientResponse) -> str:
    """Return the start of an answer that is no stream; empty when nothing comes."""
    with suppress(TimeoutError):
        async with asyncio.timeout(ANSWER_WITHIN):
            return decode(await response.content.read(ANSWER_BYTES))
    return ""
