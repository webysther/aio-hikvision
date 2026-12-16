"""The errors of hikconnect."""

from __future__ import annotations

from aiohttp import ClientError


class HikConnectError(Exception):
    """Anything that went wrong with the cloud."""


class LoginError(HikConnectError, ValueError):
    """The cloud did not let the account in."""


class CaptchaRequired(LoginError):  # noqa: N818  # hikconnect's name
    """The login waits for the code of a captcha."""


class DeviceOffline(HikConnectError):  # noqa: N818  # hikconnect's name
    """The cloud does not reach the device."""


class UnlockError(HikConnectError):
    """The device did not open the door."""


class CallError(HikConnectError):
    """The device did not do what it was asked with its call."""


class IsapiError(HikConnectError):
    """The device refused a request of ISAPI."""


class SnapshotError(HikConnectError):
    """There is no picture, or it cannot be read."""


class StreamError(HikConnectError):
    """There is no live video, or no talk."""


class PushError(HikConnectError):
    """The cloud does not say where its messages are."""


class CloudUnreachable(HikConnectError, ClientError):  # noqa: N818  # named for what happened
    """The cloud does not answer. hikconnect lets the error of aiohttp through: this is one too."""
