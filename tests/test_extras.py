"""Each part needs its extra only: the default install imports no dependency.

Every check runs in a new interpreter where the modules of the missing extras cannot be
imported (``sys.modules[name] = None``), as after ``pip install aiohikvision`` alone.
"""

from __future__ import annotations

import subprocess
import sys
import textwrap
import types

import pytest

from aiohikvision import MissingExtra
from aiohikvision._extras import EXTRAS, require

DEPENDENCIES = sorted({module for modules in EXTRAS.values() for module in modules})


def run_without(missing: list[str], code: str) -> str:
    """Run code where the given modules cannot be imported; return what it printed."""
    blocked = "".join(f"sys.modules[{name!r}] = None\n" for name in missing)
    script = f"import sys\n{blocked}{textwrap.dedent(code)}"
    done = subprocess.run(  # noqa: S603  # our own interpreter and script
        [sys.executable, "-c", script], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def test_the_core_needs_no_dependency() -> None:
    """Without any extra the models, the behaviours and the errors work, and load nothing else."""
    printed = run_without(
        DEPENDENCIES,
        """
        import aiohikvision
        from aiohikvision import Firmware, Identity, KNOWN_RULES, resolve

        door = Identity("S", "DS-KD8003-IME1(B)", "N", Firmware.parse("V3.7.3"))
        print(resolve(door, KNOWN_RULES).behaviours.talk_packet)
        loaded = {name.split(".")[0] for name, module in sys.modules.items() if module is not None}
        print(sorted(loaded & {"aiohttp", "yarl", "defusedxml", "aiosipua", "aiortc", "cryptography", "av"}))
        """,
    )
    assert printed.split() == ["40ms", "[]"]


@pytest.mark.parametrize(
    ("missing", "code", "extra"),
    [
        (["aiohttp"], "aiohikvision.HikvisionClient", "isapi"),
        (["aiohttp"], "aiohikvision.DoorStation", "isapi"),
        (["yarl"], "aiohikvision.Device", "isapi"),
        (["aiosipua"], "aiohikvision.CallServer", "sip"),
        (["aiohttp"], "__import__('aiohikvision.isapi')", "isapi"),
        (["aiohttp"], "__import__('aiohikvision.parsers')", "isapi"),
        (["aiohttp"], "__import__('aiohikvision.services')", "isapi"),
        (["aiohttp"], "__import__('aiohikvision.client')", "isapi"),
        (["yarl"], "__import__('aiohikvision.cgi')", "cgi"),
        (["aiosipua"], "__import__('aiohikvision.sip')", "sip"),
        (["aiosipua"], "aiohikvision.CallHistory", "sip"),
        (["aiortc"], "aiohikvision.BrowserSound", "webrtc"),
        (["aiortc"], "__import__('aiohikvision.rtp.webrtc')", "webrtc"),
        (["av"], "aiohikvision.LiveHub", "rtsp"),
        (["audioop"], "aiohikvision.RtpPacket", "rtp"),
        (["audioop"], "__import__('aiohikvision.media.g711')", "rtp"),
        (["av"], "__import__('aiohikvision.rtsp')", "rtsp"),
        (["cryptography"], "__import__('aiohikvision.services.crypto')", "crypto"),
        (["cryptography"], "__import__('aiohikvision.sdk')", "sdk"),
        (["aiohttp"], "aiohikvision.CloudAccount", "cloud"),
        (["cryptography"], "aiohikvision.HikConnectApp", "cloud"),
        (["aiohttp"], "__import__('aiohikvision.shim')", "shim"),
    ],
)
def test_a_part_without_its_extra_says_how_to_install_it(missing: list[str], code: str, extra: str) -> None:
    """A name or a module of a part without its extra raises MissingExtra, with the pip command."""
    printed = run_without(
        missing,
        f"""
        import aiohikvision

        try:
            {code}
        except aiohikvision.MissingExtra as err:
            print(err.extra, "|", err)
        """,
    )
    assert printed.startswith(f"{extra} | aiohikvision[{extra}] is needed")
    assert f'pip install "aiohikvision[{extra}]"' in printed


def test_isapi_without_defusedxml() -> None:
    """Without defusedxml the XML of the devices is read by the guarded parser: ISAPI works."""
    printed = run_without(
        ["defusedxml"],
        """
        import aiohikvision
        from aiohikvision.isapi.wire.xmlview import parse

        print(aiohikvision.Device.__name__, parse("<a><b>1</b></a>").text("b"))
        """,
    )
    assert printed.split() == ["Device", "1"]


def test_rtp_needs_aiortc_and_audioop() -> None:
    """RTP needs aiortc and audioop-lts (G.711) installed; aiortc brings PyAV and cryptography."""
    printed = run_without(
        [module for module in DEPENDENCIES if module not in {"aiortc", "audioop", "av", "cryptography"}],
        """
        import aiohikvision

        print(aiohikvision.RtpPacket.parse(b"") is None, aiohikvision.Packetizer.__name__)
        """,
    )
    assert printed.split() == ["True", "Packetizer"]


def test_calls_without_video_load_neither_aiortc_nor_pyav() -> None:
    """The sound of a call and a CallServer without video import neither: only the video of a call does."""
    printed = run_without(
        [],
        """
        import aiohikvision
        from aiohikvision.sip.calls import CallServer

        def loaded():
            names = {name.split(".")[0] for name, module in sys.modules.items() if module is not None}
            return ",".join(sorted(names & {"aiortc", "av"})) or "-"

        print(aiohikvision.RtpPacket.parse(b"") is None, aiohikvision.VideoAnswer.RECEIVE, loaded())
        from aiohikvision.sip.video import AiortcVideoCall

        print(AiortcVideoCall.__name__, loaded())
        """,
    )
    assert printed.split() == ["True", "receive", "-", "AiortcVideoCall", "aiortc,av"]


def test_the_call_video_with_pyav_needs_no_aiortc() -> None:
    """VideoSource.PYAV needs PyAV only ([rtsp]): the integration of a door gets it without aiortc."""
    printed = run_without(
        ["aiortc"],
        """
        import aiohikvision
        from aiohikvision.sip.calls import CallServer
        from aiohikvision.sip.transport import Transport

        server = CallServer(
            Transport(local_addr=("127.0.0.1", 0)),
            advertise="127.0.0.1",
            video=aiohikvision.VideoAnswer.RECEIVE,
            video_source=aiohikvision.VideoSource.PYAV,
        )
        from aiohikvision.sip.video_pyav import PyAvVideoCall
        from aiohikvision.sip.call_video import CallVideo

        print(PyAvVideoCall.__name__, CallVideo.__name__)
        try:
            transport = Transport(local_addr=("127.0.0.1", 0))
            CallServer(transport, advertise="127.0.0.1", video=aiohikvision.VideoAnswer.RECEIVE)
        except aiohikvision.MissingExtra as err:
            print(err.extra)
        """,
    )
    assert printed.split() == ["PyAvVideoCall", "CallVideo", "video"]


def test_level_3_without_live_video() -> None:
    """Without PyAV a device connects as before: only ``camera.live()`` asks for ``[rtsp]``."""
    printed = run_without(
        ["av"],
        """
        import aiohikvision
        from aiohikvision.patterns.hikvision import Live

        print(aiohikvision.connect.__name__)
        try:
            Live().hub
        except aiohikvision.MissingExtra as err:
            print(err.extra)
        """,
    )
    assert printed.split() == ["connect", "rtsp"]


def test_the_names_of_the_package() -> None:
    """Every name of the package is listed and reachable; an unknown one is an AttributeError."""
    import aiohikvision  # noqa: PLC0415  # the module under test

    assert dir(aiohikvision) == sorted(aiohikvision.__all__)
    for name in aiohikvision.__all__:
        assert getattr(aiohikvision, name) is not None
    with pytest.raises(AttributeError, match="no attribute 'Nothing'"):
        _ = aiohikvision.Nothing


def test_require_an_extra(monkeypatch: pytest.MonkeyPatch) -> None:
    """An extra whose modules are installed is required silently; a missing one raises."""
    require("isapi")
    require("rtp")
    require("video")
    monkeypatch.setitem(sys.modules, "aiortc", None)
    with pytest.raises(MissingExtra, match=r'pip install "aiohikvision\[video\]"'):
        require("video")
    monkeypatch.setitem(sys.modules, "aiosipua", None)
    with pytest.raises(MissingExtra, match=r'pip install "aiohikvision\[sip\]"'):
        require("sip")
    # A module whose import half failed is no module either
    monkeypatch.setitem(sys.modules, "aiosipua", types.ModuleType("aiosipua"))
    with pytest.raises(MissingExtra, match=r'pip install "aiohikvision\[sip\]"'):
        require("sip")
    error = MissingExtra("sip", "aiosipua")
    assert isinstance(error, ImportError)
    assert error.name == "aiosipua"
    assert error.translation_key == "missing_extra"


def test_a_choice_says_whether_it_is_installed() -> None:
    """Each strategy names its extra and says whether it is installed, without importing it."""
    printed = run_without(
        ["aiortc"],
        """
        import sys

        import aiohikvision

        choices = (*aiohikvision.RtpParser, *aiohikvision.VideoSource)
        print(*(f"{choice.value}:{choice.extra}:{choice.installed}" for choice in choices))
        print("av" in sys.modules)
        """,
    )
    assert printed.split() == [
        "stdlib:rtp:True",
        "aiortc:video:False",
        "aiortc:video:False",
        "pyav:rtsp:True",
        "False",
    ]


def test_installed_follows_what_is_found(monkeypatch: pytest.MonkeyPatch) -> None:
    """A choice is installed while its modules are found, and not once they are not."""
    from aiohikvision import RtpParser, VideoSource  # noqa: PLC0415

    assert (RtpParser.STDLIB.installed, VideoSource.PYAV.installed) == (True, True)
    assert RtpParser.STDLIB.extra == "rtp"
    monkeypatch.setattr("importlib.util.find_spec", lambda _name: None)
    assert (RtpParser.AIORTC.installed, VideoSource.AIORTC.installed) == (False, False)
