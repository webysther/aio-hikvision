# Copyright (c) Tomas Bedrich and the hikconnect contributors, MIT License
"""Hikvision's cloud as the Hik-Connect app uses it, by the user and password of a person.

Hikvision does not document it. What is known comes from
`hikconnect <https://github.com/tomasbedrich/hikconnect>`_, by Tomas Bedrich and its contributors, up
to the last of its commits under the MIT license (460a719, its release 3.5.2): this package is adapted
from it.

- ``route``: :class:`~aiohikvision.cloud.app.route.HikConnectApp`, the login and the requests;
- ``login``: what the login sends, and what its answers mean (pure);
- ``device``: :class:`~aiohikvision.cloud.app.device.AppDevice`, what the cloud does with a device;
- ``areas``: the alarm areas of a recorder;
- ``pictures``: the pictures a device encrypted, read (pure);
- ``live``: live video. ``messages``, ``envelope`` (its encryption), ``demux`` and ``cipher`` (the one of
  the device) are its bytes, without I/O;
- ``talk``: the two-way audio;
- ``push`` and ``push_frames``: what happens on the devices, as it does.
"""
