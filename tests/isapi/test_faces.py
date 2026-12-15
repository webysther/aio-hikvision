"""Face libraries, the faces in them, the channels that compare, the records and the alerts.

No device with face libraries was measured: every answer below is made up, with the elements a
camera (number ids, 1-based pages) and a recorder (ids of 32 characters, an offset in its times)
use, the loose types and the missing fields. No one in them exists.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, date, datetime, timedelta, timezone
from typing import TYPE_CHECKING, Any

import aiohttp
import pytest
from aiohttp import web

from aiohikvision.isapi.wire.faults import DeviceRejected, Forbidden, NotIsapi, Unsupported
from aiohikvision.isapi.wire.link import Endpoint, IsapiLink
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.faces import (
    AlarmOn,
    FaceAlert,
    FaceAlertKind,
    FaceComparison,
    FaceLibrary,
    FaceLibraryLimits,
    FaceMatch,
    FaceModel,
    FacePerson,
    Gender,
    LibraryFace,
    LibraryKind,
    Modelling,
    PictureRef,
    RecordKind,
    SeenFace,
)
from aiohikvision.parsers import faces as documents
from aiohikvision.services import faces as service
from aiohikvision.services.faces import Faces
from aiohikvision.services.write import VerifyMismatch
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Awaitable, Callable

    from aiohttp.test_utils import TestServer


type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

ROOT = "/ISAPI/Intelligent/FDLib"
CAPABILITIES = f"{ROOT}/capabilities"
FACE = f"{ROOT}/1/picture/7"
COMPARE = "/ISAPI/Intelligent/channels/1/faceContrast"
CAPTURE = "/ISAPI/Intelligent/channels/1/faceRule"
RECORDER_ID = "0123456789ABCDEF0123456789ABCDEF"
JPEG = b"\xff\xd8\xff\xe0face\xff\xd9"
SECRET = "Nobody Atall"
OFFSET = timezone(timedelta(hours=1))

CAMERA_LIMITS = """<FDLibCap version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<CreateFDLibList size="3"><CreateFDLib><id>1</id><name min="1" max="16"/><faceDataMax>30000</faceDataMax>
</CreateFDLib></CreateFDLibList><FaceAppendData><name min="0" max="32"/></FaceAppendData>
<isSuportFCSearch opt="true,false">true</isSuportFCSearch>
<Reboot><thresholdValue>true</thresholdValue><delFaceLib>true</delFaceLib></Reboot>
<isSupportSurplusCapacity>true</isSupportSurplusCapacity></FDLibCap>"""
RECORDER_LIMITS = """<FDLibCap version="1.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<CreateFDLibList size="32"><CreateFDLib><name min="1" max="32"/><faceDataMax min="1" max="0"/></CreateFDLib>
</CreateFDLibList><isSuportAnalysisFace>true</isSuportAnalysisFace><isSuportFCSearch>true</isSuportFCSearch>
<isSupportNewlyPictureUpload>true</isSupportNewlyPictureUpload></FDLibCap>"""
LIBRARIES = f"""<FDLibBaseCfgList version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<FDLibBaseCfg><id>1</id><FDID>1</FDID><name>{SECRET}</name><thresholdValue>70</thresholdValue>
<customInfo>staff</customInfo><customFaceLibID/></FDLibBaseCfg>
<FDLibBaseCfg><id>2</id><FDID>{RECORDER_ID}</FDID><name/><faceLibType>stranger</faceLibType></FDLibBaseCfg>
<FDLibBaseCfg><id>3</id><FDID>3</FDID><thresholdValue>high</thresholdValue><faceLibType>vip</faceLibType>
</FDLibBaseCfg><FDLibBaseCfg><id>4</id><name>no id</name></FDLibBaseCfg></FDLibBaseCfgList>"""
PERSON = f"""<FaceAppendData version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<bornTime>2000-01-31T00:00:00+08:00</bornTime><name>{SECRET}</name><sex>male</sex><city>REDACTED</city>
<PersonInfoExtendList><PersonInfoExtend><id>1</id><name>badge</name><value>blue</value></PersonInfoExtend>
</PersonInfoExtendList></FaceAppendData>"""
COMPARISONS = f"""<FaceContrastList version="2.0" xmlns="http://www.hikvision.com/ver20/XMLSchema">
<FaceContrast><id>1</id><enable>true</enable><faceContrastType>faceContrast</faceContrastType>
<faceContrastType>whitelistFaceContrast</faceContrastType><thresholdValue>80</thresholdValue>
<FDLibList><FDLib><id>1</id><FDID>{RECORDER_ID}</FDID></FDLib><FDLib><id>2</id></FDLib></FDLibList>
<alarmOutType>off</alarmOutType></FaceContrast>
<FaceContrast><id>2</id><enable>false</enable><faceContrastType>blacklistFaceContrast, other,</faceContrastType>
</FaceContrast><FaceContrast><id>3</id><FDLibList/></FaceContrast><FaceContrast><enable>true</enable></FaceContrast>
</FaceContrastList>"""
MODEL_LIST = """<FaceContrastTargetsList><FaceContrastTarget><Rect><x>0.1</x></Rect><modeData>bW9kZWw=</modeData>
</FaceContrastTarget><FaceContrastTarget><Rect/></FaceContrastTarget></FaceContrastTargetsList>"""


def found(matches: str, total: int, *, status: str = "OK", progress: int | None = None) -> str:
    """Return the answer of a search."""
    done = "" if progress is None else f"<progress>{progress}</progress>"
    return (
        f"<FDSearchResult><searchID>X</searchID><responseStatusStrg>{status}</responseStatusStrg>"
        f"<totalMatches>{total}</totalMatches>{done}<MatchList>{matches}</MatchList></FDSearchResult>"
    )


def face_of(number: int) -> str:
    """Return a face a search found."""
    return f"<MatchElement><FDID>1</FDID><PID>{number}</PID></MatchElement>"


def xml(text: str) -> web.Response:
    """Answer a document."""
    return web.Response(text=text, content_type="application/xml")


NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)


def refused(sub_status: str = "notSupport") -> web.Response:
    """Refuse a request as a device does."""
    return web.Response(
        status=403, text=NOT_SUPPORTED.replace("notSupport", sub_status), content_type="application/xml"
    )


@pytest.fixture
async def session() -> AsyncIterator[aiohttp.ClientSession]:
    """Yield a session for the links of a test."""
    async with aiohttp.ClientSession() as client:
        yield client


@pytest.fixture
def fake() -> FakeIsapiDevice:
    """Return a device that has nothing about faces, until a test gives it some."""
    return FakeIsapiDevice("camera_noio")


@pytest.fixture
async def faces(fake: FakeIsapiDevice, serve: Serve, session: aiohttp.ClientSession) -> Faces:
    """Return the service of the fake device."""
    server = await serve(fake)
    return Faces(IsapiLink(session, Endpoint("127.0.0.1", port=server.port), fake.username, fake.password))


# ----------------------------------------------------------------- libraries


async def test_what_a_device_can_do_with_libraries(fake: FakeIsapiDevice, faces: Faces) -> None:
    assert await faces.limits() is None
    assert documents.parse_limits(parse(CAMERA_LIMITS)) == FaceLibraryLimits(
        libraries=3,
        faces=30000,
        name_length=16,
        person_name_length=32,
        records=True,
        counts_room=True,
        restart_to_set_threshold=True,
        restart_to_remove=True,
    )
    assert documents.parse_limits(parse(RECORDER_LIMITS)) == FaceLibraryLimits(
        libraries=32, name_length=32, records=True, models_pictures=True
    )
    assert documents.parse_limits(parse("<FDLibCap/>")) == FaceLibraryLimits()


async def test_the_libraries(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.documents[ROOT] = LIBRARIES
    fake.documents[f"{ROOT}/1/picture/surplusCapacity"] = (
        "<SurplusCapacity><FDPicturesNumber>29987</FDPicturesNumber></SurplusCapacity>"
    )
    first, second, third = await faces.libraries()
    assert first == FaceLibrary("1", name=SECRET, threshold=70, note="staff")
    assert second == FaceLibrary(RECORDER_ID, kind=LibraryKind.STRANGER)
    assert third == FaceLibrary("3", kind=LibraryKind.OTHER)
    assert await faces.room(first) == 29987
    assert await faces.room(second) is None


async def test_a_device_without_libraries_has_none(fake: FakeIsapiDevice, faces: Faces) -> None:
    for search in ("FDSearch", "FCSearch"):
        fake.responders[f"{ROOT}/{search}"] = lambda method, body: refused()
    assert await faces.libraries() == ()
    assert await faces.person("1", "7") is None
    assert (await faces.faces()).items == ()
    assert (
        await faces.records(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC))
    ).next is None
    assert await faces.comparisons(1) == ()
    assert await faces.captures(1) is None
    with pytest.raises(Unsupported):
        await faces.set_captures(1, on=True)
    with pytest.raises(Unsupported):
        await faces.change_library("1", name="other")


async def test_a_library_is_made_with_the_id_the_device_gives(fake: FakeIsapiDevice, faces: Faces) -> None:
    answers = [
        "<FDLibInfoList><FDLibInfo><id>1</id><FDID>2</FDID></FDLibInfo></FDLibInfoList>",
        "<FDLibInfoList><FDLibInfo><id>1</id><FDID>createFailed</FDID><subStatusCode>full</subStatusCode>"
        "</FDLibInfo></FDLibInfoList>",
        "<ResponseStatus><statusCode>1</statusCode></ResponseStatus>",
        "not a document",
    ]
    fake.responders[ROOT] = lambda method, body: xml(answers.pop(0))
    made = await faces.create_library("A & B", threshold=80, note="door")
    assert made == FaceLibrary("2", name="A & B", threshold=80, note="door")
    method, _, body = fake.writes[-1]
    assert method == "POST"
    assert "<name>A &amp; B</name><thresholdValue>80</thresholdValue><customInfo>door</customInfo>" in body
    with pytest.raises(DeviceRejected) as refusal:
        await faces.create_library("other")
    assert refusal.value.sub_status == "full"
    assert "thresholdValue" not in fake.writes[-1][2]
    with pytest.raises(DeviceRejected):
        await faces.create_library("other")
    with pytest.raises(NotIsapi):
        await faces.create_library("other")


async def test_a_library_is_renamed_and_the_rest_stays(fake: FakeIsapiDevice, faces: Faces) -> None:
    path = f"{ROOT}/1"
    fake.documents[path] = (
        "<FDLibBaseCfg><id>1</id><FDID>1</FDID><name>old</name><thresholdValue>70</thresholdValue>"
        "<later>kept</later></FDLibBaseCfg>"
    )
    await faces.change_library("1", name="new", threshold=75)
    assert fake.documents[path] == (
        "<FDLibBaseCfg><id>1</id><FDID>1</FDID><name>new</name><thresholdValue>75</thresholdValue>"
        "<later>kept</later></FDLibBaseCfg>"
    )
    with pytest.raises(ValueError, match="nothing"):
        await faces.change_library("1")


async def test_one_library_is_removed_and_never_all(fake: FakeIsapiDevice, faces: Faces) -> None:
    for path in (f"{ROOT}/1", FACE):
        fake.responders[path] = lambda method, body: xml(
            "<ResponseStatus><statusCode>7</statusCode></ResponseStatus>"
        )
    await faces.remove_library(FaceLibrary("1"))
    await faces.remove_face("1", LibraryFace("7"))
    assert [(method, path) for method, path, _ in fake.writes] == [("DELETE", f"{ROOT}/1"), ("DELETE", FACE)]
    asked = len(fake.requests)
    for nameless in ("", " ", ".", "..", "1/..", "1?x=2"):
        with pytest.raises(ValueError, match="library"):
            await faces.remove_library(nameless)
        with pytest.raises(ValueError, match="face"):
            await faces.remove_face("1", nameless)
    assert len(fake.requests) == asked


# --------------------------------------------------------------------- faces


async def test_the_faces_of_a_library_by_page(fake: FakeIsapiDevice, faces: Faces) -> None:
    pages = [
        found(face_of(1) + face_of(2), 5, status="MORE"),
        # A device that counts from 1 gives the last one again
        found(face_of(2) + face_of(3), 5),
        found(face_of(4) + face_of(5), 5),
        found("", 5, status="MORE"),
    ]
    fake.responders[f"{ROOT}/FDSearch"] = lambda method, body: xml(pages.pop(0))
    first = await faces.faces(FaceLibrary("1"), name="A & B", limit=2)
    assert [face.id for face in first.items] == ["1", "2"]
    assert (first.total, first.next) == (5, 2)
    second = await faces.faces("1", name="A & B", limit=2, after=first)
    assert [face.id for face in second.items] == ["3"]
    third = await faces.faces("1", name="A & B", limit=2, after=second)
    assert [face.id for face in third.items] == ["4", "5"]
    assert third.next is None
    asked = len(fake.writes)
    assert (await faces.faces("1", after=third)).items == ()
    assert len(fake.writes) == asked
    bodies = [body for _, _, body in fake.writes]
    assert [re.findall(r"<searchResultPosition>(\d+)<", body) for body in bodies] == [["0"], ["2"], ["4"]]
    assert all(f"<searchID>{first.search}</searchID>" in body for body in bodies)
    assert "<FDID>1</FDID><name>A &amp; B</name>" in bodies[0]
    assert "FaceModeList" not in bodies[0]
    # Nothing came, whatever the device says of more: the search ends
    assert (await faces.faces()).next is None
    assert "<FDID>" not in fake.writes[-1][2]


async def test_a_face_and_whether_the_device_can_recognise_it(faces: Faces) -> None:
    document = parse(
        found(
            f"<MatchElement><FDID>1</FDID><bornTime>2000-01-31</bornTime><name>{SECRET}</name><sex>female</sex>"
            "<province>REDACTED</province><city></city><certificateType>ID</certificateType>"
            "<certificateNumber>00000000</certificateNumber><phoneNumber>000</phoneNumber><caseInfo>guest</caseInfo>"
            "<picURL>http://192.0.2.5/picture/1</picURL><PID>1</PID><similarity>91.5</similarity>"
            "<modelStatus>modeling</modelStatus><ModelingStatus><status>failed</status><reason>noface</reason>"
            "<customHumanID>mine</customHumanID></ModelingStatus></MatchElement>"
            "<MatchElement><PID>2</PID><modelStatus>modeling</modelStatus><bornTime>soon</bornTime>"
            "<similarity>nan</similarity><sex>other</sex></MatchElement>"
            "<MatchElement><PID>3</PID><modelStatus>later</modelStatus><similarity>much</similarity></MatchElement>"
            "<MatchElement><PID>4</PID><ModelingStatus><status>none</status></ModelingStatus></MatchElement>"
            "<MatchElement><name>no id</name></MatchElement>",
            5,
        )
    )
    first, second, third, fourth = documents.parse_found_faces(document)
    assert first == LibraryFace(
        "1",
        library="1",
        person=FacePerson(
            name=SECRET,
            gender=Gender.FEMALE,
            born=date(2000, 1, 31),
            province="REDACTED",
            document="ID",
            document_number="00000000",
            phone="000",
            note="guest",
            custom_id="mine",
        ),
        picture_url="http://192.0.2.5/picture/1",
        modelling=Modelling.FAILED,
        failure="noface",
        similarity=91.5,
    )
    assert second == LibraryFace("2", person=FacePerson(gender=Gender.UNKNOWN), modelling=Modelling.READY)
    assert third == LibraryFace("3", modelling=Modelling.OTHER)
    assert fourth == LibraryFace("4", modelling=Modelling.WAITING)


async def test_a_search_is_asked_again_until_the_device_is_done(
    fake: FakeIsapiDevice, faces: Faces, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(service, "SEARCH_PAUSE", 0)
    pages = [found("", 0, progress=20), found(face_of(1), 1, progress=100)]
    fake.responders[f"{ROOT}/FDSearch"] = lambda method, body: xml(pages.pop(0))
    assert [face.id for face in (await faces.faces()).items] == ["1"]
    assert fake.writes[0] == fake.writes[1]
    fake.responders[f"{ROOT}/FDSearch"] = lambda method, body: xml(found("", 0, progress=20))
    with pytest.raises(DeviceRejected) as slow:
        await faces.faces()
    assert slow.value.retryable


async def test_a_camera_takes_a_new_face_where_it_keeps_the_library(
    fake: FakeIsapiDevice, faces: Faces
) -> None:
    fake.documents[CAPABILITIES] = CAMERA_LIMITS
    path = f"{ROOT}/1/picture"
    fake.responders[path] = lambda method, body: xml("<MaskInfo><PID>12</PID></MaskInfo>")
    person = FacePerson(name="A & B", gender=Gender.MALE, born=date(2000, 1, 31), custom_id="mine")
    assert await faces.add_face("1", JPEG, person) == "12"
    body = fake.writes[-1][2]
    document = (
        '<FaceAppendData version="2.0" xmlns="http://www.isapi.org/ver20/XMLSchema"><bornTime>2000-01-31</bornTime>'
        "<name>A &amp; B</name><sex>male</sex><customHumanID>mine</customHumanID></FaceAppendData>"
    )
    assert (
        f'name="FaceAppendData"\r\nContent-Type: text/xml\r\nContent-Length: {len(document)}\r\n\r\n{document}\r\n--'
        in body
    )
    assert 'name="importImage"; filename="face.jpg"\r\nContent-Type: image/jpeg' in body


async def test_a_recorder_takes_a_new_face_in_one_place(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.documents[CAPABILITIES] = RECORDER_LIMITS
    assert await faces.add_face(RECORDER_ID, JPEG, FacePerson(name="REDACTED", gender=Gender.UNKNOWN)) is None
    path, content_type, body = fake.uploads[-1]
    assert (path, content_type) == (f"{ROOT}/pictureUpload", "multipart/form-data")
    assert b'name="PictureUploadData"' in body
    assert f"<FDID>{RECORDER_ID}</FDID><FaceAppendData".encode() in body
    assert b"<name>REDACTED</name></FaceAppendData></PictureUploadData>" in body
    assert b"\r\n\r\n" + JPEG + b"\r\n--" in body


async def test_a_device_that_does_not_say_is_asked_both_ways(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.responders[f"{ROOT}/1/picture"] = lambda method, body: refused()
    fake.responders[f"{ROOT}/pictureUpload"] = lambda method, body: web.Response()
    assert await faces.add_face("1", JPEG, FacePerson(name="REDACTED")) is None
    fake.responders[f"{ROOT}/pictureUpload"] = lambda method, body: refused()
    with pytest.raises(Unsupported):
        await faces.add_face("1", JPEG, FacePerson(name="REDACTED"))


async def test_what_is_no_face_is_never_sent(fake: FakeIsapiDevice, faces: Faces) -> None:
    with pytest.raises(ValueError, match="JPEG"):
        await faces.add_face("1", b"\x89PNG", FacePerson(name="REDACTED"))
    with pytest.raises(ValueError, match="JPEG"):
        await faces.model(b"")
    with pytest.raises(ValueError, match="name"):
        await faces.add_face("1", JPEG, FacePerson())
    with pytest.raises(ValueError, match="library"):
        await faces.add_face("", JPEG, FacePerson(name="REDACTED"))
    assert fake.requests == []


async def test_only_what_a_person_says_is_changed(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.documents[FACE] = PERSON
    assert await faces.person("1", LibraryFace("7")) == FacePerson(
        name=SECRET, gender=Gender.MALE, born=date(2000, 1, 31), city="REDACTED"
    )
    await faces.change_face(
        "1", "7", FacePerson(name="A & B", born=date(2001, 2, 3), city="", phone="000", gender=Gender.UNKNOWN)
    )
    written = fake.documents[FACE]
    assert "<bornTime>2001-02-03</bornTime><name>A &amp; B</name><sex>male</sex><city></city>" in written
    assert "<name>badge</name><value>blue</value>" in written
    assert written.endswith("<phoneNumber>000</phoneNumber></FaceAppendData>")
    with pytest.raises(ValueError, match="nothing"):
        await faces.change_face("1", "7", FacePerson(gender=Gender.UNKNOWN))


async def test_a_change_the_device_drops_is_named_without_its_value(
    fake: FakeIsapiDevice, faces: Faces
) -> None:
    fake.overrides[FACE] = (200, PERSON)
    with pytest.raises(VerifyMismatch) as dropped:
        await faces.change_face("1", "7", FacePerson(name="Someone Else"))
    assert dropped.value.element == "name"
    assert "Someone" not in str(dropped.value)
    assert SECRET not in str(dropped.value)
    fake.overrides[FACE] = (200, "<FaceAppendData/>")
    writes = len(fake.writes)
    with pytest.raises(Unsupported):
        await faces.change_face("1", "7", FacePerson(name="Someone Else"))
    assert len(fake.writes) == writes


async def test_a_picture_is_asked_of_the_device_alone(fake: FakeIsapiDevice, faces: Faces) -> None:
    reply = b"\xff\xd8picture"
    path = "/picture/Streaming/tracks/103/"
    fake.responders[path] = lambda method, body: web.Response(body=reply, content_type="image/jpeg")
    elsewhere = f"http://203.0.113.9:80{path}?name=ch0001&size=9"
    assert await faces.picture(PictureRef(elsewhere)) == reply
    assert fake.requests[-1] == ("GET", f"{path}?name=ch0001&size=9")
    assert await faces.picture("/gone/7") is None
    for nowhere in (PictureRef(content_id="faceImage"), "af6532113b", "http://203.0.113.9", "/a b"):
        with pytest.raises(ValueError, match="address"):
            await faces.picture(nowhere)


async def test_a_picture_searches_the_libraries(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.responders["/ISAPI/Intelligent/analysisImage/face"] = lambda method, body: xml(MODEL_LIST)
    (model,) = await faces.model(JPEG)
    assert model == FaceModel("bW9kZWw=")
    fake.responders[f"{ROOT}/FDSearch"] = lambda method, body: xml(found(face_of(1), 1))
    await faces.faces(like=model, similarity=80.5)
    assert (
        "<FaceModeList><FaceMode><ModeInfo><similarity>80.5</similarity><modeData>bW9kZWw=</modeData>"
        "</ModeInfo></FaceMode></FaceModeList>"
    ) in fake.writes[-1][2]
    assert documents.parse_models(None) == ()


# ------------------------------------------------------------------ channels


async def test_whether_a_channel_compares_and_with_what(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.documents[COMPARE] = COMPARISONS
    assert await faces.comparisons(1) == (
        FaceComparison(1, True, (AlarmOn.COMPARISON, AlarmOn.STRANGER), 80, (RECORDER_ID,)),
        FaceComparison(2, False, (AlarmOn.MATCH, AlarmOn.OTHER)),
        FaceComparison(3, None),
    )


async def test_a_comparison_changes_alone(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.documents[COMPARE] = COMPARISONS
    await faces.set_comparison(1, enabled=False, threshold=90, libraries=["1", FaceLibrary("2")])
    first, second, third = await faces.comparisons(1)
    assert (first.enabled, first.threshold, first.libraries) == (False, 90, ("1", "2"))
    assert first.alarms == (AlarmOn.COMPARISON, AlarmOn.STRANGER)
    assert "<alarmOutType>off</alarmOutType>" in fake.documents[COMPARE]
    # The second lists no libraries yet, and the third an empty list
    await faces.set_comparison(1, second, enabled=True, libraries=["1"])
    await faces.set_comparison(1, third, libraries=["2"])
    assert [(one.id, one.enabled, one.libraries) for one in await faces.comparisons(1)] == [
        (1, False, ("1", "2")),
        (2, True, ("1",)),
        (3, None, ("2",)),
    ]
    await faces.set_comparison(1, libraries=[])
    assert (await faces.comparisons(1))[0].libraries == ()


async def test_a_comparison_the_channel_has_not_is_not_written(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.documents[COMPARE] = COMPARISONS
    with pytest.raises(Unsupported, match="thresholdValue"):
        await faces.set_comparison(1, 2, threshold=90)
    with pytest.raises(Unsupported, match="libraries"):
        await faces.set_comparison(1, 9, libraries=[])
    with pytest.raises(ValueError, match="nothing"):
        await faces.set_comparison(1)
    assert fake.writes == []


@pytest.mark.parametrize(
    ("change", "element"),
    [
        ({"enabled": False}, "enable"),
        ({"threshold": 90}, "thresholdValue"),
        ({"libraries": ["1"]}, "FDLibList"),
    ],
)
async def test_a_comparison_that_did_not_change_is_said(
    fake: FakeIsapiDevice, faces: Faces, change: dict[str, Any], element: str
) -> None:
    fake.overrides[COMPARE] = (200, COMPARISONS)
    with pytest.raises(VerifyMismatch) as kept:
        await faces.set_comparison(1, **change)
    assert kept.value.element == element


async def test_a_comparison_gone_after_the_change_is_said(fake: FakeIsapiDevice, faces: Faces) -> None:
    answers = [COMPARISONS, "", "<FaceContrastList/>"]
    fake.responders[COMPARE] = lambda method, body: xml(answers.pop(0))
    with pytest.raises(VerifyMismatch):
        await faces.set_comparison(1, enabled=False)


async def test_a_channel_takes_pictures_of_faces(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.documents[CAPTURE] = (
        "<FaceRule><enabled>false</enabled><InterPupileRegion><width>40</width></InterPupileRegion></FaceRule>"
    )
    assert await faces.captures(1) is False
    await faces.set_captures(1, on=True)
    assert await faces.captures(1) is True
    assert "<width>40</width>" in fake.documents[CAPTURE]


# ------------------------------------------------------------------- records


async def test_the_faces_recorded_and_who_they_matched(fake: FakeIsapiDevice, faces: Faces) -> None:
    record = f"""<MatchElement><snapPicURL>http://192.0.2.5/scene</snapPicURL><snapTime>2026-03-09T05:54:28+01:00</snapTime>
<facePicURL>http://192.0.2.5/face</facePicURL><FaceMatchInfoList>
<FaceMatchInfo><FDID>1</FDID><PID>8</PID></FaceMatchInfo>
<FaceMatchInfo><FDID>1</FDID><PID>9</PID><similarity>61.0</similarity></FaceMatchInfo>
<FaceMatchInfo><FDID>1</FDID><FDname>staff</FDname><thresholdValue>70</thresholdValue><name>{SECRET}</name>
<picURL>http://192.0.2.5/kept</picURL><PID>7</PID><similarity>93.2</similarity></FaceMatchInfo></FaceMatchInfoList>
<glass>yes</glass><smile>no</smile><mask>unknown</mask><channelID>1</channelID><sex>male</sex>
<ageGroup>young</ageGroup><imageQuality>88</imageQuality><contrastStatus>true</contrastStatus></MatchElement>
<MatchElement><snapTime>2026-03-09T05:49:41</snapTime></MatchElement><MatchElement><snapTime>then</snapTime></MatchElement>"""
    fake.responders[f"{ROOT}/FCSearch"] = lambda method, body: xml(found(record, 3))
    page = await faces.records(
        datetime(2026, 3, 9, tzinfo=OFFSET),
        datetime(2026, 3, 9, 23, 59, 59, 500, tzinfo=OFFSET),
        kind=RecordKind.STRANGER,
        libraries=["1", FaceLibrary(RECORDER_ID)],
        channels=[1, 2],
        like=FaceModel("bW9kZWw="),
        limit=10,
    )
    known, stranger, undated = page.items
    assert known.best == FaceMatch(
        library="1",
        face="7",
        similarity=93.2,
        person=FacePerson(name=SECRET),
        library_name="staff",
        threshold=70,
        picture=PictureRef("http://192.0.2.5/kept"),
    )
    assert [match.face for match in known.matches] == ["7", "9", "8"]
    assert known == SeenFace(
        time=datetime(2026, 3, 9, 5, 54, 28, tzinfo=OFFSET),
        channel=1,
        matches=known.matches,
        compared=True,
        picture=PictureRef("http://192.0.2.5/face"),
        scene=PictureRef("http://192.0.2.5/scene"),
        score=88,
        gender=Gender.MALE,
        age_group="young",
        glasses=True,
        smiling=False,
    )
    assert stranger == SeenFace(time=datetime(2026, 3, 9, 5, 49, 41, tzinfo=UTC))
    assert stranger.best is None
    assert undated.time is None
    body = fake.writes[-1][2]
    assert "<maxResults>10</maxResults><snapStartTime>2026-03-09T00:00:00+01:00</snapStartTime>" in body
    assert (
        "<snapEndTime>2026-03-09T23:59:59+01:00</snapEndTime><eventType>whiteFaceContrast</eventType>" in body
    )
    assert "<ChannelList><Channel><channelID>1</channelID></Channel><Channel><channelID>2</channelID>" in body
    assert f"<FDIDList><FDID>1</FDID><FDID>{RECORDER_ID}</FDID></FDIDList>" in body
    assert "<modeData>bW9kZWw=</modeData>" in body
    await faces.records(datetime(2026, 3, 9), datetime(2026, 3, 10, tzinfo=UTC))  # noqa: DTZ001  # this computer's time
    body = fake.writes[-1][2]
    assert re.search(r"<snapStartTime>2026-03-09T00:00:00[+-]\d\d:\d\d</snapStartTime>", body)
    assert not re.search("eventType|ChannelList|FDIDList|FaceModeList", body)


async def test_an_account_that_may_not_see_the_records_is_told(fake: FakeIsapiDevice, faces: Faces) -> None:
    fake.responders[f"{ROOT}/FCSearch"] = lambda method, body: refused("lowPrivilege")
    with pytest.raises(Forbidden):
        await faces.records(datetime(2026, 1, 1, tzinfo=UTC), datetime(2026, 1, 2, tzinfo=UTC))


# -------------------------------------------------------------------- alerts

ALERT: dict[str, Any] = {
    "channelID": "2",
    "dateTime": "2026-05-03T17:30:08+01:00",
    "eventType": "alarmResult",
    "eventState": "active",
    "isDataRetransmission": True,
    "alarmResult": [
        {
            "targetAttrs": {
                "faceTime": "2026-05-03 17:30:07.000",
                "contentID": "backgroundImage",
                "pId": "F4F665D6A18E41308CE9934DCDDD1111",
            },
            "faces": [
                {
                    "faceId": 1,
                    "age": {"range": 5, "value": "23", "ageGroup": "young"},
                    "gender": {"confidence": 99.9, "value": "male"},
                    "glass": {"value": "no"},
                    "mask": {"value": "yes"},
                    "hat": {"value": "unknown"},
                    "smile": {"confidence": 10},
                    "faceScore": 71.6,
                    "contrastStatus": "true",
                    "contentID": "faceImage",
                    "identify": [
                        {
                            "candidate": [
                                {"blacklist_id": "1", "human_id": "8", "similarity": 0.57, "listType": "vip"},
                                {
                                    "blacklist_id": "1",
                                    "human_id": "7",
                                    "similarity": "0.93",
                                    "listType": "blacklist",
                                    "FDLibName": "staff",
                                    "FDLibThreshold": 70,
                                    "customHumanID": "mine",
                                    "human_data": [{"face_picurl": "http://192.0.2.5/kept", "pId": "k1"}],
                                    "reserve_field": {
                                        "name": SECRET,
                                        "gender": "female",
                                        "bornTime": "2000-01-31",
                                        "certificateType ": "ID",
                                        "certificateNumber": 12345678,
                                    },
                                },
                            ]
                        },
                        {"candidate": {"human_id": "6", "similarity": 88}},
                    ],
                }
            ],
        }
    ],
}


def test_an_alert_of_a_face_that_is_known() -> None:
    alert = documents.parse_face_alert(ALERT)
    moment = datetime(2026, 5, 3, 17, 30, 8, tzinfo=OFFSET)
    assert isinstance(alert, FaceAlert)
    assert (alert.kind, alert.channel, alert.time, alert.resent) == (
        FaceAlertKind.COMPARISON,
        2,
        moment,
        True,
    )
    (face,) = alert.faces
    assert face == SeenFace(
        time=moment,  # the face's own time has no offset
        channel=2,
        matches=face.matches,
        compared=True,
        picture=PictureRef(content_id="faceImage"),
        scene=PictureRef(content_id="backgroundImage", part="F4F665D6A18E41308CE9934DCDDD1111"),
        score=71,
        gender=Gender.MALE,
        age=23,
        age_group="young",
        glasses=False,
        mask=True,
    )
    assert [(match.face, match.similarity, match.list_name) for match in face.matches] == [
        ("7", 93.0, "block"),
        ("6", 88.0, None),
        ("8", 57.0, "vip"),
    ]
    assert face.best == FaceMatch(
        library="1",
        face="7",
        similarity=93.0,
        person=FacePerson(
            name=SECRET,
            gender=Gender.FEMALE,
            born=date(2000, 1, 31),
            document="ID",
            document_number="12345678",
            custom_id="mine",
        ),
        library_name="staff",
        threshold=70,
        list_name="block",
        picture=PictureRef("http://192.0.2.5/kept", part="k1"),
    )


def test_an_alert_of_faces_seen() -> None:
    own = "2026-05-03T17:30:07+01:00"
    alert = documents.parse_face_alert(
        {
            "eventType": "faceCapture",
            "faceCapture": [
                {
                    "targetAttrs": {"deviceChannel": 3, "faceTime": own, "bkgUrl": "http://192.0.2.5/scene"},
                    "faces": [{"URL": "http://192.0.2.5/face"}, "not a face", {}],
                },
                {"errorCode": 5, "errorMsg": "no face"},
                {"targetAttrs": {"faceTime": "2026-05-03 17:30:07"}, "faces": {"faceScore": "good"}},
            ],
        }
    )
    assert alert == FaceAlert(
        FaceAlertKind.CAPTURE,
        faces=(
            SeenFace(
                time=datetime.fromisoformat(own),
                channel=3,
                picture=PictureRef("http://192.0.2.5/face"),
                scene=PictureRef("http://192.0.2.5/scene"),
            ),
            SeenFace(time=datetime(2026, 5, 3, 17, 30, 7, tzinfo=UTC)),
        ),
    )


@pytest.mark.parametrize(
    "document",
    [
        None,
        "text",
        [],
        {},
        {"eventType": "VMD"},
        {"eventType": "alarmResult", "eventState": "inactive"},
        {"faceCapture": []},
    ],
)
def test_an_alert_about_anything_else(document: object) -> None:
    assert documents.parse_face_alert(document) is None


# ------------------------------------------------------------------- privacy


async def test_no_one_is_named_in_a_repr_nor_in_the_log(
    fake: FakeIsapiDevice, faces: Faces, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    alert = documents.parse_face_alert(ALERT)
    fake.documents[ROOT] = LIBRARIES
    fake.documents[FACE] = PERSON
    fake.responders[f"{ROOT}/1/picture"] = lambda method, body: refused("badParameters")
    fake.responders[f"{ROOT}/FDSearch"] = lambda method, body: xml(
        found(f"<MatchElement><PID>1</PID><name>{SECRET}</name><picURL>/kept</picURL></MatchElement>", 1)
    )
    with pytest.raises(DeviceRejected) as refusal:
        await faces.add_face("1", JPEG, FacePerson(name=SECRET))
    said = [await faces.libraries(), await faces.person("1", "7"), await faces.faces(name=SECRET), alert]
    for text in (repr(said), repr(FaceModel("bW9kZWw=")), repr(refusal.value), caplog.text):
        assert SECRET not in text
        assert "/kept" not in text
        assert "bW9kZWw=" not in text
        assert "female" not in text
    assert json.dumps(ALERT)  # the alert is as a device sends it: JSON
