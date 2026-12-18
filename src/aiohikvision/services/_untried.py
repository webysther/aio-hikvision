"""The notice of a write nobody is known to have tried on a real device.

Such a write follows what Hikvision documents: no device of ours has it, and no other project
the library learnt from sends it. It is sent all the same; the log says so, once for each, so
that whoever uses it checks the device and tells us whether it worked. Take the mark off once
somebody did.
"""

from __future__ import annotations

import functools
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.errors import CONFIRM_URL, HELP_URL
from aiohikvision.isapi.wire.scrub import scrubbed_logger

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine

_LOGGER = scrubbed_logger(__name__)

UNTRIED: Final[set[str]] = set()
"""The methods marked with :func:`untried`, as the log names them: ``Ptz.move_to``."""
_SAID: Final[set[str]] = set()
"""What the log already said: once each, however many times it is written."""


def say_untried(name: str) -> None:
    """Say in the log, once, that a write was never tried on a real device."""
    if name in _SAID:
        return
    _SAID.add(name)
    _LOGGER.warning(
        "%s was never tried on a real device, it follows what Hikvision documents: check on the device that "
        "it did what you asked. Tell us whether it worked in an issue (%s), with the report of "
        "`python -m aiohikvision report <address>`, and this notice goes away. "
        "To test a beta, or to lend or donate a device: %s",
        name,
        CONFIRM_URL,
        HELP_URL,
    )


def untried[**P, R](write: Callable[P, Awaitable[R]]) -> Callable[P, Coroutine[Any, Any, R]]:
    """Mark a write nobody is known to have tried: its first use is said in the log, then it is sent."""
    name = write.__qualname__
    if "." not in name:  # a function is named with its module: "temperature_range.write"
        name = f"{write.__module__.rpartition('.')[2]}.{name}"
    UNTRIED.add(name)

    @functools.wraps(write)
    async def said(*args: P.args, **kwargs: P.kwargs) -> R:
        say_untried(name)
        return await write(*args, **kwargs)

    return said
