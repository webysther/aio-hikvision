"""The errors of aiohikvision: every one is a :class:`HikvisionError`.

The faults a device reports over ISAPI (unreachable, bad credentials, locked out, unsupported…)
are in ``aiohikvision.isapi.wire.faults``; they derive from :class:`HikvisionError` too, so
that a caller can catch everything this library raises with one class.
"""

from __future__ import annotations

from typing import Final

ISSUE_URL: Final = "https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml"
"""Where the report of a device is sent."""

CONFIRM_URL: Final = "https://github.com/webysther/aio-hikvision/issues/new?template=confirm_device.yml"
"""Where somebody says whether a device, or a write never tried on a real one, worked."""

HELP_URL: Final = "https://github.com/webysther/aio-hikvision#when-something-does-not-work"
"""How to help with a device this library does not cover: its report, a test, a device."""


class HikvisionError(Exception):
    """Base of every error raised by aiohikvision."""

    translation_key = "unknown"
    """A key a caller can translate the error with (Home Assistant's exception keys)."""


class MissingExtra(HikvisionError, ImportError):  # noqa: N818  # named for what is missing
    """A part of aiohikvision was used without the extra that installs what it needs.

    The message says how to install it, e.g. ``pip install "aiohikvision[sip]"``.
    """

    translation_key = "missing_extra"

    def __init__(self, extra: str, module: str) -> None:
        """Name the extra to install and the module that is missing."""
        super().__init__(
            f"aiohikvision[{extra}] is needed ({module} is not installed): "
            f'pip install "aiohikvision[{extra}]"',
            name=module,
        )
        self.extra = extra


class SessionsExhausted(HikvisionError):  # noqa: N818  # named for what ran out
    """A device serves no more video sessions now: close a player of it, or share one."""

    translation_key = "sessions_exhausted"


class NotImplementedYet(HikvisionError, NotImplementedError):  # noqa: N818  # named for what it says
    """The device may do it, this library does not yet: nothing was sent.

    The message says how to get it: the report of the device, an issue, a test or a device to try
    it on. :class:`~aiohikvision.isapi.wire.faults.Unsupported` is the other case: the device
    does not have it.
    """

    translation_key = "not_implemented_yet"

    def __init__(self, does: str, method: str, path: str, *, risky: bool = False) -> None:
        """Say what is not implemented, why, and how to help.

        ``does`` is what the request does, as a sentence. A ``risky`` one can lose the device, its
        data or the access to it.
        """
        how = (
            "It was left out on purpose: it can lose the device, its data or your access to it. "
            f"If you need it, say why in an issue ({ISSUE_URL})."
            if risky
            else "It was never tried on a real device. To get it, run "
            "`python -m aiohikvision report <address>` "
            f"and send the report in an issue ({ISSUE_URL}). "
            f"To test a beta, or to lend or donate a device: {HELP_URL}"
        )
        super().__init__(
            f"Not implemented yet, nothing was sent: {does.rstrip('.')} ({method} {path}). {how}"
        )
        self.does = does
        """What the request does."""
        self.method = method
        """Its method: ``PUT``, ``POST`` or ``DELETE``."""
        self.path = path
        """Its path, with the ids as ``<ID>``."""
        self.risky = risky
        """Whether it can lose the device, its data or the access to it."""
