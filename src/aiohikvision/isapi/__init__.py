"""ISAPI, the HTTP API of Hikvision devices: how to talk to a device, and what it can do.

- ``aiohikvision.isapi.wire``: the connection. Digest authentication that respects the
  device's login lockout, TLS, the XML and JSON documents, the faults a device reports, the
  alert stream of events, and the scrubbing of credentials from logs.

What a device is and does is read and written by ``aiohikvision.services`` (level 2), with the
pure ``aiohikvision.parsers`` and the models of ``aiohikvision.models``.
"""

from aiohikvision._extras import require

require("isapi")
