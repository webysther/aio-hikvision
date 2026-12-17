"""Answers of a device made safe to share: no account, address, serial or name of a home."""

from __future__ import annotations

import ipaddress
from typing import TYPE_CHECKING

from aiohikvision.isapi.wire.anonymize import Anonymizer
from aiohikvision.isapi.wire.scrub import MASK

if TYPE_CHECKING:
    import pytest


def test_addresses_are_replaced_the_same_way_everywhere(monkeypatch: pytest.MonkeyPatch) -> None:
    """Each address becomes a documentation address, the same one wherever it appears.

    The documentation ranges are left as they are by design, and no other address goes in the
    tests: so here 203.0.113.0/24 plays a home's addresses, no longer left as it is.
    """
    monkeypatch.setattr(
        "aiohikvision.isapi.wire.anonymize._DOCUMENTATION",
        (ipaddress.ip_network("192.0.2.0/24"), ipaddress.ip_network("198.51.100.0/24")),
    )
    anonymizer = Anonymizer()
    first = anonymizer.text("<ipAddress>203.0.113.3</ipAddress><gateway>203.0.113.1</gateway>")
    second = anonymizer.text('{"server": "203.0.113.3"}')
    assert first == "<ipAddress>192.0.2.2</ipAddress><gateway>192.0.2.3</gateway>"
    assert second == '{"server": "192.0.2.2"}'


def test_what_identifies_nobody_stays() -> None:
    """Loopback, masks, 0.0.0.0, the documentation ranges and versions are left as they are."""
    text = (
        "127.0.0.1 0.0.0.0 255.255.255.0 192.0.2.10 198.51.100.7 203.0.113.9 "
        "<bspVersion>V1.4.0.790168</bspVersion> <dspVersion>V2.9.20 build 20250610</dspVersion> 999.1.1.1"
    )
    assert Anonymizer().text(text) == text


def test_names_and_secrets_are_masked() -> None:
    """The names people give, the given secrets, serials and MAC addresses are masked."""
    anonymizer = Anonymizer(["s3cret", "", "SERIAL123"])
    text = anonymizer.text(
        "<deviceName>Casa Rossi</deviceName><channelName>Front</channelName><name>COM1</name>"
        "<serialNumber>X</serialNumber><macAddress>00:00:5e:00:53:01</macAddress>"
        '<note>s3cret in SERIAL123</note>{"doorName": "Gate", "doorNo": "1"}'
    )
    assert text == (
        f"<deviceName>{MASK}</deviceName><channelName>{MASK}</channelName><name>{MASK}</name>"
        f"<serialNumber>{MASK}</serialNumber><macAddress>{MASK}</macAddress>"
        f'<note>{MASK} in {MASK}</note>{{"doorName": "{MASK}", "doorNo": "1"}}'
    )


def test_more_addresses_than_a_range() -> None:
    """Past the first documentation range, addresses come from the second."""
    anonymizer = Anonymizer()
    replaced = [anonymizer.text(f"10.0.{index // 250}.{index % 250 + 1}") for index in range(260)]
    assert replaced[0] == "192.0.2.2"
    assert replaced[252] == "192.0.2.254"
    assert replaced[253] == "198.51.100.2"  # .1 of each range reads as a gateway: skipped
    assert len(set(replaced)) == 260


def test_a_value_that_identifies_nobody_masks_nothing() -> None:
    """A MAC address given as 0, an empty one, all zeros or too short to say anything, masks nothing.

    A DS-PWA48-E-WB on V1.2.9 build 240621 gave its MAC address as 0: every 0 of its report was masked,
    the date of its firmware too.
    """
    nothing = ("", "0", "00:00:00:00:00:00", "000000000000", "0.0.0.0", "ab")  # noqa: S104 - a value, never bound
    anonymizer = Anonymizer(nothing)
    text = '<firmwareVersion>V1.2.9</firmwareVersion> {"firmwareReleasedDate": "build 240621", "zone": 10}'
    assert anonymizer.text(text) == text


def test_a_secret_is_masked_wherever_it_appears_but_inside_a_markup_name() -> None:
    """A secret is masked glued to anything, as a whole name, but never inside a longer name.

    Masking whole words only would let a serial in a file name, or a token in a URL, through.
    """
    anonymizer = Anonymizer(["E12345678", "operator", "t0k3n"])
    text = anonymizer.text(
        "<serialNumber2>E12345678</serialNumber2> E12345678_20261217.jpg xE12345678 E123456789 "
        "http://host/path?a=1t0k3nz <operator>x</operator> <x>operator</x> operator_1 xoperatorx "
        '<operatorKeypadPassword operatorLevel="operator1"/> {"operatorId": "operator", "operator": 1}'
    )
    assert text == (
        f"<serialNumber2>{MASK}</serialNumber2> {MASK}_20261217.jpg x{MASK} {MASK}9 "
        f"http://host/path?a=1{MASK}z <{MASK}>x</{MASK}> <x>{MASK}</x> {MASK}_1 x{MASK}x "
        f'<operatorKeypadPassword operatorLevel="{MASK}1"/> {{"operatorId": "{MASK}", "{MASK}": 1}}'
    )


def test_secrets_that_overlap_are_masked_once() -> None:
    """Overlapping or nested secrets make one mask, and no secret is found inside the mask."""
    anonymizer = Anonymizer(["abcd", "cdef", "bcd", "RED"])
    assert anonymizer.text("abcdef abcd") == f"{MASK} {MASK}"
