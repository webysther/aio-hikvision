"""Stand-ins for the libraries aiohikvision replaces: change the import, keep the code.

Each has the names, the arguments and the answers of the original, for what the Home Assistant
integrations use of it, and does its work with aiohikvision:

- ``aiohikvision.shim.pyhik`` for pyHik: ``from aiohikvision.shim.pyhik.hikvision import HikCamera``;
- ``aiohikvision.shim.hikvision`` for hikvision: ``from aiohikvision.shim.hikvision.api import
  CreateDevice``;
- ``aiohikvision.shim.hikaxpro`` for hikaxpro: ``from aiohikvision.shim.hikaxpro import HikAxPro``;
- ``aiohikvision.shim.hikconnect`` for hikconnect: ``from aiohikvision.shim.hikconnect.api import
  HikConnect``.

A method of pyHik or hikconnect left out raises an ``AttributeError`` that names what does it in
aiohikvision. A stand-in is a first step: new code uses aiohikvision itself.
"""

from __future__ import annotations

from aiohikvision._extras import require

require("shim")
