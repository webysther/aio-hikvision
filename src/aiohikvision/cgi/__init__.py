"""Hikvision's CGI, the HTTP API of its cameras of before ISAPI: the same documents, without ``/ISAPI``.

There is no ``cgi-bin`` in it: ``/System/deviceInfo`` is what ``/ISAPI/System/deviceInfo`` is on a
later device. It came from the API the Physical Security Interoperability Alliance wrote for
cameras, whose paths start with ``/PSIA`` (not read here), and ISAPI came from it.

Nothing turns it on: a link that finds no ISAPI on a device, and finds CGI, speaks CGI from then on
(``hik.device.link.cgi``), so the rest of the library works on it for what ``paths`` maps. Use it
only for a device whose last firmware has no ISAPI: Hikvision no longer makes devices with it.

- ``paths``: the ISAPI paths that CGI has, and their name there (pure).
"""

from __future__ import annotations

from aiohikvision._extras import require

require("cgi")
