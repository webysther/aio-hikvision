"""Hikvision's CGI, the HTTP API of its cameras of before ISAPI: the same documents, without ``/ISAPI``.

There is no ``cgi-bin`` in it: ``/System/deviceInfo`` is what ``/ISAPI/System/deviceInfo`` is on a
later device. It came from the API the Physical Security Interoperability Alliance wrote for
cameras, whose paths start with ``/PSIA`` (not read here), and ISAPI came from it.

Nothing turns it on: a link that finds no ISAPI on a device, and finds CGI, speaks CGI from then on
(``hik.device.link.cgi``), and the services of the library work on it for all that CGI has. Use it
only for a device whose last firmware has no ISAPI: Hikvision no longer makes devices with it.

- ``paths``: the ISAPI paths that CGI has, and their name there (pure).
- ``documents``: the elements CGI spells differently, in the documents both have (pure).
- ``resources``: what CGI keeps in another place or in documents of its own: the disks, the log,
  the schedules, the date over the picture… (pure).
"""

from __future__ import annotations

from aiohikvision._extras import require

require("cgi")
