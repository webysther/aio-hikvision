"""Stand-ins for the libraries aiohikvision replaces: change the import, keep the code.

Each has the names, the arguments, the answers and the errors of the original, and does its work with
aiohikvision. The docstring of each module says where it differs:

- ``aiohikvision.shim.pyhik`` for pyHik: ``from aiohikvision.shim.pyhik.hikvision import HikCamera``;
- ``aiohikvision.shim.hikvision`` for hikvision: ``from aiohikvision.shim.hikvision.api import
  CreateDevice``;
- ``aiohikvision.shim.hikaxpro`` for hikaxpro: ``from aiohikvision.shim.hikaxpro import HikAxPro``;
- ``aiohikvision.shim.hikconnect`` for hikconnect: ``from aiohikvision.shim.hikconnect.api import
  HikConnect``.

A stand-in is a first step: new code uses aiohikvision itself.
"""

from __future__ import annotations

from aiohikvision._extras import require

require("shim")
