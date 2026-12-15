"""The fingerprints and faces of persons, and what a reader captures.

The capabilities of a DS-KD8003 (V3.7.3) are its own answer. Everything else is made up, with
the documented fields and the loose types devices use: no device was asked for a fingerprint
or a face. The templates and pictures are a few bytes that stand for them.
"""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, NotIsapi, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.biometrics import (
    BiometricSupport,
    CapturedCard,
    CapturedFace,
    CapturedFingerprint,
    Face,
    FaceCapture,
    Fingerprint,
    FingerprintCount,
    FingerprintFault,
    FingerprintType,
)
from aiohikvision.models.readers import CardKind
from aiohikvision.parsers import biometrics as parsers
from aiohikvision.services.intercom import biometrics as module
from aiohikvision.services.intercom.biometrics import Biometrics, FingerprintRefused
from aiohikvision.services.intercom.screen import PictureRefused
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice
from tests.fakes.isapi import picture_part

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]
type Answer = web.Response

ACCESS = "/ISAPI/AccessControl"
LIBRARY = "/ISAPI/Intelligent/FDLib"
TEMPLATE = b"secret-template\x00\x01"
JPEG = b"\xff\xd8\xff\xe0secret-picture\xff\xd9"
PICTURE = "/LOCALS/pic/enrlFace/0/1.jpg@WEB1"
OK = {"statusCode": 1, "statusString": "OK", "subStatusCode": "ok"}
NOT_SUPPORTED = {"statusCode": 4, "statusString": "Invalid Operation", "subStatusCode": "notSupport"}
NOBODY = {"statusCode": 3, "statusString": "Device Error", "subStatusCode": "captureTimeout"}


def xml(body: str, status: int = 200) -> Answer:
    return web.Response(text=body, status=status, content_type="application/xml")


def in_base64(data: bytes) -> str:
    return base64.b64encode(data).decode()


@dataclass
class Terminal:
    """The persons' fingerprints and faces of a terminal with one reader.

    ``keeps`` False answers every write OK and changes nothing; ``sets`` False has no ``SetUp``;
    ``applied`` and ``removed`` are what it says of its progress, the last one again and again.
    """

    fingers: dict[tuple[str, int], dict[str, Any]] = field(default_factory=dict)
    faces: dict[str, dict[str, Any]] = field(default_factory=dict)
    keeps: bool = True
    sets: bool = True
    lists_fingers: bool = True
    set_answer: dict[str, Any] = field(default_factory=lambda: {"FingerPrintStatus": {"totalStatus": 1}})
    applied: list[dict[str, Any] | None] = field(default_factory=lambda: [None])
    removed: list[str | None] = field(default_factory=lambda: ["processing", "success"])
    face_refusal: dict[str, Any] | None = None
    sends_picture: bool = False

    def attach(self, device: FakeIsapiDevice) -> None:
        self.device = device
        device.responders |= {
            f"{ACCESS}/FingerPrint/Count": self.count,
            f"{ACCESS}/FingerPrintUpload": self.read,
            f"{ACCESS}/FingerPrint/SetUp": self.set_up,
            f"{ACCESS}/FingerPrintDownload": self.download,
            f"{ACCESS}/FingerPrintProgress": self.progress,
            f"{ACCESS}/FingerPrint/Delete": self.delete,
            f"{ACCESS}/FingerPrint/DeleteProcess": self.delete_progress,
            f"{LIBRARY}/FDSearch": self.search,
            f"{LIBRARY}/FaceDataRecord": self.add_face,
            f"{LIBRARY}/FDSetUp": self.change_face,
            f"{LIBRARY}/FDSearch/Delete": self.delete_face,
            PICTURE: lambda *_: web.Response(body=JPEG, content_type="image/jpeg"),
        }

    def count(self, _method: str, _body: str) -> Answer:
        employee = self.device.requests[-1][1].rsplit("=", maxsplit=1)[1]
        held = [finger for number, finger in self.fingers if number == employee]
        entry: dict[str, Any] = {"cardReaderNo": "1", "numberOfFP": len(held)}
        if self.lists_fingers:
            entry["fingerPrintIDs"] = held
        return web.json_response({"FingerPrintCountList": [entry]})

    def read(self, method: str, body: str) -> Answer:
        assert method == "POST"
        asked = json.loads(body)["FingerPrintCond"]
        held = self.fingers.get((asked["employeeNo"], asked["fingerPrintID"]))
        return web.json_response(
            {
                "FingerPrintInfo": {
                    "searchID": asked["searchID"],
                    "status": "OK" if held else "NoFP",
                    "FingerPrintList": [{"cardReaderNo": 1, **held}] if held else None,
                }
            }
        )

    def _set(self, body: str) -> None:
        document = json.loads(body)["FingerPrintCfg"]
        assert document["enableCardReader"] == [1]
        if self.keeps:
            self.fingers[document["employeeNo"], document["fingerPrintID"]] = document

    def set_up(self, method: str, body: str) -> Answer:
        assert method == "POST"
        if not self.sets:
            return web.json_response(NOT_SUPPORTED, status=403)
        self._set(body)
        return web.json_response(self.set_answer)

    def download(self, method: str, body: str) -> Answer:
        assert method == "POST"
        self._set(body)
        return web.Response()  # some say nothing at all

    def progress(self, _method: str, _body: str) -> Answer:
        said = self.applied.pop(0) if len(self.applied) > 1 else self.applied[0]
        if said is None:
            return web.json_response(NOT_SUPPORTED, status=403)
        return web.json_response({"FingerPrintStatus": said})

    def delete(self, method: str, body: str) -> Answer:
        assert method == "PUT"
        document = json.loads(body)["FingerPrintDelete"]
        detail = document["EmployeeNoDetail"]
        assert document["mode"] == "byEmployeeNo"
        assert detail["enableCardReader"] == [1]
        if self.keeps:
            for finger in detail["fingerPrintID"]:
                self.fingers.pop((detail["employeeNo"], finger), None)
        return web.json_response(OK)

    def delete_progress(self, _method: str, _body: str) -> Answer:
        said = self.removed.pop(0) if len(self.removed) > 1 else self.removed[0]
        if said is None:
            return web.json_response(NOT_SUPPORTED, status=403)
        return web.json_response({"FingerPrintDeleteProcess": {"status": said}})

    def search(self, method: str, body: str) -> Answer:
        assert method == "POST"
        asked = json.loads(body)
        assert (asked["FDID"], asked["faceLibType"], asked["maxResults"]) == ("1", "blackFD", 1)
        held = self.faces.get(asked["FPID"])
        document = OK | {"responseStatusStrg": "OK" if held else "NO MATCHES"}
        if held:
            document["MatchList"] = [held]
        if not (held and self.sends_picture):
            return web.json_response(document)
        text = json.dumps(document).encode()
        part = b"--boundary\r\nContent-Type: application/json\r\n\r\n" + text + b"\r\n"
        return web.Response(
            body=part + picture_part(JPEG) + b"--boundary--\r\n",
            headers={"Content-Type": "multipart/form-data; boundary=boundary"},
        )

    def _keep_face(self, body: str) -> Answer:
        if self.face_refusal is not None:
            return web.json_response(self.face_refusal, status=400)
        assert "secret-picture" in body
        record = json.loads(body[body.index("{") : body.index("}") + 1])
        if self.keeps:
            url = f"http://192.0.2.9{PICTURE}"
            self.faces[record["FPID"]] = record | {"faceURL": url, "isInLibrary": "yes"}
        return web.json_response(OK)

    def add_face(self, method: str, body: str) -> Answer:
        assert method == "POST"
        return self._keep_face(body)

    def change_face(self, method: str, body: str) -> Answer:
        assert method == "PUT"
        return self._keep_face(body)

    def delete_face(self, method: str, body: str) -> Answer:
        assert method == "PUT"
        for record in json.loads(body)["FPID"]:
            if self.keeps:
                self.faces.pop(record["value"], None)
        return web.json_response(OK)


@pytest.fixture(autouse=True)
def _no_waiting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Ask a device how far it is again at once, and give up after three times."""
    monkeypatch.setattr(module, "POLL_SECONDS", 0)
    monkeypatch.setattr(module, "MAX_POLLS", 3)


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    async with aiohttp.ClientSession() as client:
        yield client


async def biometrics_of(serve: Serve, session: aiohttp.ClientSession, device: FakeIsapiDevice) -> Biometrics:
    server = await serve(device)
    endpoint = Endpoint("127.0.0.1", server.port or 0)
    return Biometrics(IsapiLink(session, endpoint, device.username, device.password))


@pytest.fixture
def device() -> FakeIsapiDevice:
    return FakeIsapiDevice("camera_g2")


@pytest.fixture
def terminal(device: FakeIsapiDevice) -> Terminal:
    terminal = Terminal()
    terminal.attach(device)
    return terminal


@pytest.fixture
async def biometrics(serve: Serve, session: aiohttp.ClientSession, device: FakeIsapiDevice) -> Biometrics:
    return await biometrics_of(serve, session, device)


# ------------------------------------------------------------------ support


async def test_what_a_door_station_says_it_does(serve, session) -> None:
    biometrics = await biometrics_of(serve, session, FakeIsapiDevice("door_station"))
    assert await biometrics.support() == BiometricSupport(
        fingerprints=True, removes_fingerprints=True, captures_cards=True, captures_fingerprints=True
    )


@pytest.fixture
def _refusing(device: FakeIsapiDevice) -> None:
    """The camera has none of this: it refuses what is sent to it too."""

    def refuse(_method: str, _body: str) -> Answer:
        return web.json_response(NOT_SUPPORTED, status=403)

    for path in (
        f"{ACCESS}/FingerPrintUpload",
        f"{ACCESS}/FingerPrint/SetUp",
        f"{ACCESS}/FingerPrintDownload",
        f"{ACCESS}/FingerPrint/Delete",
        f"{ACCESS}/CaptureFingerPrint",
        f"{ACCESS}/CaptureFaceData",
        f"{LIBRARY}/FDSearch",
        f"{LIBRARY}/FDSearch/Delete",
    ):
        device.responders[path] = refuse


@pytest.mark.usefixtures("_refusing")
async def test_a_device_without_any(biometrics) -> None:
    assert await biometrics.support() is None
    assert await biometrics.fingerprints("7") is None
    assert await biometrics.fingerprint("7", 1) is None
    assert await biometrics.face("7") is None
    assert await biometrics.face_picture("7") is None
    assert await biometrics.face_count() is None
    assert await biometrics.face_capture() is None


@pytest.mark.usefixtures("_refusing")
async def test_a_device_without_any_takes_none(biometrics) -> None:
    for write in (
        biometrics.set_fingerprint("7", 1, TEMPLATE),
        biometrics.remove_fingerprint("7", 1),
        biometrics.set_face("7", JPEG),
        biometrics.remove_face("7"),
        biometrics.capture_card(),
        biometrics.capture_fingerprint(1),
        biometrics.capture_face(),
    ):
        with pytest.raises(Unsupported):
            await write


# ------------------------------------------------------------- fingerprints


async def test_a_fingerprint_is_set_read_and_removed(biometrics, terminal, device) -> None:
    assert await biometrics.fingerprints("7") == (FingerprintCount(0, reader=1),)
    assert await biometrics.fingerprint("7", 2) is None
    await biometrics.set_fingerprint("7", 2, TEMPLATE, kind=FingerprintType.DURESS)
    await biometrics.set_fingerprint("7", 3, TEMPLATE)
    assert await biometrics.fingerprints("7") == (FingerprintCount(2, reader=1, fingers=(2, 3)),)
    assert await biometrics.fingerprint("7", 2) == Fingerprint(2, TEMPLATE, FingerprintType.DURESS, reader=1)
    await biometrics.remove_fingerprint("7", 2)
    # The other finger, and those of the others, stay
    assert list(terminal.fingers) == [("7", 3)]
    removals = [body for _, path, body in device.writes if "FingerPrint/Delete?" in path]
    assert [json.loads(body)["FingerPrintDelete"]["EmployeeNoDetail"] for body in removals] == [
        {"employeeNo": "7", "enableCardReader": [1], "fingerPrintID": [2]}
    ]


async def test_an_older_device_takes_the_fingerprint_another_way(biometrics, terminal) -> None:
    terminal.sets = False
    terminal.applied = [{"totalStatus": 0, "StatusList": []}, {"totalStatus": "1"}]
    await biometrics.set_fingerprint("7", 1, TEMPLATE)
    assert ("7", 1) in terminal.fingers


async def test_a_device_that_does_not_say_how_far_it_is(biometrics, terminal) -> None:
    terminal.sets = False
    await biometrics.set_fingerprint("7", 1, TEMPLATE)
    assert ("7", 1) in terminal.fingers
    terminal.keeps = False  # what it lists tells
    with pytest.raises(VerifyMismatch):
        await biometrics.set_fingerprint("7", 2, TEMPLATE)


@pytest.mark.parametrize(
    ("status", "reader", "fault"),
    [
        ({"StatusList": [{"id": 1, "cardReaderRecvStatus": 3}], "totalStatus": 1}, 1, "poor_quality"),
        ({"StatusList": [{"id": "1", "cardReaderRecvStatus": "4"}], "status": "failed"}, 1, "full"),
        ({"StatusList": [{"cardReaderRecvStatus": 99}], "status": "success"}, None, "other"),
        ({"status": "failed"}, None, "other"),
    ],
)
async def test_a_reader_refuses_a_fingerprint(biometrics, terminal, status, reader, fault) -> None:
    terminal.set_answer = {"FingerPrintStatus": status}
    with pytest.raises(FingerprintRefused, match=fault) as caught:
        await biometrics.set_fingerprint("7", 1, TEMPLATE)
    assert (caught.value.reader, caught.value.fault) == (reader, FingerprintFault(fault))
    assert "secret" not in str(caught.value)


async def test_a_fingerprint_that_does_not_stick(biometrics, terminal) -> None:
    terminal.keeps = False
    with pytest.raises(VerifyMismatch, match="did not stick"):
        await biometrics.set_fingerprint("7", 1, TEMPLATE)
    terminal.fingers["7", 1] = {"fingerPrintID": 1}
    with pytest.raises(VerifyMismatch, match="still there"):
        await biometrics.remove_fingerprint("7", 1)
    # A device that only counts them cannot be checked: its word is taken
    terminal.lists_fingers = False
    await biometrics.set_fingerprint("7", 2, TEMPLATE)
    await biometrics.remove_fingerprint("7", 1)


async def test_a_device_that_never_ends(biometrics, terminal) -> None:
    terminal.set_answer = {"FingerPrintStatus": {"totalStatus": 0}}
    terminal.applied = [{"totalStatus": 0}]
    with pytest.raises(VerifyMismatch, match="still giving"):
        await biometrics.set_fingerprint("7", 1, TEMPLATE)
    terminal.removed = ["processing"]
    with pytest.raises(VerifyMismatch, match="still removing"):
        await biometrics.remove_fingerprint("7", 1)
    terminal.removed = ["failed"]
    with pytest.raises(DeviceRejected, match="did not remove"):
        await biometrics.remove_fingerprint("7", 1)


async def test_a_device_that_cannot_count_takes_a_fingerprint(biometrics, terminal, device) -> None:
    del device.responders[f"{ACCESS}/FingerPrint/Count"]
    terminal.removed = [None]
    await biometrics.set_fingerprint("7", 1, TEMPLATE)
    await biometrics.remove_fingerprint("7", 1)
    assert not terminal.fingers


async def test_what_is_refused_before_anything_is_sent(biometrics, device) -> None:
    for wrong in (
        biometrics.fingerprints(""),
        biometrics.face("7" * 33),
        biometrics.fingerprint("7", 0),
        biometrics.capture_fingerprint(11),
        biometrics.set_fingerprint("7", 1, b""),
        biometrics.set_fingerprint("7", 1, TEMPLATE, readers=()),
        biometrics.set_fingerprint("7", 1, TEMPLATE, kind=FingerprintType.OTHER),
        biometrics.remove_fingerprint("7", 1, readers=(0,)),
        biometrics.set_face("7", JPEG, name="x" * 200),
    ):
        with pytest.raises(ValueError, match=r"employee_no|finger|reader|name"):
            await wrong
    with pytest.raises(PictureRefused):
        await biometrics.set_face("7", b"\x89PNG")
    assert device.requests == []


async def test_an_employee_number_goes_into_the_path_whole(biometrics, device) -> None:
    await biometrics.fingerprints("a/b&c=1")
    assert device.requests[-1][1].endswith("employeeNo=a%2Fb%26c%3D1")


# -------------------------------------------------------------------- faces


async def test_a_face_is_set_read_and_removed(biometrics, terminal, device) -> None:
    assert await biometrics.face("7") is None
    await biometrics.set_face("7", JPEG, name="REDACTED")
    assert await biometrics.face("7") == Face("7", name="REDACTED", recognisable=True, picture_path=PICTURE)
    # Asked of the device itself, whatever host the address names
    assert await biometrics.face_picture("7") == JPEG
    terminal.faces["7"]["bornTime"] = "2000-01-01"
    terminal.faces["8"] = {"FPID": "8"}
    await biometrics.set_face("7", JPEG)
    written = [(method, path) for method, path, _ in device.writes if "FDSearch" not in path]
    assert [entry for entry in written if "FDLib" in entry[1]] == [
        ("POST", parsers.FACE_ADD_PATH),
        ("PUT", parsers.FACE_SET_PATH),
    ]
    # What the device said of the person stays
    assert (terminal.faces["7"]["name"], terminal.faces["7"]["bornTime"]) == ("REDACTED", "2000-01-01")
    await biometrics.remove_face("7")
    assert list(terminal.faces) == ["8"]


async def test_a_device_that_sends_the_picture_along(biometrics, terminal) -> None:
    terminal.sends_picture = True
    terminal.faces["7"] = {"FPID": "7", "isInLibrary": "no"}
    assert await biometrics.face("7") == Face("7", recognisable=False, picture=JPEG)
    assert await biometrics.face_picture("7") == JPEG
    terminal.sends_picture = False
    assert await biometrics.face_picture("7") is None


async def test_a_picture_the_device_refuses(biometrics, terminal) -> None:
    terminal.face_refusal = {"statusCode": 6, "subStatusCode": "SubpicAnalysisModelingError"}
    with pytest.raises(PictureRefused) as caught:
        await biometrics.set_face("7", JPEG)
    assert caught.value.sub_status == "SubpicAnalysisModelingError"
    assert "secret" not in str(caught.value)


async def test_a_face_that_does_not_stick(biometrics, terminal, device) -> None:
    del device.responders[f"{LIBRARY}/FaceDataRecord"]
    with pytest.raises(VerifyMismatch, match="did not stick"):
        await biometrics.set_face("7", JPEG)
    path, content_type, form = device.uploads[-1]
    assert (path, content_type) == (parsers.FACE_ADD_PATH, "multipart/form-data")
    assert b'name="FaceImage"\r\nContent-Type: image/jpeg' in form
    assert b"\r\n\r\n" + JPEG + b"\r\n--" in form
    terminal.keeps = False
    terminal.faces["7"] = {"FPID": "7"}
    with pytest.raises(VerifyMismatch, match="still there"):
        await biometrics.remove_face("7")


async def test_how_many_faces(biometrics, device) -> None:
    device.documents[parsers.FACE_COUNT_PATH] = '{"FDID": "1", "recordDataNumber": "12"}'
    assert await biometrics.face_count() == 12


# ----------------------------------------------------------------- captures


async def test_a_card_is_captured(biometrics, device) -> None:
    answers = [
        web.json_response({"CardInfo": {"cardNo": "1234567890", "cardType": "TypeA_M1"}}),
        web.json_response({"CardInfo": {"cardNo": ""}}),
        web.json_response(NOBODY, status=400),
        web.json_response({"statusCode": 2, "subStatusCode": "deviceBusy"}, status=503),
    ]
    device.responders[f"{ACCESS}/CaptureCardInfo"] = lambda *_: answers.pop(0)
    assert await biometrics.capture_card() == CapturedCard("1234567890", CardKind.M1)
    assert await biometrics.capture_card() is None
    assert await biometrics.capture_card() is None  # nobody came
    with pytest.raises(DeviceRejected):
        await biometrics.capture_card()


async def test_a_finger_is_captured(biometrics, device) -> None:
    data = in_base64(TEMPLATE)
    answers = [
        xml(
            f"<CaptureFingerPrint><fingerData>{data}</fingerData><fingerNo>2</fingerNo>"
            "<fingerPrintQuality>80</fingerPrintQuality></CaptureFingerPrint>"
        ),
        xml("<CaptureFingerPrint><fingerNo>2</fingerNo></CaptureFingerPrint>"),
        xml(
            "<ResponseStatus><statusCode>3</statusCode><subStatusCode>captureTimeout</subStatusCode></ResponseStatus>",
            400,
        ),
        xml(
            "<ResponseStatus><statusCode>2</statusCode><subStatusCode>deviceBusy</subStatusCode></ResponseStatus>",
            503,
        ),
        xml(f"<CaptureFingerPrint><fingerData>{data}"),
    ]
    device.responders[f"{ACCESS}/CaptureFingerPrint"] = lambda *_: answers.pop(0)
    assert await biometrics.capture_fingerprint(2) == CapturedFingerprint(2, TEMPLATE, quality=80)
    assert parse(device.writes[-1][2]).numeric("fingerNo") == 2
    assert await biometrics.capture_fingerprint(2) is None
    assert await biometrics.capture_fingerprint(2) is None  # nobody came
    with pytest.raises(DeviceRejected):
        await biometrics.capture_fingerprint(2)
    with pytest.raises(NotIsapi) as caught:
        await biometrics.capture_fingerprint(2)
    assert data not in str(caught.value)


def capture(progress: int, *, over: bool | None = None, infrared: bool = False) -> str:
    """How far the capture of a face is, as a terminal writes it."""
    ended = "" if over is None else f"<isCurRequestOver>{str(over).lower()}</isCurRequestOver>"
    second = f"<infraredFaceDataUrl>{PICTURE}</infraredFaceDataUrl>" if infrared else ""
    return (
        f"<CaptureFaceData><faceDataUrl>http://192.0.2.9{PICTURE}</faceDataUrl>{second}"
        f"<captureProgress>{progress}</captureProgress>{ended}</CaptureFaceData>"
    )


async def test_a_face_is_captured(biometrics, terminal, device) -> None:
    device.responders[f"{ACCESS}/CaptureFaceData"] = lambda *_: xml(capture(0))
    steps = [capture(40), capture(100, infrared=True)]
    device.responders[f"{ACCESS}/CaptureFaceData/Progress"] = lambda *_: xml(steps.pop(0))
    told: list[int] = []
    assert await biometrics.capture_face(infrared=True, on_progress=told.append) == CapturedFace(JPEG, JPEG)
    assert told == [0, 40, 100]
    assert "<captureInfrared>true<" in next(
        body for _, path, body in device.writes if path.endswith("FaceData")
    )
    steps = [capture(100)]
    assert await biometrics.capture_face() == CapturedFace(JPEG)


async def test_nobody_comes_for_a_face(biometrics, device) -> None:
    answers = [
        xml(capture(0, over=True)),
        web.json_response(NOBODY, status=400),
        web.json_response({"statusCode": 2, "subStatusCode": "deviceBusy"}, status=503),
        xml(capture(0)),
    ]
    device.responders[f"{ACCESS}/CaptureFaceData"] = lambda *_: answers.pop(0)
    assert await biometrics.capture_face() is None
    assert await biometrics.capture_face() is None
    with pytest.raises(DeviceRejected):
        await biometrics.capture_face()
    # And a capture that stays where it was
    device.responders[f"{ACCESS}/CaptureFaceData/Progress"] = lambda *_: xml(capture(0))
    assert await biometrics.capture_face() is None


async def test_a_terminal_that_does_not_say_how_far_a_capture_is(biometrics, device) -> None:
    device.responders[f"{ACCESS}/CaptureFaceData"] = lambda *_: xml(capture(0))
    with pytest.raises(Unsupported, match="how far"):
        await biometrics.capture_face()


# ------------------------------------------------------------------ privacy


def test_no_model_shows_what_is_personal() -> None:
    for shown in (
        Fingerprint(1, TEMPLATE),
        CapturedFingerprint(1, TEMPLATE),
        Face("7", name="secret", picture=JPEG, picture_path="/secret.jpg"),
        CapturedFace(JPEG, JPEG),
        CapturedCard("secret"),
        FaceCapture(100, picture_path="/secret.jpg", infrared_path="/secret.jpg"),
    ):
        assert "secret" not in repr(shown)


async def test_nothing_personal_is_logged(biometrics, terminal, device, caplog) -> None:
    caplog.set_level("DEBUG")
    device.responders[f"{ACCESS}/CaptureFingerPrint"] = lambda *_: xml(
        f"<CaptureFingerPrint><fingerData>{in_base64(TEMPLATE)}</fingerData></CaptureFingerPrint>"
    )
    await biometrics.capture_fingerprint(1)
    await biometrics.set_fingerprint("7", 1, TEMPLATE)
    await biometrics.fingerprint("7", 1)
    await biometrics.set_face("7", JPEG, name="secret-name")
    await biometrics.face_picture("7")
    assert "secret" not in caplog.text
    assert in_base64(TEMPLATE) not in caplog.text


async def test_an_answer_that_is_no_json_keeps_its_text_to_itself(biometrics, device) -> None:
    broken = '{"FingerPrintInfo": {"fingerData": "secret'
    device.responders[f"{ACCESS}/FingerPrintUpload"] = lambda *_: web.Response(text=broken)
    with pytest.raises(NotIsapi) as caught:
        await biometrics.fingerprint("7", 1)
    assert "secret" not in str(caught.value)
    assert caught.value.__cause__ is None


# ---------------------------------------------------------------- documents


def test_a_template_sent_beside_its_document() -> None:
    document = json.dumps(
        {
            "FingerPrintInfo": {
                "status": "OK",
                "FingerPrintList": [{"fingerPrintID": "2", "fingerType": "odd"}],
            }
        }
    ).encode()
    body = (
        b"--boundary\r\nContent-Type: application/json\r\n\r\n"
        + document
        + b"\r\n--boundary\r\nContent-Type: application/octet-stream\r\n\r\n"
        + TEMPLATE
        + b"\r\n--boundary--\r\n"
    )
    answer, files = parsers.read_answer(body, "multipart/mixed; boundary=boundary")
    assert files == (TEMPLATE,)
    assert parsers.parse_fingerprint(answer, files, 2) == Fingerprint(2, TEMPLATE, FingerprintType.OTHER)
    # Another finger than the one asked for is not it
    assert parsers.parse_fingerprint(answer, files, 3) is None
    assert parsers.parse_fingerprint(answer, (), 2) == Fingerprint(2, b"", FingerprintType.OTHER)


def test_odd_documents() -> None:
    with pytest.raises(ValueError, match="Expecting value"):
        parsers.read_answer(b"--x\r\n\r\nnothing\r\n--x--", "multipart/mixed")
    damaged = {"FingerPrintInfo": {"FingerPrintList": {"fingerPrintID": 1, "fingerData": "abcde"}}}
    assert parsers.parse_fingerprint(damaged, (), 1) == Fingerprint(1, b"")
    counts = {"FingerPrintCountList": [{"numberOfFP": "2", "fingerPrintIDs": "3"}, {"cardReaderNo": 1}]}
    assert parsers.parse_counts(counts) == (FingerprintCount(2, fingers=(3,)),)
    assert parsers.face_entry({"MatchList": [{"FPID": "8"}]}, "7") is None
    assert parsers.face_entry({"MatchList": {"name": ""}}, "7") == {"name": ""}
    assert parsers.parse_face_count([]) is None
    assert parsers.local_path("http://[oops/1.jpg") is None
    assert parsers.local_path("1.jpg") is None
    assert parsers.local_path("http://192.0.2.9/pic?id=1") == "/pic?id=1"
    assert parsers.parse_face_capture(parse("<CaptureFaceData/>")) == FaceCapture(0)
