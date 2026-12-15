"""What a camera recorded, how its picture is set, and its PTZ (levels 2 and 3)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import TYPE_CHECKING, cast

import pytest
from aiohttp import web

import aiohikvision
from aiohikvision import (
    BehaviourPatch,
    Disk,
    ImageSetting,
    Match,
    Preset,
    Recording,
    Rule,
    SearchClock,
    TextOverlay,
)
from aiohikvision.isapi.wire.xmlview import parse
from aiohikvision.models.media import PtzCapability
from aiohikvision.parsers.media import (
    image_resource,
    isapi_time,
    parse_days,
    parse_image,
    parse_search,
    parse_text_overlays,
    read_time,
    wall_offset,
)
from aiohikvision.services import media as media_service
from aiohikvision.services import ptz as ptz_service
from tests.fakes import FakeIsapiDevice

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from aiohttp.test_utils import TestServer

    from aiohikvision.isapi.wire.link import IsapiLink
    from aiohikvision.isapi.wire.xmlview import XmlNode

type Serve = Callable[[FakeIsapiDevice], Awaitable[TestServer]]

START = datetime(2026, 11, 27, 9, 0, tzinfo=UTC)
NOT_SUPPORTED = (
    "<ResponseStatus><statusCode>4</statusCode><subStatusCode>notSupport</subStatusCode></ResponseStatus>"
)


def _match(start: str, end: str, name: str) -> str:
    return (
        f"<searchMatchItem><trackID>101</trackID><timeSpan><startTime>{start}</startTime>"
        f"<endTime>{end}</endTime></timeSpan><mediaSegmentDescriptor><playbackURI>"
        f"rtsp://192.0.2.10/Streaming/tracks/101/?starttime={start}&amp;name={name}&amp;size=2048"
        "</playbackURI></mediaSegmentDescriptor><metadataMatches><metadataDescriptor>"
        "recordType.meta.hikvision.com/timing</metadataDescriptor></metadataMatches></searchMatchItem>"
    )


def _page(status: str, *matches: str) -> str:
    return (
        f"<CMSearchResult><responseStatusStrg>{status}</responseStatusStrg>"
        f"<matchList>{''.join(matches)}</matchList></CMSearchResult>"
    )


def test_times_on_the_clock_of_the_device() -> None:
    three = timedelta(hours=3)
    assert isapi_time(START, three) == "2026-11-27T12:00:00Z"
    assert read_time("2026-11-27T12:00:00Z", three) == START
    assert read_time("yesterday", three) is None
    assert read_time("2026-11-27T12:00:00+03:00", timedelta(0)) == START  # a zone it states counts
    assert wall_offset("2026-11-27T12:07:00-03:00", START) == three  # rounded to the quarter hour
    assert wall_offset(None, START) == timedelta(0)
    assert wall_offset("garbage", START) == timedelta(0)
    # The clock on the wall counts, not the zone it states (summer time not in it), nor seconds.
    now = datetime(2026, 10, 22, 14, 27, 46, tzinfo=UTC)
    assert wall_offset("2026-10-22T16:27:44+01:00", now) == timedelta(hours=2)
    assert wall_offset("2026-10-22T14:27:40Z", now) == timedelta(0)
    assert wall_offset("2026-10-22T19:57:50", now) == timedelta(hours=5, minutes=30)


def test_the_recorded_days_of_a_month() -> None:
    document = parse(
        "<trackDailyDistribution><dayList>"
        "<day><id>1</id><dayOfMonth>1</dayOfMonth><record>true</record></day>"
        "<day><id>2</id><dayOfMonth>2</dayOfMonth><record>false</record></day>"
        "<day><id>3</id><dayOfMonth>3</dayOfMonth><record>true</record>"
        "<recordType>time</recordType></day>"
        "</dayList></trackDailyDistribution>"
    )
    assert parse_days(document) == (1, 3)
    # A bare status answer is no calendar.
    assert parse_days(parse("<ResponseStatus><statusCode>1</statusCode></ResponseStatus>")) is None
    assert parse_days(None) is None


def test_the_clock_of_the_recordings_from_the_newest() -> None:
    """A recording ending near one of the two presents tells which clock the device searches in."""
    now = datetime(2026, 11, 1, 15, 48, tzinfo=UTC)
    ahead, behind = timedelta(hours=2), timedelta(hours=-5)
    basis_of = media_service.basis_of
    # Ahead of UTC: an end in the "future" of UTC is on the wall clock, one at UTC's present
    # is a real UTC recording in progress.
    assert basis_of(now + ahead, now, ahead) is False
    assert basis_of(now - timedelta(minutes=1), now, ahead) is True
    assert basis_of(now - timedelta(hours=1), now, ahead) is None
    # Behind UTC it's the other way round.
    assert basis_of(now, now, behind) is True
    assert basis_of(now + behind, now, behind) is False
    assert basis_of(now + behind - timedelta(hours=1), now, behind) is None
    assert basis_of(None, now, ahead) is None
    assert basis_of(now, now, timedelta(0)) is None


def _clip(start: datetime, seconds: int) -> Recording:
    return Recording("101", start, start + timedelta(seconds=seconds), "rtsp://192.0.2.10/x", "vmd")


def test_the_clock_of_the_recordings_from_events() -> None:
    """A clip holding an event at its real time is in UTC; shifted by the offset, on the wall."""
    basis_from_events = media_service.basis_from_events
    wall = timedelta(hours=2)
    event = datetime(2026, 11, 1, 15, 48, 45, tzinfo=UTC)
    assert basis_from_events([_clip(event - timedelta(seconds=5), 40)], [event], wall)
    assert basis_from_events([_clip(event + wall - timedelta(seconds=5), 40)], [event], wall) is False
    # Unrelated clips or long files that hold it both ways tell nothing.
    assert basis_from_events([_clip(event - timedelta(hours=1), 40)], [event], wall) is None
    long = Recording("101", event - wall, event + wall + wall, "rtsp://192.0.2.10/x", "timing")
    assert basis_from_events([long], [event], wall) is None
    assert basis_from_events([_clip(event, 40)], [], wall) is None


def test_the_clock_of_a_busy_camera_from_events() -> None:
    """Busy motion cameras: some events fit the wrong way by chance; the clear majority wins."""
    basis_from_events = media_service.basis_from_events
    wall = timedelta(hours=2)
    events = [datetime(2026, 11, 1, 10, tzinfo=UTC) + timedelta(minutes=17 * i) for i in range(6)]
    real = [_clip(moment - timedelta(seconds=5), 20) for moment in events]
    # One clip happens to lie where the first event would be on the wall clock.
    chance = _clip(events[0] + wall - timedelta(seconds=5), 20)
    assert basis_from_events([*real, chance], events, wall)
    shifted = [_clip(moment + wall - timedelta(seconds=5), 20) for moment in events]
    assert basis_from_events([*shifted, _clip(events[1], 20)], events, wall) is False
    # Evenly split: no answer.
    assert basis_from_events([*real[:3], *shifted[3:]], events, wall) is None


def test_a_page_of_a_search() -> None:
    page = parse(
        _page(
            "MORE",
            _match("2026-11-27T09:00:00Z", "2026-11-27T09:10:00Z", "a"),
            "<searchMatchItem/>",
        )
    )
    recordings, more = parse_search(page, timedelta(0))
    assert more
    assert recordings == (
        Recording(
            "101",
            START,
            START + timedelta(minutes=10),
            "rtsp://192.0.2.10/Streaming/tracks/101/?starttime=2026-11-27T09:00:00Z&name=a&size=2048",
            "timing",
            2048,
            name="a",  # from the playback URI: the item does not name it
        ),
    )
    assert not recordings[0].locked
    assert parse_search(None, timedelta(0)) == ((), False)


@pytest.mark.parametrize(
    ("descriptor", "flag", "locked"),
    [
        ("<lockStatus>Lock</lockStatus>", "", True),
        ("<lockStatus>unlock</lockStatus>", "", False),
        ("", "<locked>true</locked>", True),
        ("<name>ch01_0001</name>", "", False),
    ],
)
def test_a_locked_recording(descriptor: str, flag: str, locked: bool) -> None:
    """A recording locked against overwriting, as recorders say it (lockStatus) or a flag."""
    match = _match("2026-11-27T09:00:00Z", "2026-11-27T09:10:00Z", "a")
    match = match.replace("</playbackURI>", f"</playbackURI>{descriptor}").replace(
        "<metadataMatches>", f"{flag}<metadataMatches>"
    )
    [recording], _ = parse_search(parse(_page("OK", match)), timedelta(0))
    assert recording.locked is locked
    assert recording.name == ("ch01_0001" if "name" in descriptor else "a")


async def test_search_days_and_download(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    pages = iter(
        [
            _page("MORE", _match("2026-11-27T12:10:00Z", "2026-11-27T12:20:00Z", "b")),
            _page("MORE", _match("2026-11-27T12:00:00Z", "2026-11-27T12:10:00Z", "a")),
            _page("MORE", _match("2026-11-27T12:00:00Z", "2026-11-27T12:10:00Z", "a")),  # nothing new
        ]
    )
    asked: list[str] = []

    def search(method: str, body: str) -> web.StreamResponse:
        asked.append(body)
        if "2026-11-27" not in body:
            return web.Response(text=_page("NO MATCHES"), content_type="application/xml")
        return web.Response(text=next(pages, _page("NO MATCHES")), content_type="application/xml")

    fake.responders["/ISAPI/ContentMgmt/search"] = search
    fake.responders["/ISAPI/ContentMgmt/record/tracks/101/dailyDistribution"] = (
        lambda method, body: web.Response(
            text="<trackDailyDistribution><dayList><day><dayOfMonth>3</dayOfMonth><record>true</record></day>"
            "<day><dayOfMonth>4</dayOfMonth><record>false</record></day></dayList></trackDailyDistribution>",
            content_type="application/xml",
        )
    )
    fake.responders["/ISAPI/ContentMgmt/download"] = lambda method, body: web.Response(
        body=b"\x00\x00\x01\xba" * 3
    )
    fake.documents["/ISAPI/System/time"] = (
        f"<Time><localTime>{(datetime.now(UTC) + timedelta(hours=3)).replace(tzinfo=None).isoformat()}</localTime></Time>"
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        found = await camera.recordings(START, START + timedelta(hours=1))
        assert [recording.start for recording in found] == [
            START,
            START + timedelta(minutes=10),
        ]
        assert "<startTime>2026-11-27T12:00:00Z</startTime>" in asked[-3]  # on the device's clock
        assert "<searchResultPostion>1</searchResultPostion>" in asked[-2]
        assert await camera.recordings(START, START + timedelta(hours=1)) == ()  # the clock read once
        assert fake.requests.count(("GET", "/ISAPI/System/time")) == 1
        assert await camera.recorded_days(2026, 11) == (3,)
        assert b"".join([chunk async for chunk in camera.download(found[0])]) == b"\x00\x00\x01\xba" * 3


async def test_a_device_that_searches_in_utc(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    asked: list[str] = []

    def search(method: str, body: str) -> web.StreamResponse:
        asked.append(body)
        return web.Response(text=_page("NO MATCHES"), content_type="application/xml")

    fake.responders["/ISAPI/ContentMgmt/search"] = search
    server = await serve(fake)
    rule = Rule(Match(model="*"), BehaviourPatch(search_clock=SearchClock.UTC))
    async with aiohikvision.connect(
        "127.0.0.1", fake.username, fake.password, port=server.port, rules=[rule]
    ) as hik:
        assert hik.camera is not None
        assert await hik.camera.recordings(START, START + timedelta(hours=1)) == ()
        assert "<startTime>2026-11-27T09:00:00Z</startTime>" in asked[0]
        assert ("GET", "/ISAPI/System/time") not in fake.requests


@pytest.mark.parametrize(("status", "days"), [(404, None), (400, None), (501, None)])
async def test_a_device_without_a_calendar(serve: Serve, status: int, days: tuple[int, ...] | None) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.responders["/ISAPI/ContentMgmt/record/tracks/101/dailyDistribution"] = (
        lambda method, body: web.Response(
            status=status,
            text="<ResponseStatus><statusCode>4</statusCode><subStatusCode>badParameters</subStatusCode></ResponseStatus>",
            content_type="application/xml",
        )
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.camera is not None
        assert await hik.camera.recorded_days(2026, 11) == days
        # Asked once: the next month is not asked for
        asked = len(fake.requests)
        assert await hik.camera.recorded_days(2026, 12) is None
        assert len(fake.requests) == asked


async def test_a_busy_device_raises(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.responders["/ISAPI/ContentMgmt/record/tracks/101/dailyDistribution"] = (
        lambda method, body: web.Response(
            status=500,
            text="<ResponseStatus><statusCode>6</statusCode><subStatusCode>deviceBusy</subStatusCode></ResponseStatus>",
            content_type="application/xml",
        )
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert hik.camera is not None
        with pytest.raises(aiohikvision.DeviceRejected):
            await hik.camera.recorded_days(2026, 11)


def test_image_settings_from_capabilities() -> None:
    capabilities = parse(
        "<ImageChannel><id>1</id><Color><brightnessLevel min='0' max='100'>50</brightnessLevel></Color>"
        "<WDR><mode opt='close,open'>open</mode><only opt='one'>one</only></WDR>"
        "<NoiseReduce><GeneralMode><generalLevel min='0' max='100' step='10'>50</generalLevel></GeneralMode></NoiseReduce>"
        "</ImageChannel>"
    )
    values = parse("<ImageChannel><Color><brightnessLevel>70</brightnessLevel></Color></ImageChannel>")
    assert parse_image(capabilities, values) == (
        ImageSetting("Color", "brightnessLevel", "70", 0, 100),
        ImageSetting("WDR", "mode", "open", options=("close", "open")),
        ImageSetting("NoiseReduce", "GeneralMode/generalLevel", "50", 0, 100, step=10),
    )
    assert parse_image(None, values) == ()
    assert str(ImageSetting("Color", "brightnessLevel", "70")) == "Color/brightnessLevel"
    assert [image_resource(name) for name in ("Color", "WDR", "IrcutFilter", "NoiseReduce")] == [
        "color",
        "WDR",
        "IrcutFilter",
        "noiseReduce",
    ]


async def test_the_picture_of_a_door_station(serve: Serve) -> None:
    fake = FakeIsapiDevice("door_station")
    fake.documents["/ISAPI/Image/channels/1/color"] = (
        "<Color><brightnessLevel>50</brightnessLevel><contrastLevel>50</contrastLevel></Color>"
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        settings = {str(setting): setting for setting in await camera.image()}
        assert settings["Color/brightnessLevel"].maximum == 100
        assert settings["BLC/enabled"].options == (
            "ture",
            "false",
        )  # as the device spells it
        await camera.set_image(settings["Color/brightnessLevel"], 80)
        assert fake.writes[-1][1] == "/ISAPI/Image/channels/1/color"
        assert "<brightnessLevel>80</brightnessLevel><contrastLevel>50</contrastLevel>" in fake.writes[-1][2]
        # The door station serves no resource of WDR's own: the whole image document is written.
        assert await camera.set_image(settings["WDR/mode"], "close") == {}
        assert fake.writes[-1][1] == "/ISAPI/Image/channels/1"
        assert "<mode>close</mode>" in fake.writes[-1][2]
        assert "<brightnessLevel>50</brightnessLevel>" in fake.writes[-1][2]  # the rest as it was
        with pytest.raises(aiohikvision.Unsupported):  # a setting it has nowhere
            await camera.set_image(ImageSetting("Gain", "GainLevel", "50", 0, 100), 60)


async def test_a_recorder_sets_the_picture_of_a_camera_it_relays(serve: Serve) -> None:
    fake = FakeIsapiDevice("nvr")
    fake.overrides["/ISAPI/ContentMgmt/ImageProxy/channels/2/capabilities"] = (
        200,
        "<ImageChannel><Color><brightnessLevel min='0' max='100'>40</brightnessLevel></Color></ImageChannel>",
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        assert await hik.cameras[1].image() == (ImageSetting("Color", "brightnessLevel", "40", 0, 100),)
        assert await hik.cameras[2].image() == ()


async def test_privacy_mask_and_ptz(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents["/ISAPI/PTZCtrl/channels/1/presets"] = (
        "<PTZPresetList><PTZPreset><id>1</id><enabled>true</enabled><presetName>Gate</presetName></PTZPreset>"
        "<PTZPreset><id>2</id><enabled>false</enabled></PTZPreset></PTZPresetList>"
    )
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        assert await camera.privacy_mask() is False
        await camera.set_privacy_mask(on=True)
        assert fake.writes[-1][1] == "/ISAPI/System/Video/inputs/channels/1/privacyMask"
        assert await camera.presets() == (Preset(1, "Gate"),)
        await camera.goto(Preset(1, "Gate"))
        assert fake.writes[-1][1] == "/ISAPI/PTZCtrl/channels/1/presets/1/goto"
        await camera.move(pan=50, zoom=-10)
        assert fake.writes[-1][1:] == (
            "/ISAPI/PTZCtrl/channels/1/continuous",
            "<PTZData><pan>50</pan><tilt>0</tilt><zoom>-10</zoom></PTZData>",
        )
        await camera.stop()
        assert "<pan>0</pan>" in fake.writes[-1][2]
        await camera.goto(2)
        assert hik.device.ptz is None or hik.device.ptz is camera._ptz()  # the same service


TEXT_OVERLAYS = "/ISAPI/System/Video/inputs/channels/1/overlays/text"


def _text_overlay(overlay_id: str, enabled: str, text: str, position: str = "") -> str:
    return (
        f"<TextOverlay><id>{overlay_id}</id><enabled>{enabled}</enabled>{position}"
        f"<displayText>{text}</displayText></TextOverlay>"
    )


def test_text_overlays_as_a_camera_writes_them() -> None:
    """A list, or one overlay; one without an id is left out, a position needs both coordinates."""
    listing = parse(
        '<TextOverlayList size="3" xmlns="http://www.isapi.org/ver20/XMLSchema">'
        + _text_overlay("1", "true", "Gate", "<positionX>0</positionX><positionY>576</positionY>")
        + _text_overlay("2", "false", "", "<positionX>16</positionX>")
        + "<TextOverlay><enabled>true</enabled><displayText>lost</displayText></TextOverlay>"
        + "</TextOverlayList>"
    )
    assert parse_text_overlays(listing) == (
        TextOverlay("1", enabled=True, text="Gate", position=(0, 576)),
        TextOverlay("2", enabled=False, text=""),
    )
    assert parse_text_overlays(parse(_text_overlay("3", "true", "Hall"))) == (TextOverlay("3", True, "Hall"),)
    assert parse_text_overlays(parse("<TextOverlayList/>")) == ()
    assert parse_text_overlays(None) == ()


async def test_the_text_over_the_picture(serve: Serve) -> None:
    """Read the overlays, change one: only what changes is written, and nothing when nothing does."""
    fake = FakeIsapiDevice("camera_g3")
    first = _text_overlay("1", "false", "Gate", "<positionX>0</positionX><positionY>576</positionY>")
    fake.documents[TEXT_OVERLAYS] = (
        f"<TextOverlayList>{first}{_text_overlay('2', 'true', 'Yard')}</TextOverlayList>"
    )
    fake.documents[f"{TEXT_OVERLAYS}/1"] = first
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        overlays = await camera.text_overlays()
        assert overlays == (
            TextOverlay("1", enabled=False, text="Gate", position=(0, 576)),
            TextOverlay("2", enabled=True, text="Yard"),
        )
        await camera.set_text_overlay(text="Door & 21 °C", enabled=True)
        method, path, body = fake.writes[-1]
        assert (method, path) == ("PUT", f"{TEXT_OVERLAYS}/1")
        assert body == _text_overlay(
            "1", "true", "Door &amp; 21 °C", "<positionX>0</positionX><positionY>576</positionY>"
        )
        written = len(fake.writes)
        await camera.set_text_overlay(overlays[0], text="Door & 21 °C", enabled=True)
        await camera.set_text_overlay()
        assert len(fake.writes) == written  # nothing changed, nothing written
        await camera.set_text_overlay(1, enabled=False)
        assert "<enabled>false</enabled><positionX>" in fake.writes[-1][2]
        with pytest.raises(aiohikvision.HikvisionError):
            await camera.set_text_overlay(3, text="Hall")  # the channel has no overlay 3


async def test_a_camera_without_text_overlays(serve: Serve) -> None:
    fake = FakeIsapiDevice("door_station")
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        assert await camera.text_overlays() == ()


async def test_an_overlay_without_its_id_is_still_written() -> None:
    """An overlay whose document lacks its id is written what it is given, and read back."""
    documents = {
        f"{TEXT_OVERLAYS}/1": "<TextOverlay><enabled>true</enabled><displayText>a</displayText></TextOverlay>"
    }

    class _Link:
        async def read_xml(self, path: str) -> XmlNode | None:
            return parse(documents[path])

        async def call(self, method: str, path: str) -> SimpleNamespace:
            assert method == "GET"
            return SimpleNamespace(text=documents[path])

        async def write_xml(self, path: str, text: str) -> None:
            documents[path] = text

    image = media_service.Image(cast("IsapiLink", _Link()))
    await image.set_text_overlay("1", text="a", enabled=True)
    assert "<enabled>true</enabled><displayText>a</displayText>" in documents[f"{TEXT_OVERLAYS}/1"]


OK = (
    "<ResponseStatus><statusCode>1</statusCode><statusString>OK</statusString>"
    "<subStatusCode>ok</subStatusCode></ResponseStatus>"
)


async def test_a_step_moves_then_stops(serve: Serve, monkeypatch: pytest.MonkeyPatch) -> None:
    """A step moves at half speed, then stops; so does a move that fails or is cancelled."""
    monkeypatch.setattr(ptz_service, "STEP_SECONDS", 0)
    fake = FakeIsapiDevice("camera_g3")
    server = await serve(fake)
    continuous = "/ISAPI/PTZCtrl/channels/1/continuous"
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        camera = hik.camera
        assert camera is not None
        await camera.step("pan_left")
        assert [write[1:] for write in fake.writes[-2:]] == [
            (continuous, "<PTZData><pan>-50</pan><tilt>0</tilt><zoom>0</zoom></PTZData>"),
            (continuous, "<PTZData><pan>0</pan><tilt>0</tilt><zoom>0</zoom></PTZData>"),
        ]
        moved = asyncio.Event()
        refuse = False

        def answer(method: str, body: str) -> web.Response:
            if "<pan>0</pan><tilt>0</tilt><zoom>0</zoom>" not in body:
                moved.set()
                if refuse:
                    return web.Response(status=403)
            return web.Response(text=OK, content_type="application/xml")

        fake.responders[continuous] = answer
        ptz = camera._ptz()
        moving = asyncio.create_task(ptz.move_for(60, zoom=10))
        await moved.wait()
        moving.cancel()
        with pytest.raises(asyncio.CancelledError):
            await moving
        assert fake.writes[-1][2] == "<PTZData><pan>0</pan><tilt>0</tilt><zoom>0</zoom></PTZData>"
        refuse = True
        with pytest.raises(aiohikvision.HikvisionError):
            await ptz.move_for(60, tilt=10)
        assert fake.writes[-1][2] == "<PTZData><pan>0</pan><tilt>0</tilt><zoom>0</zoom></PTZData>"


PTZ_CAPS = (
    "<PTZChanelCap><ContinuousPanTiltSpace><XRange><Min>-100</Min><Max>100</Max></XRange>"
    "</ContinuousPanTiltSpace><ContinuousZoomSpace><XRange><Min>-100</Min><Max>100</Max>"
    "</XRange></ContinuousZoomSpace></PTZChanelCap>"
)
PTZ_PRESETS = (
    "<PTZPresetList><PTZPreset><id>1</id><enabled>true</enabled><presetName>Gate</presetName></PTZPreset>"
    "</PTZPresetList>"
)


def _ptz_settings(
    pan: bool, tilt: bool, zoom: bool, protocol: str = "HIKVISION", *, enabled: bool = True
) -> str:
    return (
        f"<PTZChannel><enabled>{str(enabled).lower()}</enabled><panSupport>{str(pan).lower()}</panSupport>"
        f"<tiltSupport>{str(tilt).lower()}</tiltSupport><zoomSupport>{str(zoom).lower()}</zoomSupport>"
        f"<controlProtocol>{protocol}</controlProtocol></PTZChannel>"
    )


@pytest.mark.parametrize(
    ("caps", "presets", "settings", "expected"),
    [
        (None, PTZ_PRESETS, None, None),
        (PTZ_CAPS.replace("<PTZChanelCap>", "<PTZChanelCap><enabled>false</enabled>"), None, None, None),
        (PTZ_CAPS, None, _ptz_settings(True, True, True, enabled=False), None),
        (PTZ_CAPS, PTZ_PRESETS, None, PtzCapability(True, True, (Preset(1, "Gate"),))),
        (PTZ_CAPS, None, _ptz_settings(True, True, True), PtzCapability(True, True)),
        # A fixed lens on a serial PTZ head: only the zoom of the camera's own protocol
        (PTZ_CAPS, None, _ptz_settings(False, False, True), PtzCapability(False, True)),
        (PTZ_CAPS, None, _ptz_settings(False, False, True, "PELCO-D"), None),
        (
            PTZ_CAPS,
            PTZ_PRESETS,
            _ptz_settings(False, False, True, "PELCO-D"),
            PtzCapability(presets=(Preset(1, "Gate"),)),
        ),
        (PTZ_CAPS, None, _ptz_settings(True, False, False), PtzCapability(True, False)),
        ("<PTZChanelCap/>", None, None, None),
    ],
)
def test_the_capabilities_of_a_ptz(
    caps: str | None, presets: str | None, settings: str | None, expected: PtzCapability | None
) -> None:
    """Continuous movement as the capabilities offer it, less what the channel's head cannot do."""
    found = media_service.parse_ptz_capabilities(
        parse(caps) if caps else None,
        parse(presets) if presets else None,
        parse(settings) if settings else None,
    )
    assert found == expected


async def test_a_ptz_channel_asked_its_capabilities(serve: Serve) -> None:
    fake = FakeIsapiDevice("camera_g3")
    fake.documents["/ISAPI/PTZCtrl/channels/1/capabilities"] = PTZ_CAPS
    fake.documents["/ISAPI/PTZCtrl/channels/1/presets"] = PTZ_PRESETS
    server = await serve(fake)
    async with aiohikvision.connect("127.0.0.1", fake.username, fake.password, port=server.port) as hik:
        ptz = media_service.Ptz(hik.device.link)
        assert await ptz.capabilities() == PtzCapability(True, True, (Preset(1, "Gate"),))
        assert await ptz.capabilities(2) is None


def test_the_directions_of_a_ptz() -> None:
    """A channel steps in the directions it can move."""
    assert PtzCapability(pan_tilt=True).directions == ["pan_left", "pan_right", "tilt_up", "tilt_down"]
    assert PtzCapability(zoom=True).directions == ["zoom_in", "zoom_out"]
    assert PtzCapability().directions == []


@pytest.mark.parametrize(
    ("status", "healthy"),
    [("ok", True), ("idle", True), ("sleeping", True), ("normal", True), ("error", False), (None, False)],
)
def test_a_healthy_disk(status: str | None, healthy: bool) -> None:  # parametrized
    """A disk works when it records, and when the recorder spun it down."""
    assert Disk(1, None, nas=False, status=status, capacity_mb=None, free_mb=None).healthy is healthy
