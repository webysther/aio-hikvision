"""The UDP ports of the calls: any free one, or those of a fixed range."""

from __future__ import annotations

import asyncio
import errno
import socket
from unittest.mock import AsyncMock

import pytest

from aiohikvision.rtp.ports import NoFreePort, UdpPorts

HOST = "127.0.0.1"


def three_free_ports() -> range:
    """Return three ports in a row that nobody has now."""
    for first in range(47000, 48000, 3):
        sockets = [socket.socket(socket.AF_INET, socket.SOCK_DGRAM) for _ in range(3)]
        try:
            for offset, opened in enumerate(sockets):
                opened.bind((HOST, first + offset))
        except OSError:
            continue
        finally:
            for opened in sockets:
                opened.close()
        return range(first, first + 3)
    pytest.fail("no three free ports in a row")


def port_of(transport: asyncio.DatagramTransport) -> int:
    """Return the port a socket has."""
    return int(transport.get_extra_info("sockname")[1])


async def test_any_free_port() -> None:
    """Without a range the system chooses."""
    transport, _ = await UdpPorts().open(asyncio.DatagramProtocol, HOST)
    assert port_of(transport) > 0
    transport.close()


async def test_a_range_is_taken_in_turn_and_runs_out() -> None:
    """Each port once, then none; one given back is found again."""
    wanted = three_free_ports()
    ports = UdpPorts(wanted)
    opened = [(await ports.open(asyncio.DatagramProtocol, HOST))[0] for _ in wanted]
    assert [port_of(transport) for transport in opened] == list(wanted)
    with pytest.raises(NoFreePort, match=f"{wanted[0]} to {wanted[-1]} is taken"):
        await ports.open(asyncio.DatagramProtocol, HOST)
    opened[1].close()
    await asyncio.sleep(0)
    again, _ = await ports.open(asyncio.DatagramProtocol, HOST)
    assert port_of(again) == wanted[1]
    for transport in (opened[0], opened[2], again):
        transport.close()


async def test_a_port_just_left_is_not_the_next_one() -> None:
    """What a peer still sends to the last call does not reach the next."""
    wanted = three_free_ports()
    ports = UdpPorts(wanted)
    first, _ = await ports.open(asyncio.DatagramProtocol, HOST)
    first.close()
    await asyncio.sleep(0)
    second, _ = await ports.open(asyncio.DatagramProtocol, HOST)
    assert port_of(second) == wanted[1]
    second.close()


async def test_an_address_that_is_not_ours_is_said_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only a port that is taken has the next one tried."""
    refuse = AsyncMock(side_effect=OSError(errno.EADDRNOTAVAIL, "not ours"))
    monkeypatch.setattr(asyncio.get_running_loop(), "create_datagram_endpoint", refuse)
    with pytest.raises(OSError, match="not ours"):
        await UdpPorts(range(40000, 40010)).open(asyncio.DatagramProtocol, "192.0.2.1")
    assert refuse.await_count == 1


@pytest.mark.parametrize("ports", [range(0), range(10), range(65530, 65540)])
def test_ports_that_are_none(ports: range) -> None:
    """An empty range, port 0 and a port past the last are refused when they are given."""
    with pytest.raises(ValueError, match="ports from 1 to 65535"):
        UdpPorts(ports)
