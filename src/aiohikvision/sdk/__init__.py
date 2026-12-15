"""ISAPI through port 8000, the port of Hikvision's SDK, in Python: no file of the SDK.

For a device whose web server is off or out of reach, while its port 8000 answers. The same
ISAPI requests travel inside the commands of that port, so the rest of the library works on it as
on HTTP: ``aiohikvision.connect(host, username, password, sdk=True)``. The pictures take the port's
own command. Use it for a device that does not serve ISAPI over HTTP, or for what only this port
does: Hikvision recommends its API, not its SDK, for new projects.

- ``frames``: the bytes of the protocol, without I/O;
- ``session``: the login, a command and its answer, the logout;
- ``link``: :class:`~aiohikvision.sdk.link.SdkLink`, the
  :class:`~aiohikvision.isapi.wire.link.IsapiLink` that sends its requests so;
- ``intercom``, ``calls``, ``voice``, ``alarms``: what only this port does, each with its bytes in a
  module of its own (``alarm_frames``…); ``statuses`` says what a refusal means;
- ``feed``: the alarms as the events of ``hik.events``.

How it was written: the traffic between Hikvision's SDK and a stand-in for a device was read on
our own machine, and tests were written until this code sent the same bytes; then the answers of a
real door station were compared with those it gives over HTTP. The login and the header of the
commands started from the protocol notes of hikvision-rs
(https://github.com/pccr10001/hikvision-rs, MIT). No Python library speaks this protocol without
the files of the SDK.
"""

from __future__ import annotations

from aiohikvision._extras import require

require("sdk")
