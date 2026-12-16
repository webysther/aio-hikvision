"""A stand-in for ``hikconnect.push``: the :class:`Push` of an account, and :func:`parse_message`."""

from __future__ import annotations

import asyncio
import logging
from contextlib import aclosing
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.cloud.app.push import Push as CloudPush
from aiohikvision.models.calls import CallStatus
from aiohikvision.models.cloud import CloudMessageKind
from aiohikvision.parsers import cloud as parsers
from aiohikvision.shim.hikconnect.redact import redact_error

if TYPE_CHECKING:
    from collections.abc import Callable, Mapping

    from aiohikvision.cloud.app.route import HikConnectApp

_LOGGER = logging.getLogger(__name__)

CALL_WORDS: Final = {
    CallStatus.IDLE: "idle",
    CallStatus.RINGING: "ringing",
    CallStatus.ON_CALL: "call in progress",
}
"""hikconnect's word for where a call stands."""
RETRY_AFTER: Final = 120.0
"""Seconds before another try once the account is refused: hikconnect waits as long at most."""

_STATE_NAMES: Final = {
    "client": "dev_serial",
    "session": "session_key",
    "client_id": "devid",
    "master_key": "masterkey",
    "made_at": "update_time",
}
"""hikconnect's name for each part of the state: the one it kept goes on being used, and the other way."""
_TIME: Final = "update_time"


class Push:
    """The messages of an account: :meth:`run` follows them until it is cancelled.

    ``state`` is what ``on_state`` was last given, before a restart: without it the cloud makes another
    client. One hikconnect kept is as good.
    """

    def __init__(
        self,
        route: Callable[[], HikConnectApp],
        on_message: Callable[[dict[str, Any]], object],
        state: Mapping[str, Any] | None = None,
        on_state: Callable[[dict[str, Any]], object] | None = None,
    ) -> None:
        """Follow the account ``route`` finds at each start: a login may change it."""
        self._route = route
        self.on_message = on_message
        self.state: dict[str, Any] = dict(state or {})
        self.on_state = on_state
        self.connected = asyncio.Event()
        """Set while messages may come."""

    async def run(self) -> None:
        """Hand each message to ``on_message`` as the cloud wrote it, connecting again when it is lost."""
        while True:
            try:
                await self._follow()
            except Exception as err:  # noqa: BLE001  # as hikconnect: the messages never stop for good
                _LOGGER.warning("The messages of the cloud stopped: %s", redact_error(err))
            await asyncio.sleep(RETRY_AFTER)

    async def _follow(self) -> None:
        known = {
            ours: str(self.state[theirs]) for ours, theirs in _STATE_NAMES.items() if theirs in self.state
        }
        push = CloudPush(self._route(), known, self._keep, connected=self.connected)
        async with aclosing(push.documents()) as documents:
            async for document in documents:
                try:
                    self.on_message(document)
                except Exception:
                    _LOGGER.exception("The callback of a message failed")

    def _keep(self, state: dict[str, str]) -> None:
        """Keep the state under hikconnect's names; what the cloud does not take any more is left out."""
        self.state = {_STATE_NAMES[name]: value for name, value in state.items() if value}
        if _TIME in self.state:
            self.state[_TIME] = int(self.state[_TIME])
        if self.on_state is not None:
            self.on_state(dict(self.state))


def parse_message(message: dict[str, Any]) -> dict[str, Any]:
    """Read a message; ``type`` says what it is about.

    - ``call``: ``serial``, ``channel`` and ``status``, as ``HikConnect.get_call_status()`` says it;
    - ``alarm``: ``serial``, ``channel``, ``alarm_type`` (10002 is motion) and ``message``;
    - ``offline``: ``serial``;
    - ``status``: ``serial``, ``kind`` and ``content``, of an alarm panel or a module of an indoor station;
    - ``other``: nothing more.
    """
    read = parsers.parse_message(message)
    about: dict[str, Any] = {"type": read.kind.value}
    if read.kind is CloudMessageKind.OTHER:
        return about
    about["serial"] = read.serial or ""
    if read.kind is CloudMessageKind.STATUS:
        return about | {"kind": read.topic, "content": read.content}
    if read.kind is CloudMessageKind.OFFLINE:
        return about
    about["channel"] = read.channel
    if read.call is not None:
        return about | {"status": CALL_WORDS[read.call]}
    return about | {"alarm_type": read.alarm, "message": read.text}
