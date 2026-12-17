# Copyright (c) 2026 yannik2480, MIT License
"""Remove secrets and identifying values from text before it is logged or exported."""

from __future__ import annotations

import logging
import re
from collections.abc import Iterable, Iterator
from typing import Final

MASK = "**REDACTED**"

MIN_SECRET_LENGTH: Final = 3
"""The shortest literal secret masked. A shorter one says nothing of a home (a device that gives its MAC
address as ``0``), and masking it would mask each of its characters all over a document: the date of a
firmware among them."""
_NOTHING: Final = re.compile(r"[0:.-]*")
"""A value made of zeros and separators only (``00:00:00:00:00:00``, ``0.0.0.0``): no device's own."""

_MARKUP_NAME: Final = r"[A-Za-z_][\w.:-]*"
_QUOTED: Final = r"(?:\"[^\"]*\"|'[^']*')"
_XML_TAG: Final = re.compile(
    rf"</?(?P<name>{_MARKUP_NAME})(?P<attributes>(?:\s+{_MARKUP_NAME}\s*=\s*{_QUOTED})*)\s*/?>"
)
"""An opening or closing XML tag whose attributes are all quoted: anything else is no tag, and no name in
it is spared."""
_XML_ATTRIBUTE: Final = re.compile(rf"(?P<name>{_MARKUP_NAME})\s*=\s*{_QUOTED}")
_JSON_KEY: Final = re.compile(rf'"(?P<name>{_MARKUP_NAME})"\s*:')

# Element / key names whose values never leave the integration unmasked.
SENSITIVE_NAMES: frozenset[str] = frozenset(
    {
        "password",
        "username",
        "user",
        "serialnumber",
        "subserialnumber",
        "hddserialnumber",
        "macaddress",
        "verificationcode",
        "encryptkey",
        "secretkey",
        "deviceid",
        "uuid",
        "token",
        "sessionid",
        "accesstoken",
        "refreshtoken",
        "ipv6address",
        "challenge",
        "salt",
        "encryptpwd",
        "devicesserial",
        "deviceserial",
        "fullserial",
        "wanip",
        "netip",
        "casip",
        "rfsessionid",
        "refreshsessionid",
        "moduleoperatecode",
    }
)

# Compound names (ftpPassword, wpaKey, smtpPwd, ...) carry secrets as well.
_SENSITIVE_PART = re.compile(r"passw|passwd|pwd|passphrase|secret|psk|credential", re.IGNORECASE)
_SENSITIVE_SUFFIX = ("key", "token", "sessionid", "username")


def is_sensitive_name(name: str) -> bool:
    """True for element or key names whose value must never leave unmasked."""
    lowered = name.lower()
    return (
        lowered in SENSITIVE_NAMES
        or _SENSITIVE_PART.search(lowered) is not None
        or lowered.endswith(_SENSITIVE_SUFFIX)
    )


_URL_USERINFO = re.compile(r"(?P<scheme>[a-zA-Z][a-zA-Z0-9+.-]*://)[^/@\s\"'<>]+@")
_XML_ELEMENT = re.compile(r"<(?P<tag>[A-Za-z_][\w.-]*)(?P<attrs>[^<>]*?)>(?P<val>[^<]+)</(?P=tag)>")
_JSON_PAIR = re.compile(r'"(?P<key>[A-Za-z_][\w-]*)"\s*:\s*"(?P<val>[^"]*)"')
_REALM_SERIAL = re.compile(r'(realm="[^"(]*\()[^)"]*(\))')
_MAC = re.compile(r"\b[0-9a-fA-F]{2}(?:[:-][0-9a-fA-F]{2}){5}\b")


def identifying(secret: str) -> bool:
    """Return whether a literal secret may say whose it is: long enough, and not zeros alone."""
    return len(secret) >= MIN_SECRET_LENGTH and _NOTHING.fullmatch(secret) is None


def _markup_names(text: str) -> list[tuple[int, int]]:
    """Return where the names of the markup stand: XML tag and attribute names, JSON object keys."""
    names = []
    for tag in _XML_TAG.finditer(text):
        names.append(tag.span("name"))
        offset = tag.start("attributes")
        names.extend(
            (offset + attribute.start("name"), offset + attribute.end("name"))
            for attribute in _XML_ATTRIBUTE.finditer(tag["attributes"])
        )
    names.extend(key.span("name") for key in _JSON_KEY.finditer(text))
    return names


def _occurrences(text: str, secret: str) -> Iterator[tuple[int, int]]:
    """Yield the span of every occurrence of ``secret`` in ``text``, overlapping ones included."""
    start = text.find(secret)
    while start >= 0:
        yield start, start + len(secret)
        start = text.find(secret, start + 1)


def _mask_literals(text: str, secrets: Iterable[str], *, keep_markup_names: bool) -> str:
    """Return ``text`` with every occurrence of each literal secret masked, if asked not in a markup name.

    A secret is masked as a substring, as continuous integration services mask their logs: one glued to
    other characters (a serial in ``E12345678_20261217.jpg``, a token in a URL) is masked too, where
    masking whole words only would let it through. Inside the name of an XML tag or attribute, or of a
    JSON key, it is masked only when it is the whole name: an account called ``operator`` once masked part
    of the element ``<operatorKeypadPassword>``, and such a name is the device's, never the person's. Only
    a document kept to be read again (a device report) needs its names whole; a log line does not, and
    there a secret is masked wherever it appears. The spans are all found in the text as it came, then
    masked at once, so no secret matches inside the mask.
    """
    names = _markup_names(text) if keep_markup_names else []
    whole_names = set(names)
    masked: list[tuple[int, int]] = []
    for secret in set(filter(identifying, secrets)):
        masked.extend(
            span
            for span in _occurrences(text, secret)
            if span in whole_names or not any(start <= span[0] and span[1] <= end for start, end in names)
        )
    pieces = []
    position = 0
    for start, end in sorted(masked):
        if start >= position:
            pieces += [text[position:start], MASK]
        position = max(position, end)
    pieces.append(text[position:])
    return "".join(pieces)


def scrub_text(text: str, secrets: Iterable[str] = (), *, keep_markup_names: bool = False) -> str:
    """Return ``text`` with credentials, serials and identifiers masked.

    Each literal secret that may identify somebody (:func:`identifying`) is masked wherever it appears;
    with ``keep_markup_names``, for a document that must stay whole, not inside a markup name it is
    only part of (:func:`_mask_literals`).
    """
    text = _mask_literals(text, secrets, keep_markup_names=keep_markup_names)
    text = _URL_USERINFO.sub(lambda m: f"{m['scheme']}{MASK}@", text)
    text = _XML_ELEMENT.sub(_mask_xml, text)
    text = _JSON_PAIR.sub(_mask_json, text)
    text = _REALM_SERIAL.sub(rf"\g<1>{MASK}\g<2>", text)
    return _MAC.sub(MASK, text)


def _mask_xml(match: re.Match[str]) -> str:
    """Mask the text of an element whose name is sensitive, keeping its tag and attributes."""
    if is_sensitive_name(match["tag"]):
        return f"<{match['tag']}{match['attrs']}>{MASK}</{match['tag']}>"
    return match[0]


def _mask_json(match: re.Match[str]) -> str:
    """Mask the string value of a sensitive key; an empty one stays, as it says nothing."""
    if is_sensitive_name(match["key"]) and match["val"]:
        return f'"{match["key"]}": "{MASK}"'
    return match[0]


def scrub_url(url: str) -> str:
    """Mask only the userinfo part of a URL."""
    return _URL_USERINFO.sub(lambda m: f"{m['scheme']}{MASK}@", url)


class ScrubbingFilter(logging.Filter):
    """Logging filter that masks secrets in every record of the integration's loggers."""

    def __init__(self) -> None:
        """Start with no literal secret: :meth:`remember` adds them as links are made."""
        super().__init__()
        self._secrets: set[str] = set()

    def remember(self, *secrets: str) -> None:
        """Register literal secrets (passwords, usernames) to be masked."""
        self._secrets.update(filter(identifying, secrets))

    def forget(self, *secrets: str) -> None:
        """Stop masking the given literals (after an entry was removed)."""
        self._secrets.difference_update(secrets)

    def filter(self, record: logging.LogRecord) -> bool:
        """Mask the record's message and exception in place; always keep the record.

        The message is formatted once and its arguments dropped, so nothing unmasked is formatted
        later. A traceback whose exception text held a secret is dropped too.
        """
        try:
            message = record.getMessage()
        except Exception:  # noqa: BLE001 - never break logging
            return True
        cleaned = scrub_text(message, self._secrets)
        if record.exc_info and record.exc_info[1] is not None:
            exc = record.exc_info[1]
            cleaned_exc = scrub_text(str(exc), self._secrets)
            if cleaned_exc != str(exc):
                # Drop the traceback when it would leak; keep the masked text.
                cleaned = f"{cleaned} ({type(exc).__name__}: {cleaned_exc})"
                record.exc_info = None
                record.exc_text = None
        record.msg = cleaned
        record.args = None
        return True


LOG_SCRUBBER = ScrubbingFilter()


def scrubbed_logger(name: str) -> logging.Logger:
    """Return a module logger that masks secrets.

    Logger filters do not apply to records of child loggers, so every module of the
    integration obtains its logger through this function.
    """
    logger = logging.getLogger(name)
    if LOG_SCRUBBER not in logger.filters:
        logger.addFilter(LOG_SCRUBBER)
    return logger
