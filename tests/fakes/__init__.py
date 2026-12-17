"""Doubles of the devices for the tests: they behave as the measured ones.

- ``door``: a door station's SIP side on loopback (registers, keeps alive, calls, cancels,
  hangs up, receives RTP), with its captured INVITE and SDP.
- ``isapi``: an ISAPI device over HTTP with digest authentication, serving the anonymized
  answers of real devices in ``fixtures/``, a JSON file per profile that ``profiles`` reads
  (``door_station`` is a DS-KD8003; ``reports/`` holds those made from device reports,
  ``profiles.report_profiles()``).
- ``talk``: the two-way audio endpoint, whose upload an HTTP test server cannot serve.
- ``sdk``: a device's port 8000, the one of Hikvision's SDK, serving the same answers.
- ``cloud``: Hikvision's cloud for Teams accounts, relaying to the same device.
- ``app_cloud``: the cloud of the Hik-Connect app, relaying to it too; ``app_servers`` has its servers
  of live video, two-way audio and messages.
- ``rtsp``: a camera's RTSP server playing synthetic H.264 that the test pushes.
"""

from tests.fakes.app_cloud import FakeAppCloud
from tests.fakes.app_servers import FakePushServer, FakeStreamServer, FakeTalkServer
from tests.fakes.cloud import FakeCloud
from tests.fakes.door import FULL_OFFER, G711_OFFER, FakeCall, FakeDoorStation
from tests.fakes.isapi import FakeIsapiDevice
from tests.fakes.rtsp import FakeRtspServer
from tests.fakes.sdk import FakeSdkDevice
from tests.fakes.talk import FakeTalkDevice

__all__ = [
    "FULL_OFFER",
    "G711_OFFER",
    "FakeAppCloud",
    "FakeCall",
    "FakeCloud",
    "FakeDoorStation",
    "FakeIsapiDevice",
    "FakePushServer",
    "FakeRtspServer",
    "FakeSdkDevice",
    "FakeStreamServer",
    "FakeTalkDevice",
    "FakeTalkServer",
]
