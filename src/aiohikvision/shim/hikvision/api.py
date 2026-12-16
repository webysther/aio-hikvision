"""A stand-in for ``hikvision.api``: ``CreateDevice``, on aiohikvision.

Differs: a device that refuses the account raises ``HikvisionError``, as one out of reach, where hikvision
logs it and goes on; and the log of the application is left as it is set.
"""

from __future__ import annotations

import logging
from typing import Final

from aiohikvision import errors
from aiohikvision.models.detections import Detection
from aiohikvision.parsers.detections import paths
from aiohikvision.parsers.identity import DEVICE_INFO
from aiohikvision.services.write import patch_and_verify
from aiohikvision.shim._background import Connection, address_of, run
from aiohikvision.shim.hikvision.error import HikvisionError, MissingParamError

_LOGGER = logging.getLogger(__name__)

DEFAULT_PORT: Final = 80
DEFAULT_SENS_LEVEL: Final = 1
"""What a sensitivity of 0, which detects nothing, becomes when the motion detection is switched."""

_SENSITIVITY: Final = "MotionDetectionLayout/sensitivityLevel"


class CreateDevice:
    """A camera: its firmware, and its motion detection switched on and off."""

    def __init__(  # as hikvision takes them
        self,
        host: str | None = None,
        port: int | None = DEFAULT_PORT,
        username: str | None = None,
        password: str | None = None,
        is_https: bool = False,  # noqa: FBT001, FBT002
        sensitivity_level: int = DEFAULT_SENS_LEVEL,
        digest_auth: bool = True,  # noqa: FBT001, FBT002
        strict_isapi: bool = True,  # noqa: FBT001, FBT002
    ) -> None:
        """Connect to a camera. ``digest_auth`` and ``strict_isapi`` change nothing: it finds both out."""
        _ = digest_auth, strict_isapi
        if not host:
            msg = "Connection to hikvision failed."
            raise MissingParamError(msg)
        self._sensitivity_level = sensitivity_level
        self._host, port, _ = address_of(host, port)
        try:
            self._connection = Connection(
                self._host, username or "", password or "", port=port, https=is_https
            )
        except errors.HikvisionError as err:
            msg = f"Connection to hikvision {self._host} failed"
            raise HikvisionError(msg, err) from err
        self._hik = self._connection.hik

    def get_version(self) -> str | None:
        """Return the version of the firmware."""
        return self.get_about("firmwareVersion")

    def get_about(self, element_to_query: str | None = None) -> str | None:
        """Return what the device says of itself, or the text of one of its elements; None without it."""
        link = self._hik.device.link
        try:
            if element_to_query is None:
                return run(link.read_text(DEVICE_INFO))
            document = run(link.read_xml(DEVICE_INFO))
        except errors.HikvisionError as err:
            _LOGGER.error("Unable to read %s: %s", self._host, err)  # noqa: TRY400  # said, not a bug
            return None
        nodes = document.walk(element_to_query) if document is not None else ()
        return next((node.value for node in nodes), None)

    def is_motion_detection_enabled(self) -> bool:
        """Return whether the motion detection is on; False when the camera does not say."""
        try:
            state = run(self._hik.device.detections.read(Detection.MOTION))
        except errors.HikvisionError as err:
            _LOGGER.error("Unable to read the motion detection of %s: %s", self._host, err)  # noqa: TRY400
            return False
        return state is not None and state.enabled

    def enable_motion_detection(self) -> None:
        """Turn the motion detection on."""
        self._switch(on=True)

    def disable_motion_detection(self) -> None:
        """Turn the motion detection off."""
        self._switch(on=False)

    def put_motion_detection_xml(self, xml: str) -> None:
        """Write the document of the motion detection as it is given."""
        path = next(iter(paths(Detection.MOTION, 1)))
        try:
            run(self._hik.device.link.write_xml(path, xml))
        except errors.HikvisionError as err:
            _LOGGER.error("Unable to set the motion detection of %s: %s", self._host, err)  # noqa: TRY400

    def _switch(self, *, on: bool) -> None:
        try:
            run(self._switch_motion(on=on))
        except errors.HikvisionError as err:
            _LOGGER.error("Unable to set the motion detection of %s: %s", self._host, err)  # noqa: TRY400

    async def _switch_motion(self, *, on: bool) -> None:
        """Switch the motion detection, giving it a sensitivity when it has none."""
        device = self._hik.device
        for path in paths(Detection.MOTION, 1):
            document = await device.link.read_xml(path, optional=True)
            if document is not None and document.text(_SENSITIVITY) == "0":
                await patch_and_verify(device.link, path, {_SENSITIVITY: str(self._sensitivity_level)})
        await device.detections.switch(Detection.MOTION, on=on)
