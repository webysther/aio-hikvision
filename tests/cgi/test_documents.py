"""The elements CGI spells differently, renamed on the way in and back on the way out."""

from __future__ import annotations

import pytest

from aiohikvision.cgi.documents import CgiDialect

STREAM = "/ISAPI/Streaming/channels/101"
IMAGE = "/ISAPI/Image/channels/1"
TEXT = "/ISAPI/System/Video/inputs/channels/1/overlays/text/1"


def test_a_document_is_read_as_isapi_and_written_back_as_cgi() -> None:
    """Attributes, empty elements and prefixes are kept; a longer name that starts alike is not touched."""
    dialect = CgiDialect()
    theirs = b'<a:Video><a:keyFrameInterval min="1">50</a:keyFrameInterval><keyFrameIntervals/></a:Video>'
    ours = b'<a:Video><a:GovLength min="1">50</a:GovLength><keyFrameIntervals/></a:Video>'
    assert dialect.answer(STREAM, theirs) == ours
    assert dialect.body(STREAM, ours) == theirs


def test_a_device_that_already_writes_as_isapi_is_written_so() -> None:
    """Some cameras of before ISAPI have its names: what was not renamed in the read stays as it is."""
    dialect = CgiDialect()
    theirs = b"<Video><GovLength>50</GovLength></Video>"
    assert dialect.answer(STREAM, theirs) == theirs
    assert dialect.body(STREAM, theirs) == theirs


def test_a_document_written_without_being_read_has_the_names_of_cgi() -> None:
    """Nothing says otherwise."""
    written = CgiDialect().body(TEXT, b"<TextOverlay><displayText>Gate</displayText></TextOverlay>")
    assert written == b"<TextOverlay><message>Gate</message></TextOverlay>"


def test_the_newer_section_takes_the_name_of_the_old_one() -> None:
    """A firmware with both has the settings of ISAPI in the newer: the two are swapped, and back."""
    dialect = CgiDialect()
    theirs = (
        b"<ImageChannel><WDR><enabled>true</enabled></WDR><WDRExt><mode>open</mode></WDRExt></ImageChannel>"
    )
    ours = (
        b"<ImageChannel><WDRExt><enabled>true</enabled></WDRExt><WDR><mode>open</mode></WDR></ImageChannel>"
    )
    assert dialect.answer(IMAGE, theirs) == ours
    assert dialect.body(IMAGE, ours) == theirs


def test_a_document_with_the_same_names_in_both_is_left_alone() -> None:
    """Not even decoded."""
    dialect = CgiDialect()
    assert dialect.answer("/ISAPI/System/time", b"\xff<Time/>") == b"\xff<Time/>"
    assert dialect.body("/ISAPI/System/time", b"\xff<Time/>") == b"\xff<Time/>"


@pytest.mark.parametrize(
    ("listed", "sent"),
    [
        (
            "<StreamingChannel><id>1</id></StreamingChannel><StreamingChannel><id>2</id></StreamingChannel>",
            "2",
        ),
        ('<StreamingChannel version="1.0"><id>101</id></StreamingChannel>', "102"),
    ],
    ids=["by_place", "by_channel"],
)
def test_a_stream_is_named_as_the_device_lists_it(listed: str, sent: str) -> None:
    """``102`` is sent as ``2`` to a camera that numbers its streams by their place."""
    dialect = CgiDialect()
    document = f"<StreamingChannelList>{listed}</StreamingChannelList>".encode()
    assert dialect.path("/ISAPI/Streaming/channels/102/picture") == "/Streaming/channels/102/picture"
    dialect.answer("/ISAPI/Streaming/channels", document)
    assert dialect.path("/ISAPI/Streaming/channels/102/picture") == f"/Streaming/channels/{sent}/picture"
    assert dialect.path("/ISAPI/Streaming/channels") == "/Streaming/channels"
