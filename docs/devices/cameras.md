# Cameras

A device that is not a door station, an indoor station nor a recorder (one that reaches IP cameras,
or whose model is a recorder's, though it says `IPC`) is a camera for the library (`Kind.CAMERA`) when
its `deviceType` has `camera` or `dome` in it, as `IPCamera`, or its capabilities show video channels. A camera has `hik.camera`:
[a picture and its RTSP address](../../README.md#a-picture-and-a-stream),
[live video](../../README.md#live-video), [its detections](../../README.md#what-it-switches), its
recordings, the settings of its picture, its privacy mask, the texts over it and PTZ
([A camera](../../README.md#a-camera-hikcamera)). [Its events](../../README.md#its-events), inputs
and outputs are on `hik`. Where its detections look and when they are armed, and what it counts,
recognises and measures, are at [level 2](../../README.md#level-2-hikdevice). A camera without
ISAPI is reached over [CGI](../../README.md#the-cgi-extra).

## Series

### Network cameras

A model that starts with `DS-2CD` or `iDS-2CD` is a network camera. The digit after `DS-2CD` is
its series: a DS-2CD2347G3-LIS2UY/SL is of the 2 series. G0 to G3 in a name is its generation (G3
there); older network cameras carry none. These pages read no more of a name. Some cameras carry
other names: the index sends them by prefix, another `DS-2` to [Other cameras](#other-cameras) and
the rest to [other devices](other-devices.md), while the library still reads them as cameras by
their `deviceType` or capabilities.

| Prefix | What it is | What we know |
|---|---|---|
| `DS-2CD2` | the 2 series | [A report](#reports) of a DS-2CD2347G3-LIS2UY/SL; a DS-2CD2132F-IS (V5.2.5) numbers its streams 1 and 2 in `/ISAPI/Streaming/channels` and ends its posted header values with a space ([hikvision_next #159](https://github.com/maciej-or/hikvision_next/issues/159)): the library reads both |
| `DS-2CD3` | the 3 series | [A rule](#rules) for the DS-2CD3366WDV3-I, V5.8.22 |
| another `DS-2CD`, `iDS-2CD` | the other series | Nothing yet |

The [test data](#test-data) is three network cameras whose models were anonymized: their series
are not known.

### PTZ cameras

A PTZ camera pans, tilts and zooms: its capabilities say so (`hik.supports.ptz`), `hik.camera`
moves it (`presets()`, `goto()`, `move()`, `stop()`, `step()`), and `device.ptz` does the rest.

| Prefix | What it is | What we know |
|---|---|---|
| `DS-2D`, `iDS-2D` | PTZ cameras | Nothing yet |

### Thermal cameras

A thermal camera's capabilities show it (`Domain.THERMAL`): `device.thermal` reads its
temperatures and the rules that watch them, and `Detection.THERMOMETRY` switches its thermometry.

| Prefix | What it is | What we know |
|---|---|---|
| `DS-2T` | thermal cameras | Nothing yet |

### Other cameras

| Prefix | What it is | What we know |
|---|---|---|
| another `DS-2` or `iDS-2` | the cameras no section above takes | Nothing yet |

## Reports

| Model | Firmware | Report | What it showed | What came of it |
|---|---|---|---|---|
| DS-2CD2347G3-LIS2UY/SL | V5.11.1 build 260826 | [aiohikvision #1](https://github.com/webysther/aio-hikvision/issues/1) | Its `deviceType` is `IPCamera`; the report was made with aiohikvision 0.2.11, through Hikvision Bridge, and sent on 2026-12-16. Its supplement light has four modes: `eventIntelligence`, `colorVuWhiteLight`, `irLight` and `close`. With the brightness regulated automatically, the white and IR brightness stay at 100, and the camera offers limits instead, `whiteLightbrightLimit` and `irLightbrightLimit` (0 to 100), which each mode keeps in a block of its own. `/ISAPI/Event/triggers` answered HTTP 500. The reporter asks for the two limits, and can test a beta. | A fix: a limit per light mode, each read and written in its own mode's block (the camera's document holds every mode's block at once, each with its own values), the smart mode's two as new settings, all offered from the start; the report now also reads the picture's channel, its `supplementLight` and `/ISAPI/Event/triggersCap`. No rule: the 500 looks like the installation rather than the model, and the events fall back on `triggersCap`, and without it on the events its channel advertises (`/ISAPI/Event/channels/capabilities`), each trigger read alone. The report is kept outside the repository; its profile is in the test data. |

## Rules

| Model | Firmware | What changes |
|---|---|---|
| `DS-2CD3366WDV3-I` | V5.8.22 | `triggers` is `triggers_cap`: the events it notifies are read from `/ISAPI/Event/triggersCap`, as it fails on `/ISAPI/Event/triggers` |

Where each rule was seen is printed by the example of
[How devices differ](../../README.md#how-devices-differ).

## Test data

The profiles of `tests/fakes/fixtures` that the fake device serves, each the answers of a real
camera, anonymized:

- [`camera_g2`](../../tests/fakes/fixtures/camera_g2): a network camera (`IPCamera`), its model
  written DS-0000CAM-G2A and its firmware V1.0.0: its stream, events, motion and smart detections,
  supplement light, inputs and outputs.
- [`camera_g3`](../../tests/fakes/fixtures/camera_g3): another, DS-0000CAM-G3A, V1.0.0, with its
  privacy mask too.
- [`camera_noio`](../../tests/fakes/fixtures/camera_noio): another, DS-0000CAM-G3B, V1.0.0, whose
  inputs and outputs answer 403.

The profiles made of the reports, each once, from the report kept outside the repository (its
`_source.json` names the issue), the model and firmware as reported, its serial numbers and
addresses made up:

- [`DS-2CD2347G3-LIS2UY-SL_V5.11.1-build-260826`](../../tests/fakes/fixtures/reports/DS-2CD2347G3-LIS2UY-SL_V5.11.1-build-260826):
  the camera of issue #1, what its report read (a report of 0.2.11, so not the picture's own
  documents), `/ISAPI/Event/triggers` failing with 500.

## Still unknown

- Whether `/ISAPI/Event/triggersCap` gives the events of the camera of
  [issue #1](https://github.com/webysther/aio-hikvision/issues/1), whose `/ISAPI/Event/triggers`
  answers 500 (likely as it has no memory card): its next report, which reads it, will say. Without
  it, its events are those its channel advertises, each trigger read alone; whether it answers those
  triggers, or refuses them and still notifies their events, is not known yet. The behaviour
  `triggers` (`triggers_cap`, see [Rules](#rules)) is for a camera that always fails there;
  `overrides=` sets it for another one.
- Which cameras still answer `/Event/triggers`, the list of before ISAPI, when
  `/ISAPI/Event/triggers` fails: [pyHik #62](https://github.com/mezz64/pyHik/issues/62) saw it on
  a DS-2CD2386G2-I and a DS-2CV2046G0-IDW, whose channel capabilities nobody read.
- A camera without ISAPI, over CGI, was tested against doubles only: changing one this way was
  never tried on a real camera, but for the switch of motion detection, which the project
  hikvision has long sent ([The `cgi` extra](../../README.md#the-cgi-extra)).
- What 0.3 adds at level 2 was not tried on a camera yet: the whole PTZ of `device.ptz`, and
  `device.areas`, `schedules`, `overlays`, `counting`, `queues`, `heat_map`, `faces`, `plates`
  and `thermal` ([changelog](../../CHANGELOG.md)).
- No PTZ or thermal camera has sent a report, and none stands in the test data.
- The writes a camera may offer and the library does not do yet raise `NotImplementedYet`; among
  them `device.areas.add_line()`, `add_intrusion_area()`, `add_privacy_mask()` and their
  removals, `device.image.rename()` and `restore()`, `device.detections.switch_sound()`,
  `device.streaming.set_encryption()`, `device.ptz.return_after_power_cut()` and
  `device.thermal.correct()`. The lines marked `+` of a report name those of them its
  capabilities show.
