# Recorders

A device whose `deviceType` has `NVR`, `DVR`, `HVR`, `DVS` or `recorder` in it, in any case, is a
recorder for the library (`Kind.RECORDER`), unless it says it is a door or indoor station (an indoor
station that says `DVR`, a `DS-KH`). So is one whose capabilities count the IP cameras it reaches
(`inputProxyNums`), or whose model starts with `DS-7`, `DS-8`, `DS-9`, `iDS-7`, `iDS-9`, `HWN-`, `NVR-` or
`ERI-K`, whatever its `deviceType`: some say `IPC` (a DS-7616NI-E2/16P on V3.4.96, a DS-7108HQHI-K1, an
iDS-7208HUHI-M1/S). It has a camera per channel, `hik.cameras`, each with
[its picture and RTSP address](../../README.md#a-picture-and-a-stream),
[live video](../../README.md#live-video), detections and recordings
([A camera](../../README.md#a-camera-hikcamera)); `await hik.channels()` says where each comes
from: a camera it reaches, online or not, or one of its own. `hik` has its
[events](../../README.md#its-events), its inputs and outputs (its cameras' too) and the disks it
records on (`hik.disks()`). At [level 2](../../README.md#level-2-hikdevice): what it records and
when (`device.recorder`), the health of its disks (`device.storage`), the cameras it reaches
(`device.recorder_cameras`) and their PTZ (`device.relayed_ptz`). An analog camera is not on the
network: it is a channel of its DVR.

## Series

| Prefix | What it is | What we know |
|---|---|---|
| `DS-7`, `iDS-7` | recorders: NVR or DVR | A DS-7608NI-K2 (V4.32.115) and a DS-7608NI-K1/8P (V4.75.206) write `UNKOWN` for the sound of the cameras they relay ([hikvision_next #105](https://github.com/maciej-or/hikvision_next/issues/105), [#288](https://github.com/maciej-or/hikvision_next/issues/288)): `AudioCodec.UNKNOWN` |
| `DS-8` | recorders: NVR or DVR | Nothing yet |
| `DS-9`, `iDS-9` | recorders: NVR or DVR | Nothing yet |
| `DS-2CE` | analog cameras (Turbo HD): each is a channel of the DVR it is wired to | Nothing yet |
| another brand: `HWN-`, `NVR-`, `ERI-K` | recorders of HiWatch (`HWN-`), HiLook (`NVR-`) and others, which the library reads as recorders by their model | An ERI-K104-P4 (V3.4.100) says `IPC` ([hikvision_next #50](https://github.com/maciej-or/hikvision_next/issues/50)): a recorder, by its model |

The [test data](#test-data) is an NVR whose model was anonymized: its series is not known.

## Reports

None yet: [send the report](README.md#send-a-report) of yours.

## Rules

None yet.

## Test data

The profile of `tests/fakes/fixtures` that the fake device serves, the answers of a real recorder,
anonymized:

- [`nvr`](../../tests/fakes/fixtures/nvr): a recorder (`NVR`), its model written DS-0000NVR-T8 and
  its firmware V1.0.0, with six cameras it reaches, all online: their streams, its events and
  smart detections, inputs and outputs, disks and network. Some of its paths answer 400, 403 or
  503, as it did.

## Still unknown

- No DVR stands in the test data, nor any analog camera.
- What 0.3 adds at level 2 was not tried on a recorder yet: `device.recorder`, the health of the
  disks in `device.storage`, and `device.recorder_cameras` ([changelog](../../CHANGELOG.md)).
- The writes a recorder may offer and the library does not do yet raise `NotImplementedYet`;
  among them adding, changing and removing the cameras it reaches
  (`device.recorder_cameras.add()`, `change()`, `remove()`) and powering a PoE port
  (`power_port()`). The lines marked `+` of a report name those of them its capabilities
  show.
