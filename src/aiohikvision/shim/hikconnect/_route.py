"""The cloud as :class:`~aiohikvision.cloud.app.route.HikConnectApp` asks it, each answer in the log.

hikconnect writes what the cloud answered at the debug level, its secrets hidden by ``redact``: the logs its
users post are how a change is checked on a device its maintainer does not have. aiohikvision logs less by
itself, so the stand-in adds these lines.
"""

from __future__ import annotations

import json
import logging
import re
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.cloud.app.live import TOKEN_PATH
from aiohikvision.cloud.app.route import HikConnectApp
from aiohikvision.isapi.wire.scrub import scrubbed_logger
from aiohikvision.shim.hikconnect.redact import mask_serial, redact

if TYPE_CHECKING:
    from collections.abc import Mapping

_LOGGER = scrubbed_logger(__name__)

_ISAPI_FIELDS: Final = ("apiData", "transmissionData")
"""Where a request to the cloud carries the one for the device."""
_SERIAL_IN_PATH: Final = re.compile(r"(?<=/)(?=[^/]*\d)[^/]{8,}(?=/|$)")
"""A serial number in a path of the cloud: the other parts are words, or short as ``v3``."""


class LoggedApp(HikConnectApp):
    """The cloud of the app, with what it answers in the log (debug)."""

    async def _send(self, method: str, path: str, **request: Any) -> tuple[int, bytes]:  # noqa: ANN401
        """Send a request, and write it and its answer in the log."""
        status, payload = await super()._send(method, path, **request)
        if _LOGGER.isEnabledFor(logging.DEBUG):
            _LOGGER.debug(
                "%s %s%s: %s %s",
                method,
                _SERIAL_IN_PATH.sub(lambda found: mask_serial(found[0]), path),
                _for_the_device(request.get("data")),
                status,
                _shown(path, payload),
            )
        return status, payload


def _for_the_device(form: Mapping[str, Any] | None) -> str:
    """Return the ISAPI request a form carries, if it does."""
    sent = next((form[name] for name in _ISAPI_FIELDS if name in form), None) if form else None
    return "" if sent is None else f" ({redact(sent)!r})"


def _shown(path: str, payload: bytes) -> str:
    """Return what the log may show of an answer: not the tokens of the streams, nor what is no JSON."""
    try:
        answer = None if path == TOKEN_PATH else json.loads(payload)
    except ValueError:
        answer = None
    return f"({len(payload)} bytes)" if answer is None else repr(redact(answer))
