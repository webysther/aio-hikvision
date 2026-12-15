"""What a door station says of its SIP lines' limits, of the numbers it calls by P2P and of its codecs."""

from __future__ import annotations

import ipaddress
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.models.voip import SIP_PORT, P2pNumber
from aiohikvision.parsers._json import integer, text
from aiohikvision.parsers.intercom import objects, parse_limits

if TYPE_CHECKING:
    from aiohikvision.models.intercom import FieldLimits

LINE_FIELDS: Final = {
    "server": "proxy",
    "port": "proxyPort",
    "number": "authID",
    "user_name": "userName",
    "password": "password",
    "display_name": "displayName",
    "expires": "expires",
}
"""The element of each field of a ``VoipAccount`` in the settings of a line. The names mislead: the
door station registers as ``authID`` (the **Number** of its web page) and logs in as ``userName``
(**Register User Name**)."""
ADDRESS_FIELDS: Final = {"ipv4Address": "ipV4Address", "ipv6Address": "ipV6Address", "hostName": "hostName"}
"""The member that holds the address, for each ``addressingFormatType``."""


def parse_line_limits(document: str | None) -> dict[str, FieldLimits]:
    """Return what a line takes in each field of a ``VoipAccount``; empty when it does not say."""
    limits = parse_limits(document or "")
    return {
        name: found for name, element in LINE_FIELDS.items() if (found := limits.get(f"Standard/{element}"))
    }


def address_kind(address: str) -> str:
    """Return the ``addressingFormatType`` of an address; what is no IP address is a host name."""
    try:
        return f"ipv{ipaddress.ip_address(address).version}Address"
    except ValueError:
        return "hostName"


def parse_p2p_numbers(document: object) -> tuple[P2pNumber, ...]:
    """Return the numbers of a page of ``SearchSIPP2PCallInfo``; one without its id is left out."""
    return tuple(
        P2pNumber(
            id=entry_id,
            number=number,
            address=next((found for name in ADDRESS_FIELDS.values() if (found := text(entry.get(name)))), ""),
            port=integer(entry.get("port")) or SIP_PORT,
            period=integer(entry.get("periodNumber")),
            building=integer(entry.get("buildingNumber")),
            unit=integer(entry.get("unitNumber")),
        )
        for entry in _list(document, "matchResults")
        if (entry_id := integer(entry.get("P2PID"))) is not None
        and (number := integer(entry.get("callNumber"))) is not None
    )


def parse_codecs(document: object) -> tuple[str, ...]:
    """Return the codecs of ``AudioCodingPriorityParams``, the first it offers first."""
    ranked = sorted(
        (rank, codec)
        for entry in _list(document, "priorityParamsList")
        if (rank := integer(entry.get("priorityID"))) is not None
        and (codec := text(entry.get("audioEncoding"))) is not None
    )
    return tuple(codec for _, codec in ranked)


def _list(document: object, name: str) -> list[dict[str, Any]]:
    return objects(document.get(name)) if isinstance(document, dict) else []


__all__ = [
    "ADDRESS_FIELDS",
    "LINE_FIELDS",
    "address_kind",
    "parse_codecs",
    "parse_line_limits",
    "parse_p2p_numbers",
]
