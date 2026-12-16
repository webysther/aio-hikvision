# Copyright (c) 2026 yannik2480, MIT License
"""Writing a setting of a device and checking that it took.

A device can answer 200 to a write and keep its old value (a firmware that ignores an
element, a value out of its range). :func:`patch_and_verify` (XML) and
:func:`patch_json_and_verify` (JSON) change only the elements they are given, write the
document back and read it again; a value that did not stick raises :class:`VerifyMismatch`.
The services of the library write their settings this way, and so can an integration that
writes a resource the library has no service for.
"""

from __future__ import annotations

import html
import json
from typing import Any, Final

from aiohikvision.isapi.wire.faults import DeviceRejected, Unsupported
from aiohikvision.isapi.wire.link import IsapiLink
from aiohikvision.isapi.wire.xmlview import RawDocument

# Elements whose read-back value may be shown when it differs: protocol and addressing names.
# Everything else can hold a secret (a webhook id, an address) and is only named.
SHOWN_ON_MISMATCH: Final = frozenset({"protocoltype", "addressingformattype", "portno"})


class VerifyMismatch(DeviceRejected):
    """The device accepted a write but reads back a different value."""

    translation_key = "verify_mismatch"

    def __init__(
        self,
        message: str,
        status: int,
        sub_status: str | None = None,
        *,
        element: str = "",
        actual: str | None = None,
    ) -> None:
        """Name the element that did not stick (``element``) and what it reads back as.

        ``actual`` is kept only for the elements of ``SHOWN_ON_MISMATCH``; for any other it is
        None, since the value could be a secret.
        """
        super().__init__(message, status, sub_status)
        # Name of the element that did not stick, and what the device reads back for it when
        # that value is shown (SHOWN_ON_MISMATCH only).
        self.element = element
        self.actual = actual


def reads_back_as(actual: str, value: str) -> bool:
    """Whether the device kept ``value``.

    Case does not count (``HTTP`` reads back as ``http``). A path is accepted when the device
    reads it back as a full address ending in it. Any other difference, empty values included,
    is a mismatch.
    """
    actual, value = actual.strip().lower(), value.lower()
    if actual == value:
        return True
    return value.startswith("/") and "://" in actual and actual.endswith(value)


async def patch_and_verify(
    link: IsapiLink,
    path: str,
    edits: dict[str, str],
    *,
    fallback_path: str | None = None,
) -> RawDocument:
    """Read-modify-write ``path`` changing only ``edits`` (element path -> text).

    The original document text is kept, so unknown elements, ordering and namespace
    declarations survive. If the device refuses the full document as unsupported and a
    ``fallback_path`` exists, the same edit is applied there. The result is read back and
    compared.
    """
    target = path
    try:
        document = await _edit(link, target, edits)
    except Unsupported:
        if fallback_path is None:
            raise
        target = fallback_path
        document = await _edit(link, target, edits)

    await read_back(link, target, edits)
    return document


async def read_back(link: IsapiLink, path: str, edits: dict[str, str]) -> None:
    """Read the XML document at ``path`` again and check that it holds ``edits`` (element path -> text).

    An element the document no longer has is not checked. A value that did not stick raises
    :class:`VerifyMismatch`.
    """
    check = RawDocument((await link.call("GET", path)).text)
    for element, value in edits.items():
        # The document holds the text escaped (a door named "Gate &amp; garden")
        raw = check.get(element)
        actual = html.unescape(raw) if raw is not None else None
        if actual is not None and not reads_back_as(actual, value):
            shown = actual if element.lower() in SHOWN_ON_MISMATCH else None
            raise VerifyMismatch(
                f"{element} did not stick"
                if shown is None
                else f"{element} reads back as {shown!r} instead of {value!r}",
                200,
                "verify",
                element=element,
                actual=shown,
            )


async def patch_json_and_verify(
    link: IsapiLink,
    path: str,
    root: str,
    edits: dict[str, Any],
    *,
    skip_missing: bool = False,
    unread: dict[str, str] | None = None,
) -> None:
    """Read-modify-write a JSON resource ``{root: {...}}`` changing only ``edits``.

    A key is a member of the body, or a path to a nested one (``Backlight/brightness``). With
    ``skip_missing`` keys the document does not have are left out (alternative names of one
    value across firmware versions). ``unread`` are members of the body the device takes and never
    gives back (a password): they are sent, and not checked.
    """
    document = await link.read_json(path)
    body = document.get(root) if isinstance(document, dict) else None
    if not isinstance(body, dict):
        raise Unsupported(f"{path} has no {root}")
    if skip_missing:
        edits = {key: value for key, value in edits.items() if _member(body, key) is not None}
    if not edits and not unread:
        raise Unsupported(f"{path} has nothing to change")
    for key, value in edits.items():
        found = _member(body, key)
        if found is None:
            raise Unsupported(f"{path} has no {key}")
        holder, name = found
        holder[name] = _as_held(holder[name], value)
    body |= unread or {}
    await link.call("PUT", path, body=json.dumps(document), content_type="application/json")
    check = await link.read_json(path)
    actual = check.get(root, {}) if isinstance(check, dict) else {}
    for key, value in edits.items():
        found = _member(actual, key) if isinstance(actual, dict) else None
        kept = found[0][found[1]] if found is not None else None
        if _as_text(kept) != _as_text(value):
            raise VerifyMismatch(f"{key} reads back as {kept!r} instead of {value!r}", 200, "verify")


def _as_text(value: object) -> str:
    """Return a value of a JSON document as text, a flag as ``true`` or ``false`` however it is held."""
    if isinstance(value, bool) or (isinstance(value, str) and value.lower() in {"true", "false"}):
        return str(value).lower()
    return str(value)


def _as_held(held: object, value: object) -> object:
    """Return a flag or a number in the form the device holds it: some write them as text."""
    return _as_text(value) if isinstance(held, str) and isinstance(value, int) else value


def _member(body: dict[str, Any], key: str) -> tuple[dict[str, Any], str] | None:
    """Return the object that holds a member and its name, following ``/``; None when absent."""
    *parents, name = key.split("/")
    holder: Any = body
    for parent in parents:
        holder = holder.get(parent) if isinstance(holder, dict) else None
    return (holder, name) if isinstance(holder, dict) and name in holder else None


async def _edit(link: IsapiLink, path: str, edits: dict[str, str]) -> RawDocument:
    """Set the elements of the XML document at ``path`` and write it back.

    Raise ``Unsupported`` before writing when the document lacks one of them.
    """
    document = RawDocument((await link.call("GET", path)).text)
    for element, value in edits.items():
        if not document.set(element, value):
            raise Unsupported(f"{path} has no element {element}")
    await link.write_xml(path, document.text)
    return document


__all__ = ["SHOWN_ON_MISMATCH", "VerifyMismatch", "patch_and_verify", "patch_json_and_verify", "read_back"]
