# Migrating from hikvision to aiohikvision

For maintainers of Home Assistant's `hikvisioncam` integration and other
consumers of [hikvision](https://github.com/fbradyirl/hikvision), the small
library that reads and switches a camera's motion detection. This guide maps
its whole public API to aiohikvision 0.2.11, for both releases in use: 0.4,
which Home Assistant core pins (`hikvision==0.4`), and 2.0.4, the latest on
PyPI. hikvision is MIT-licensed.

hikvision is synchronous: an integration runs it in an executor. aiohikvision is
asynchronous. Start with level 3, `aiohikvision.connect()`, which returns
`Hikvision`: its identity and cameras are read once, and each camera switches
its own detections. `hik.device` is level 2 and is only useful where level 3
deliberately exposes no verb.

Install the HTTP API first:

```sh
pip install "aiohikvision[isapi]"
```

For a Home Assistant integration, pass Home Assistant's aiohttp session as
`session=`, and change the manifest's `"loggers": ["hikvision"]` to
`["aiohikvision"]`.

## What changes

| hikvision | aiohikvision 0.2.11 |
|---|---|
| `hikvision.api.CreateDevice(host, port, username, password, is_https)` run in an executor | `async with aiohikvision.connect(host, username, password, session=, port=, https=, ssl_context=, trusted=) as hik`, or `hik = await aiohikvision.connect(...)` then `await hik.close()`. A missing port is 80, or 443 with `https=True`. |
| `CreateDevice(sensitivity_level=)` (2.0) | No argument. The motion sensitivity is a setting of its own, left as the device has it: see [the motion XML](#the-motion-xml). |
| `CreateDevice(digest_auth=)` (2.0) | No argument. The link takes the strongest scheme the device offers: digest (SHA-256 before MD5), Basic only when nothing else is offered and only over HTTPS. See [authentication](#authentication-and-https). |
| `CreateDevice(strict_isapi=)` (2.0) | No argument. After 0.2.11 the link finds the older paths by itself when `/ISAPI/System/deviceInfo` is missing and `/System/deviceInfo` answers (`hik.device.link.legacy_paths`); in 0.2.11 every path is under `/ISAPI`. |
| The probe in `CreateDevice` (`get_version()` and `is_motion_detection_enabled()`) | `connect()` reads, with GET only, the identity, the capabilities, the cameras and their streams, the event sources and the ports. A device that is down or refuses the account raises there. `await hik.check()` asks again later. |
| `get_version()` | `hik.firmware`, a `Firmware`: `parts` (`(5, 5, 0)`), `build` and `str(hik.firmware)`, the version and release date as the device wrote them (`V5.5.0 build 170725`). |
| `get_about(element)` | An attribute of `hik` or of `hik.device.identity`: see [device information](#device-information-get_about). |
| `get_about()` without an element (the whole XML) | `await hik.device.link.read_text("/ISAPI/System/deviceInfo")`. This is level 1, not the normal migration target. |
| `is_motion_detection_enabled()` | `(await camera.detections()).get(Detection.MOTION)`: True, False, or None when the camera has no motion detection. |
| `enable_motion_detection()` and `disable_motion_detection()` | `await camera.switch(Detection.MOTION, on=True)` and `on=False`. |
| `put_motion_detection_xml(xml)` | No equivalent: aiohikvision builds the document from the one the device has. See [the motion XML](#the-motion-xml). |
| `xml_motion_detection_on` and `xml_motion_detection_off` | No cached documents: each switch reads the device's document, changes `enabled`, writes it back and reads it again. |
| Channel 1 only | `hik.camera` is the first camera; `hik.cameras` has one per channel of a recorder. |
| `HikvisionError`, `MissingParamError`, `None` and `False` returns | `aiohikvision.HikvisionError` and its typed faults. See [errors](#errors). |
| `enable_logging()`, called by `CreateDevice` | Nothing: aiohikvision configures no logging. Its loggers are under `aiohikvision`. |
| `build_url_base()`, `remove_namespace()`, `tree_no_ns_from_string()`, `log_response_errors()` | Internal to the link and its XML reader, which ignores namespaces. No consumer needs them. |

## 0.4 and 2.0.4

Home Assistant core pins 0.4 (the tag `0.4` of the repository, of 2015-06-02).
The two releases differ in what they ask of the device, not only in their
arguments:

| | 0.4 | 2.0.4 |
|---|---|---|
| `CreateDevice` arguments | `host, port, username, password, is_https` | adds `sensitivity_level`, `digest_auth`, `strict_isapi` |
| `is_https` default | True | False |
| Authentication | Basic, always | Digest by default; Basic with `digest_auth=False`, with a warning over plain HTTP |
| Certificate check | Never (`verify=False` on every request) | Always (the `requests` default); no argument turns it off |
| Paths | `/System/deviceInfo` and `/MotionDetection/1/`, without `/ISAPI` | `/ISAPI/System/deviceInfo` and `/ISAPI/System/Video/Inputs/channels/1/motionDetection`; the 0.4 paths with `strict_isapi=False` |
| `is_motion_detection_enabled()` on a failure | `None` | `False` |
| A sensitivity of 0 | Kept | Replaced by `sensitivity_level` (1 by default) in the documents `enable_` and `disable_` send, so switching also raises it |
| `get_about(element)` | Looks for the element among the children of the root | Looks for it at any depth |
| `put_motion_detection_xml()` | Sends the document as it is | Adds `Content-Type`, `Content-Length` and `Host` headers |
| Network errors outside `CreateDevice` | Raised from `requests` | Raised from `requests` |

Neither sets a timeout, so a request to a device that does not answer waits
for ever. aiohikvision's link gives up after 10 seconds to connect and 15 to
read (20 to write), and raises `Unreachable`.

`hikvisioncam` calls `CreateDevice(host, port=, username=, password=,
is_https=False)`. With 0.4, that sends the password with Basic over plain
HTTP, readable on the network, to the paths without `/ISAPI`. aiohikvision
does neither.

## Authentication and HTTPS

aiohikvision asks the device which schemes it offers and uses digest whenever
it is offered, SHA-256 first. It uses Basic only when the device offers nothing
else, and only over HTTPS. A device that offers only Basic over plain HTTP
is logged in, from the release after 0.2.11, as its own web page logs in (a hashed answer to a challenge, then
a session cookie) when it can be, and otherwise raises `InsecureAuth` and is
sent no password: Basic would send it readable to anyone on the path. A link
that has used digest never falls back to anything else either.

A camera that raises `InsecureAuth` has three ways out:

- Set its web authentication to digest (or "digest/basic") in its own web
  page, under the security settings. Recent firmware has digest by default.
- Connect over HTTPS: `connect(..., https=True)`. A camera has a certificate of
  its own, which no authority signed. Give `ssl_context=` a context that trusts
  it, or, in Home Assistant, `session=async_get_clientsession(hass,
  verify_ssl=False)` for a user who chose not to check it. An untrusted
  certificate raises `TlsUntrusted`.
- After 0.2.11, `connect(..., allow_basic_over_http=True)`: Basic is sent over
  plain HTTP, as hikvision 0.4 does, and a warning says once per connection that
  the password travels readable. Keep it for a camera whose firmware has no
  digest; it is off by default.

`trusted=True` says the credentials are stored ones that already worked
(a config entry being reloaded), not a new login: the link then tells a passing
refusal from a wrong password. Leave it False when a user has just typed them.

Do not retry a login in a loop: failed logins count toward the device's
lockout. aiohikvision fetches the device's challenge first and stops before a
wrong password uses up its allowance; `BadCredentials.retries_left` says how
many tries the device still allows, when it says.

## Errors

hikvision raises `MissingParamError` when the host is empty and wraps a
`requests` `ConnectionError` in `HikvisionError` while `CreateDevice` probes.
After that, every method logs an HTTP failure and returns `None` or `False`;
the switches return nothing, so a refused write goes unnoticed. Other `requests`
errors (a timeout, a TLS failure) are raised as they are.

aiohikvision raises a typed fault instead, and every error it raises derives
from `aiohikvision.HikvisionError`. The name is the same as hikvision's, but
the class is not: import one or the other, not both under that name.

| hikvision | aiohikvision 0.2.11 |
|---|---|
| `MissingParamError` (no host) | Nothing of its own: require the host in the configuration schema, as `hikvisioncam`'s does. |
| `HikvisionError` wrapping a connection error | `Unreachable`; its subclasses `NameNotResolved` and `TlsUntrusted`. |
| A 401 logged, `None` or `False` returned | `BadCredentials` (with `retries_left`) or `LockedOut` (with `retry_after`). |
| A 403 logged | `Forbidden`: the account lacks a privilege. |
| A 404 logged | `Unsupported`; `camera.switch()` raises it when the camera has no motion detection. |
| Another status logged | `DeviceRejected`, with the HTTP `status` and the device's `sub_status`. |
| A write the device answers with 200 but does not keep | `VerifyMismatch`, a `DeviceRejected`: the switch reads the document back. |
| A page that is not the device's API | `NotIsapi`. |
| Basic over plain HTTP, with a warning (2.0) or silently (0.4) | After 0.2.11, the web session login when the camera has one; else `InsecureAuth`, and no password sent, unless `allow_basic_over_http=True`. |

In Home Assistant, `BadCredentials`, `LockedOut`, `InsecureAuth` and `NotIsapi`
need the user; `Unreachable` is worth trying again (`PlatformNotReady`,
`ConfigEntryNotReady`). Each fault has a `translation_key` for translated
messages.

## Device information: `get_about()`

`get_about(element)` returns the text of one element of the device information.
`connect()` reads that document once; its elements are attributes:

| `get_about(...)` | aiohikvision 0.2.11 |
|---|---|
| `firmwareVersion` (`get_version()`) | `hik.firmware`: `str()` gives it with its release date, `parts` its numbers. |
| `firmwareReleasedDate` | `hik.firmware.build`, the build date as a number. |
| `deviceName` | `hik.name`; it falls back to the model when the device gives no name. |
| `model` | `hik.model`. |
| `serialNumber` | `hik.serial`. `hik.id` is the stable form for unique IDs: the serial (or the MAC) without separators, in lower case. |
| `macAddress` | `hik.device.identity.mac`. |
| `deviceType` | `hik.kind` (`Kind.CAMERA`, `RECORDER`, `DOOR_STATION` or `OTHER`); the raw value is `hik.device.identity.device_type`. |
| `hardwareVersion` | `hik.device.identity.hardware`. |
| `deviceID` | `hik.device.identity.device_id`, kept as the device writes it. |
| `subDeviceType`, `electroLockNum`, `alarmOutNum` | `hik.device.identity.sub_type`, `locks` and `outputs`. |
| Any other element (`encoderVersion`, `bootVersion`, `deviceLocation`…) | Level 1: `(await hik.device.link.read_xml("/ISAPI/System/deviceInfo")).text("encoderVersion")`. **Not in 0.2.11** as an attribute. |

`hik.device.identity` is read at connection and does not change; `await
hik.device.system.identity()` reads it again.

## The motion XML

hikvision reads the motion detection document, keeps two copies of it (one with
`enabled` true, one false) and sends one back when told to switch. Those copies
are as old as the last `is_motion_detection_enabled()`: a change made in the
camera's web page in between is undone by the next switch. Before any read
succeeded there is no copy, and 0.4 sends an empty body while 2.0.4 raises
`TypeError`.

`camera.switch(Detection.MOTION, on=)` reads the document when it is called,
changes only `enabled`, keeps everything else as the device wrote it (its
namespace, the area, the sensitivity), writes it and reads it back. A camera
that draws its area as a polygon keeps its polygon.

`put_motion_detection_xml(xml)` has no equivalent at level 3 or 2: sending a
whole document built elsewhere is what the switch replaces. At level 2:

```python
from aiohikvision import Detection


async def motion(hik, channel: int = 1) -> bool | None:
    state = await hik.device.detections.read(Detection.MOTION, channel)
    if state is None:
        return None
    await hik.device.detections.switch(Detection.MOTION, channel, on=not state.enabled)
    return not state.enabled
```

`read()` returns a `DetectionState` (`enabled`, and `target_filter`, the
targets a camera that tells people from vehicles keeps) from the motion
document alone, where `camera.detections()` reads every detection the camera
has. A recorder's
camera is switched through the recorder when its channel has no motion
detection of its own.

2.0's `sensitivity_level` raises a sensitivity of 0 whenever motion detection
is switched. aiohikvision never changes the sensitivity on its own. To set it,
the `Settings` service reads the range the camera offers and checks the value
against it:

```python
from aiohikvision import Settings


async def set_sensitivity(hik, level: int, channel: int = 1) -> None:
    settings = Settings(hik.device.link)
    offered = await settings.offered({"motion": (str(channel),)})
    sensitivity = next((s for s in offered if s.key == "motion_sensitivity"), None)
    if sensitivity is not None:
        await settings.write(sensitivity, level)
```

A camera whose capabilities give no range for `sensitivityLevel` offers no
`motion_sensitivity`. For one, `aiohikvision.patch_and_verify(hik.device.link,
"/ISAPI/System/Video/inputs/channels/1/motionDetection",
{"MotionDetectionLayout/sensitivityLevel": "1"})` changes that element alone
and reads it back. That is level 1: keep it for this case.

## Before and after

### The hikvision README

**Before — hikvision README.** Abridged from the
[hikvision 2.0.4 README](https://github.com/fbradyirl/hikvision/blob/be8f72b/README.md),
with a documentation address and placeholders for the account. The constructor
connects and probes; each call blocks.

```python
import hikvision.api

hik_camera = hikvision.api.CreateDevice("192.0.2.10", username="<username>", password="<password>")
hik_camera.enable_motion_detection()
hik_camera.disable_motion_detection()
hik_camera.is_motion_detection_enabled()
```

**After — aiohikvision.** The context manager closes the session it opened.

```python
import aiohikvision
from aiohikvision import Detection


async def main() -> None:
    async with aiohikvision.connect("192.0.2.10", "<username>", "<password>") as hik:
        camera = hik.camera
        if camera is None:
            return
        await camera.switch(Detection.MOTION, on=True)
        await camera.switch(Detection.MOTION, on=False)
        print((await camera.detections()).get(Detection.MOTION))
```

### A `hikvisioncam`-like switch

**Before — Home Assistant core.** Abridged from
`homeassistant/components/hikvisioncam/switch.py` (Apache-2.0): the YAML
platform creates the device in `setup_platform`, which Home Assistant runs in
an executor, and the entity polls it.

```python
def setup_platform(hass, config, add_entities, discovery_info=None):
    try:
        hikvision_cam = hikvision.api.CreateDevice(
            host, port=port, username=username, password=password, is_https=False
        )
    except MissingParamError as param_err:
        _LOGGING.error("Missing required param: %s", param_err)
        return
    except HikvisionError as conn_err:
        _LOGGING.error("Unable to connect: %s", conn_err)
        return
    add_entities([HikvisionMotionSwitch(name, hikvision_cam)])


class HikvisionMotionSwitch(SwitchEntity):
    def turn_on(self, **kwargs):
        self._hikvision_cam.enable_motion_detection()

    def turn_off(self, **kwargs):
        self._hikvision_cam.disable_motion_detection()

    def update(self):
        self._attr_is_on = self._hikvision_cam.is_motion_detection_enabled()
```

**After — aiohikvision.** The platform is asynchronous and shares Home
Assistant's session. A device that does not answer yet is tried again
(`PlatformNotReady`); one that refuses the account is not. A refused switch is
an error the user sees, and the entity is unavailable while the camera does not
answer. The configuration schema stays as it is.

```python
import logging
from typing import Any

import aiohikvision
from aiohikvision import (
    BadCredentials,
    Camera,
    Detection,
    HikvisionError,
    InsecureAuth,
    LockedOut,
    NotIsapi,
)

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PASSWORD, CONF_PORT, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, PlatformNotReady
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.typing import ConfigType, DiscoveryInfoType

_LOGGER = logging.getLogger(__name__)


async def async_setup_platform(
    hass: HomeAssistant,
    config: ConfigType,
    async_add_entities: AddEntitiesCallback,
    discovery_info: DiscoveryInfoType | None = None,
) -> None:
    """Set up the motion detection switch of a Hikvision camera."""
    try:
        hik = await aiohikvision.connect(
            config[CONF_HOST],
            config[CONF_USERNAME],
            config[CONF_PASSWORD],
            session=async_get_clientsession(hass),
            port=config.get(CONF_PORT),
        )
    except (BadCredentials, LockedOut, InsecureAuth, NotIsapi) as err:
        _LOGGER.error("Cannot use %s: %s", config[CONF_HOST], err)
        return
    except HikvisionError as err:
        raise PlatformNotReady(str(err)) from err
    if hik.camera is None:
        _LOGGER.error("%s has no camera", config[CONF_HOST])
        return
    switch = HikvisionMotionSwitch(config[CONF_NAME], hik.id, hik.camera)
    async_add_entities([switch], update_before_add=True)


class HikvisionMotionSwitch(SwitchEntity):
    """Switch a camera's motion detection on and off."""

    def __init__(self, name: str, device_id: str, camera: Camera) -> None:
        """Switch the motion detection of this camera."""
        self._attr_name = name
        self._attr_unique_id = f"{device_id}_motion_{camera.channel}"
        self._camera = camera

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Turn motion detection on."""
        await self._switch(on=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Turn motion detection off."""
        await self._switch(on=False)

    async def _switch(self, *, on: bool) -> None:
        try:
            await self._camera.switch(Detection.MOTION, on=on)
        except HikvisionError as err:
            raise HomeAssistantError(f"Motion detection was not switched: {err}") from err
        self._attr_is_on = on
        self.async_write_ha_state()

    async def async_update(self) -> None:
        """Read whether motion detection is on."""
        try:
            detections = await self._camera.detections()
        except HikvisionError:
            self._attr_available = False
            return
        self._attr_available = True
        self._attr_is_on = detections.get(Detection.MOTION)
```

`hik.id` gives the entity a unique ID, which `hikvisioncam` lacks; an existing
installation keeps working without one, since its entities have none to
change. `camera.detections()` reads each detection the camera has; a detection
it lacks is remembered and not asked again. To poll motion alone, read
`hik.device.detections.read(Detection.MOTION, camera.channel)` as above.

With Home Assistant's session, `hik.close()` has nothing of this switch to
close: the session stays Home Assistant's.

## Level 2 and what is not in 0.2.11

`hik.device` has the full `Identity`, `Capabilities`, resolved behaviours and
services: `hik.device.detections` (`states()`, `read()` and `switch()` by
channel) is the level-2 side of the camera's verbs. Do not construct a second
link to the same device: failed logins count together toward its lockout.

Moving to aiohikvision also brings what hikvision never had: snapshots, RTSP
addresses and live video (`camera.snapshot()`, `stream_url()`, `live()`), the
event stream (`hik.events`), the other detections (`Detection`), inputs and
outputs, storage and a diagnostics report (`hik.report()`).

The following hikvision behaviours have no equivalent in 0.2.11:

- The paths without `/ISAPI` (`/System/deviceInfo`, `/MotionDetection/1/`)
  that 0.4 always uses and 2.0.4 uses with `strict_isapi=False`: in 0.2.11 a
  camera that serves only those raises `Unsupported`. After 0.2.11 the link
  finds them by itself, and such a camera has its name, model, serial and
  firmware and its motion detection switch, nothing else.
- Sending a motion detection document built by the caller
  (`put_motion_detection_xml()`).
- Raising a sensitivity of 0 as a side effect of switching (2.0's
  `sensitivity_level`). Set the sensitivity explicitly with `Settings`.
- `deviceInfo` elements other than those of `Identity` as attributes.
- Basic authentication over plain HTTP without asking: after 0.2.11 it takes
  `allow_basic_over_http=True`.

These are **Not in 0.2.11**, rather than compatibility shims. Keep any
required consumer-specific behaviour local and do not rebuild hikvision's XML
layer on top of `hik.device.link`.

<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->

## Reference: every feature, before and after

The rows come from tests that run the project's own client and aiohikvision against the same fake
device, and compare what they read and write.
They describe the library in the same commit as this page: what the
[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.

### Connection

| Feature | Before | After |
|---|---|---|
| Digest authentication | `CreateDevice(host, port, user, password)` (digest is its default) | `aiohikvision.connect(host, user, password, port=port)` |
| Basic authentication | `CreateDevice(..., digest_auth=False)`; 0.4 knows only Basic | `connect(..., allow_basic_over_http=True)` |
| HTTPS with the device's own certificate | `CreateDevice(..., is_https=True)`, the certificate trusted through requests' `REQUESTS_CA_BUNDLE` (hikvision has no option for it) | `connect(..., https=True, ssl_context=context)`, the context trusting that certificate |
| The paths of before ISAPI (`/System/deviceInfo`, `/MotionDetection/1/`) | `CreateDevice(..., strict_isapi=False)`, or 0.4 | `aiohikvision.connect(...)` as for any camera, then `hik.camera.detections()` and `hik.camera.switch(Detection.MOTION, on=...)` |

### The device

| Feature | Before | After |
|---|---|---|
| Name, model, serial, firmware | `device.get_about("deviceName")`, `"model"`, `"serialNumber"`, `get_version()` | `hik.name`, `hik.model`, `hik.serial`, `hik.firmware` |

### Detections

| Feature | Before | After |
|---|---|---|
| Motion detection on and off | `device.is_motion_detection_enabled()`, `enable_motion_detection()`, `disable_motion_detection()` (the first read keeps the documents of both) | `(await hik.camera.detections())[Detection.MOTION]`, `await hik.camera.switch(Detection.MOTION, on=...)` |

### What changes when you move

Where the same call does not give the same thing:

- **Basic authentication**: a device that offers only Basic over plain HTTP raises `InsecureAuth` and is sent no password, which would cross the network in clear text, unless `allow_basic_over_http=True`. This is by design.
- **The paths of before ISAPI (`/System/deviceInfo`, `/MotionDetection/1/`)**: the library finds those paths by itself (`hik.device.link.legacy_paths` is then True), and gives only who the camera is and its motion detection.
- **Name, model, serial, firmware**: `str(hik.firmware)` is the version and its build ("V5.7.3 build 220112"), where `get_version()` gives the version alone.
- **Motion detection on and off**: hikvision takes the namespace out of the document before writing it back, the library keeps it.

<!-- reference: end -->
