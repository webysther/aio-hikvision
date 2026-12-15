"""ISAPI through Hikvision's cloud, for a device out of reach of the network: Hik-Connect for Teams.

The official API of that product relays ISAPI requests to the devices of an account, so the rest
of the library works on it as on HTTP::

    async with aiohikvision.CloudAccount(app_key, secret_key, CloudRegion.EUROPE) as account:
        for device in await account.devices():
            async with aiohikvision.connect_cloud(account, device) as hik:
                print(hik.model, hik.firmware)

It takes the keys of a Teams account, not the user and password of the Hik-Connect app, and relays
documents only: no event stream, no live video, no two-way audio. The cloud allows an account five
requests a second, which every device of it shares: a device takes several seconds to connect. Use
it when nothing closer reaches the device.

**It was written from what Hikvision documents and tested against a double of the cloud: nobody is
known to have used it with a real account.**

- ``account``: :class:`~aiohikvision.cloud.account.CloudAccount`, its token, its pace, its devices;
- ``link``: :class:`~aiohikvision.cloud.link.CloudLink`, the
  :class:`~aiohikvision.isapi.wire.link.IsapiLink` that sends its requests so;
- ``statuses``: what a refusal of the cloud means.
"""

from __future__ import annotations

from aiohikvision._extras import require

require("cloud")
