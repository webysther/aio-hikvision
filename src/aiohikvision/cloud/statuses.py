"""What the cloud answers when it does not do what it was asked."""

from __future__ import annotations

import re
from http import HTTPStatus
from typing import Final

from aiohikvision.errors import HikvisionError
from aiohikvision.isapi.wire.codes import ERROR_CODES
from aiohikvision.isapi.wire.faults import BadCredentials, DeviceRejected, Forbidden, Unreachable

OK: Final = "0"
"""The ``errorCode`` of a request that was done."""

TOKEN_REFUSED: Final = frozenset({"OPEN000006", "OPEN000007"})
"""The token expired, or is not one: nothing was relayed, and another one may do."""

_KEYS_REFUSED: Final = frozenset({"OPEN000001", "OPEN000002", "OPEN000003", "OPEN300002"})
"""No such ``appKey``, not its ``secretKey``, no such user."""

_NOT_ALLOWED: Final = frozenset({"OPEN000021", "OPEN000022"})
"""The account may not see, or not change, the device."""

_NO_ANSWER: Final = frozenset(
    {
        "LAP000004",  # the cloud timed out
        "OPEN000000",  # its own failure
        "OPEN000009",  # its network
        "OPEN000018",
        "OPEN000019",
        "OPEN000550",  # the device did not answer it
        "OPEN000554",  # the device is offline
        "OPEN000555",  # the device timed out
        "EVZ20007",
        "EVZ20008",
    }
)
"""The cloud or the device did not answer: the same request may work later."""

_DEVICE_SAID: Final = re.compile(r"THD_ISAPI_(0x[0-9A-Fa-f]+)")
"""A refusal of the device itself, with the number of ISAPI for it."""


class CaptchaNeeded(BadCredentials):
    """The cloud lets the account in only with the code a person reads from a picture.

    ``await account.captcha()`` gives the picture, ``await account.answer_captcha(code)`` logs in.
    Nothing is asked of the cloud meanwhile.
    """

    translation_key = "captcha_needed"


class VerificationCodeNeeded(HikvisionError):  # noqa: N818  # named for what is missing
    """The device encrypts its pictures ("Image and Video Encryption"), and they cannot be read.

    Its verification code is missing, or is not the one given: it is on the label of the device,
    or was chosen when the device was linked to Hik-Connect.
    """

    translation_key = "verification_code_needed"


class RelayRefused(DeviceRejected):
    """The cloud did not do what it was asked, for a reason of its own."""

    def __init__(self, code: str, message: str) -> None:
        """Keep the code; its HTTP status is the one of a gateway that failed."""
        super().__init__(message, HTTPStatus.BAD_GATEWAY)
        self.code = code
        """The code the cloud gave (``errorCode``, or ``code`` in the cloud of the app)."""


def fault_of(code: str, said: str | None) -> HikvisionError:
    """Return the fault a code of the cloud stands for."""
    message = f"the cloud answered {code}" + (f": {said}" if said else "")
    if code in _KEYS_REFUSED:
        return BadCredentials(message)
    if code in _NOT_ALLOWED:
        return Forbidden(message)
    if code in _NO_ANSWER:
        return Unreachable(message)
    return RelayRefused(code, message)


def device_status_of(code: str) -> dict[str, str | int] | None:
    """Return the status block a refusal of the device stands for; None for a refusal of the cloud."""
    found = _DEVICE_SAID.fullmatch(code)
    if found is None:
        return None
    number = int(found[1], 16)
    sub_status, status = ERROR_CODES.get(number, ("", 0))
    said: dict[str, str | int] = {"errorCode": number}
    return said | {"statusCode": status, "subStatusCode": sub_status} if sub_status else said
