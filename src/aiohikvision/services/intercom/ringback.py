"""The ringback tone of a door station: what a visitor hears while it rings.

A door station keeps it at ``/ISAPI/VideoIntercom/ringBackTone`` (JSON), as a DS-KD8003
(V3.7.3) answers and its web page's scripts use it:

- its capabilities (``ringBackTone/capabilities?format=json``): the slots (``ringID``: one, 1),
  the length of a name (``ringName``: 1 to 32), the size of a file (``ringSize``: up to
  819200 bytes), the types it takes (``ringType``: ``wav`` only), and whether a tone can be
  imported (``isSupportImportData``) and deleted (``isSupportDeleteTheData``);
- the tone set (``ringBackTone/params?format=json``): ``{"RingParam": [...]}``, an entry
  (``enable``, ``ringID``, ``ringName``, ``ringSize``, ``ringType``) per slot that holds one;
  ``{"RingParam": []}`` with none;
- importing one, in two steps as its web page does: the file, raw (``PUT
  ringBackTone?ringID=<slot>``; the page adds a ``token``, which digest authentication does not
  need), then its params, enabled. A DS-KD8003 took both on 2026-12-07;
- deleting one: ``DELETE ringBackTone/<slot>?format=json``, the ``ringBackToneDelete`` address
  of the web page's table, which its capabilities' ``isSupportDeleteTheData`` announces. The
  page itself shows no button for it (only the switch that enables the tone): this request is
  ISAPI's, not yet tried on a door station.

What a tone must be: the web page checks only that the file is not empty, its extension (one
of ``ringType``), its size and the length of its name in UTF-8 bytes, nothing of the sound in
it. The library checks the same, and that the file is a WAV (a RIFF header of form ``WAVE``).
A DS-KD8003 took an 8 kHz, mono, 16-bit PCM WAV: the rate of the G.711 sound of its calls.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Final

from aiohikvision.isapi.wire.faults import Unsupported
from aiohikvision.services.write import VerifyMismatch

if TYPE_CHECKING:
    from aiohikvision.isapi.wire.link import IsapiLink

CAPABILITIES = "/ISAPI/VideoIntercom/ringBackTone/capabilities?format=json"
PARAMS = "/ISAPI/VideoIntercom/ringBackTone/params?format=json"
IMPORT = "/ISAPI/VideoIntercom/ringBackTone?ringID={ring_id}"
DELETE = "/ISAPI/VideoIntercom/ringBackTone/{ring_id}?format=json"
# The type of the tones the library imports: the only one a DS-KD8003 offers (``ringType``).
WAV: Final = "wav"
# A WAV file is a RIFF file whose form type, at bytes 8 to 11, is WAVE (the RIFF specification).
RIFF_ID: Final = b"RIFF"
WAVE_FORM: Final = b"WAVE"
WAVE_FORM_START: Final = 8
WAVE_FORM_END: Final = 12
# What a browser sends a .wav file as, the body of the web page's upload.
WAV_CONTENT_TYPE: Final = "audio/wav"


@dataclass(frozen=True, slots=True)
class RingbackLimits:
    """What the ringback tone of a door station may be."""

    max_bytes: int
    """The largest size of its WAV file, in bytes (819200 on a DS-KD8003)."""
    max_name_length: int
    """The longest name, in UTF-8 bytes (32 on a DS-KD8003)."""


@dataclass(frozen=True, slots=True)
class RingbackTone:
    """The ringback tone a door station has."""

    name: str
    """Its name without its extension, as the door station keeps it; empty when it has none."""
    size: int
    """The size of its file, in bytes; 0 when the door station does not say."""
    enabled: bool
    """Whether the door station plays it while it rings (the switch of its web page)."""


@dataclass(frozen=True, slots=True)
class RingbackCapabilities:
    """The capabilities of the ringback tone: its limits, and the slot a tone goes in."""

    limits: RingbackLimits
    """What a tone may be."""
    ring_id: int
    """The slot a tone is imported into (``ringID``: the lowest the door station offers, 1 on a
    DS-KD8003)."""


def _bound(entry: Any, key: str) -> int | None:  # noqa: ANN401  # JSON
    """Return a whole bound (``@min``, ``@max``) of a capability; None when it gives none."""
    value = entry.get(key) if isinstance(entry, dict) else None
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def parse_capabilities(document: Any) -> RingbackCapabilities | None:  # noqa: ANN401  # JSON
    """Return what the door station takes; None when it imports no WAV tone."""
    body = document.get("RingBackToneCap") if isinstance(document, dict) else None
    if not isinstance(body, dict) or body.get("isSupportImportData") is False:
        return None
    ring_type = body.get("ringType")
    types = ring_type.get("@opt") if isinstance(ring_type, dict) else None
    offered = types if isinstance(types, list) else str(types or "").split(",")
    ring_id = _bound(body.get("ringID"), "@min")
    max_bytes = _bound(body.get("ringSize"), "@max")
    max_name = _bound(body.get("ringName"), "@max")
    if WAV not in offered or ring_id is None or max_bytes is None or max_name is None:
        return None
    return RingbackCapabilities(RingbackLimits(max_bytes=max_bytes, max_name_length=max_name), ring_id)


def _entries(document: Any) -> list[dict[str, Any]]:  # noqa: ANN401  # JSON
    """Return the entries of the params, one per slot that holds a tone."""
    listed = document.get("RingParam") if isinstance(document, dict) else None
    return [entry for entry in listed if isinstance(entry, dict)] if isinstance(listed, list) else []


def parse_tone(document: Any) -> RingbackTone | None:  # noqa: ANN401  # JSON
    """Return the tone the params hold (the first slot's); None with none."""
    entries = _entries(document)
    if not entries:
        return None
    entry = entries[0]
    size = entry.get("ringSize")
    return RingbackTone(
        name=str(entry.get("ringName") or ""),
        size=size if isinstance(size, int) else 0,
        enabled=entry.get("enable") is True,
    )


def parse_slots(document: Any) -> tuple[int, ...]:  # noqa: ANN401  # JSON
    """Return the slots (``ringID``) that hold a tone."""
    return tuple(ring_id for entry in _entries(document) if isinstance(ring_id := entry.get("ringID"), int))


def is_wav(data: bytes) -> bool:
    """Whether the bytes are a WAV file: a RIFF header of form ``WAVE``."""
    return data.startswith(RIFF_ID) and data[WAVE_FORM_START:WAVE_FORM_END] == WAVE_FORM


def tone_name(name: str) -> str:
    """Return the name a tone is kept under: without ``.wav``, as the web page sends it."""
    return re.sub(r"\.wav$", "", name.strip(), flags=re.IGNORECASE)


def params_document(ring_id: int, name: str, size: int) -> dict[str, Any]:
    """Return the params of an imported tone, enabled."""
    return {
        "RingParam": [
            {"enable": True, "ringID": ring_id, "ringName": name, "ringSize": size, "ringType": WAV}
        ]
    }


async def _read_capabilities(link: IsapiLink) -> RingbackCapabilities | None:
    return parse_capabilities(await link.read_json(CAPABILITIES, optional=True))


async def read_limits(link: IsapiLink) -> RingbackLimits | None:
    """Read what its ringback tone may be; None when it has none to import."""
    capabilities = await _read_capabilities(link)
    return capabilities.limits if capabilities is not None else None


async def read_tone(link: IsapiLink) -> RingbackTone | None:
    """Read the ringback tone it has; None with none, or when it does not say."""
    return parse_tone(await link.read_json(PARAMS, optional=True))


async def set_tone(link: IsapiLink, name: str, wav: bytes) -> None:
    """Import a WAV as its ringback tone, enable it, and read it back.

    ``ValueError`` before anything is sent: not a WAV, larger than the door station takes, a
    name empty or longer than it takes. ``Unsupported`` when it imports no tone; a tone that
    does not read back as written raises ``VerifyMismatch``.
    """
    kept = tone_name(name)
    if not kept:
        msg = "a ringback tone needs a name"
        raise ValueError(msg)
    if not is_wav(wav):
        msg = "a ringback tone must be a WAV file"
        raise ValueError(msg)
    capabilities = await _read_capabilities(link)
    if capabilities is None:
        msg = "the door station imports no ringback tone"
        raise Unsupported(msg)
    limits = capabilities.limits
    if len(wav) > limits.max_bytes:
        msg = f"a ringback tone takes at most {limits.max_bytes} bytes, not {len(wav)}"
        raise ValueError(msg)
    if len(kept.encode()) > limits.max_name_length:
        msg = f"the name of a ringback tone takes at most {limits.max_name_length} bytes"
        raise ValueError(msg)
    await link.call(
        "PUT", IMPORT.format(ring_id=capabilities.ring_id), body=wav, content_type=WAV_CONTENT_TYPE
    )
    params = params_document(capabilities.ring_id, kept, len(wav))
    await link.call("PUT", PARAMS, body=json.dumps(params), content_type="application/json")
    if await read_tone(link) != RingbackTone(kept, len(wav), enabled=True):
        msg = "the door station did not keep the ringback tone"
        raise VerifyMismatch(msg, 200, element="RingParam")


async def remove_tone(link: IsapiLink) -> None:
    """Delete its ringback tone, leaving it with none, and read it back.

    A door station without one is left as it is. One still there after the delete raises
    ``VerifyMismatch``.
    """
    slots = parse_slots(await link.read_json(PARAMS, optional=True))
    for ring_id in slots:
        await link.call("DELETE", DELETE.format(ring_id=ring_id))
    if slots and await read_tone(link) is not None:
        msg = "the door station kept its ringback tone"
        raise VerifyMismatch(msg, 200, element="RingParam")


__all__ = [
    "RingbackCapabilities",
    "RingbackLimits",
    "RingbackTone",
    "is_wav",
    "parse_capabilities",
    "parse_slots",
    "parse_tone",
    "read_limits",
    "read_tone",
    "remove_tone",
    "set_tone",
    "tone_name",
]
