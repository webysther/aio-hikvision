"""A device through Hikvision's cloud, for one out of reach of the network.

An account of the cloud has devices, and relays ISAPI requests to them, so the rest of the library
works on one as on HTTP. The way there is a strategy, a :class:`~aiohikvision.cloud.routes.CloudRoute`
the account is given; without one it takes the simplest for a person, the user and password of the
Hik-Connect app::

    async with aiohikvision.CloudAccount("me@example.com", "password") as account:
        for device in await account.devices():
            async with aiohikvision.connect_cloud(account, device) as hik:
                print(hik.model, hik.firmware)

- :class:`~aiohikvision.cloud.app.route.HikConnectApp`, the default: the cloud as the app uses it. It
  also opens doors, takes pictures, plays live video, talks and tells what happens
  (``account.at(device)``, ``account.messages()``). Hikvision does not document it: it may change any day;
- :class:`~aiohikvision.cloud.teams.HikConnectTeams`: the official API of Hik-Connect for Teams, with the
  keys of an account of that product. Documents only go through it;
- one of your own, for another way to the same devices.

**Neither was tried with a real account by this library**: both are tested against doubles of the cloud.

- ``account``: :class:`~aiohikvision.cloud.account.CloudAccount`, whom the cloud knows and its devices;
- ``link``: :class:`~aiohikvision.cloud.link.CloudLink`, the
  :class:`~aiohikvision.isapi.wire.link.IsapiLink` that sends its requests so;
- ``statuses``: what a refusal of the cloud means;
- ``app``: the cloud of the app.
"""

from __future__ import annotations

from aiohikvision._extras import require

require("cloud")
