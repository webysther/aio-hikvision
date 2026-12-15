"""The writes Hikvision documents and this library does not implement yet.

Each has what it does, so that asking for one says what is missing and how to get it
(:class:`~aiohikvision.NotImplementedYet`) instead of failing in silence, and so that the report
of a device lists those the device offers::

    device.not_yet("PUT", "/ISAPI/SecurityCP/control/siren/1")  # raises NotImplementedYet

Those most likely to be asked for have their method in the service they belong to already,
marked with :func:`not_yet` (:data:`NAMED`): ``device.alarm_panel.switch_siren(1, on=True)``
raises the same. What such a method takes may change once it is written for a real device.

Nothing here is sent to a device. A write leaves the table when a service implements it.
"""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final, NoReturn

from aiohikvision._uncovered_table import FLAGS, RISKY, WRITES
from aiohikvision.errors import NotImplementedYet
from aiohikvision.isapi.wire.scrub import scrubbed_logger

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Coroutine, Iterable

_LOGGER = scrubbed_logger(__name__)

_OFFERED = re.compile(r'"?(isSupport\w+)"?(?:\s[^<>]*)?(?:>|\s*:)\s*true\b', re.IGNORECASE)
"""A capability flag that says ``true``, in XML (``<isSupportX>true``) or JSON (``"isSupportX": true``)."""


@dataclass(frozen=True, slots=True)
class UncoveredWrite:
    """A documented write this library does not implement yet."""

    method: str
    """``PUT``, ``POST`` or ``DELETE``; some searches are a ``POST``."""
    path: str
    """Its path, with the ids as ``<ID>``."""
    does: str
    """What it does, in a sentence."""
    flags: tuple[str, ...] = ()
    """The capability flags that announce it (``isSupport…``); empty when none is known."""
    risky: bool = False
    """Whether it can lose the device, its data or the access to it: left out on purpose."""

    def error(self) -> NotImplementedYet:
        """Return the error that says it is not implemented yet, and how to get it."""
        return NotImplementedYet(self.does, self.method, self.path, risky=self.risky)


UNCOVERED: Final[tuple[UncoveredWrite, ...]] = tuple(
    UncoveredWrite(method, path, does, FLAGS.get(path, ()), path in RISKY)
    for path, writes in WRITES.items()
    for method, does in writes.items()
)
"""Every documented write this library does not implement yet, by path."""


NAMED: Final[dict[str, tuple[str, str]]] = {}
"""The methods of the services that raise ``NotImplementedYet``, as ``AlarmPanel.switch_siren``: the
method and path of the write each stands for. Filled as the services are imported."""
_SAID: Final[set[tuple[str, str]]] = set()
"""The writes the log already said are not implemented yet: once each, whatever asks again."""


def refuse(method: str, path: str) -> NoReturn:
    """Raise ``NotImplementedYet`` for a write of the table, and log it once.

    ``ValueError`` for any other request: a service implements it, or it is not documented.
    """
    write = find(method, path)
    if write is None:
        msg = f"{method} {path} is not one of the writes left to implement"
        raise ValueError(msg)
    error = write.error()
    if (write.method, write.path) not in _SAID:
        _SAID.add((write.method, write.path))
        _LOGGER.warning("%s", error)
    raise error


def not_yet[**P, R](
    method: str, path: str
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Coroutine[Any, Any, R]]]:
    """Make a method of a service stand for a write of the table: awaiting it raises (:func:`refuse`).

    Only its signature and its docstring are written. The write leaves the table with the mark,
    when the method is implemented.
    """

    def named(stub: Callable[P, Awaitable[R]]) -> Callable[P, Coroutine[Any, Any, R]]:
        NAMED[stub.__qualname__] = (method, path)

        @functools.wraps(stub)
        async def refused(*_args: P.args, **_kwargs: P.kwargs) -> R:
            refuse(method, path)

        return refused

    return named


def find(method: str, path: str) -> UncoveredWrite | None:
    """Return the write of a method and a path, its ids written or not; None when it is not one of them.

    The query, the case and a trailing slash do not count: ``/ISAPI/Image/channels/1/reset`` is
    ``/ISAPI/Image/channels/<ID>/reset``.
    """
    asked = _segments(path)
    fits = [
        write for write in UNCOVERED if write.method == method.upper() and _fits(_segments(write.path), asked)
    ]
    # ".../batch" is itself before it is an id
    return min(fits, key=lambda write: write.path.count("<"), default=None)


def offered(documents: Iterable[str]) -> tuple[UncoveredWrite, ...]:
    """Return the writes the capability documents of a device announce, by path.

    Not the risky ones: they were left out on purpose, nobody is asked to try them.
    """
    flags = {flag.lower() for document in documents for flag in _OFFERED.findall(document)}
    return tuple(
        write for write in UNCOVERED if not write.risky and any(flag.lower() in flags for flag in write.flags)
    )


def _segments(path: str) -> list[str]:
    """Return the segments of a path, in lower case, without its query."""
    return path.partition("?")[0].strip("/").lower().split("/")


def _fits(known: list[str], asked: list[str]) -> bool:
    """Return whether a path asked for is a known one, any segment standing for an id."""
    return len(known) == len(asked) and all(
        part.startswith("<") or part == given for part, given in zip(known, asked, strict=True)
    )
