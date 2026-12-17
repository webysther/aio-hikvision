# Devices

What aiohikvision knows of each group of Hikvision devices: what the library does with it, the
reports received and what came of each, the rules of `KNOWN_RULES` that apply to it, the test data
that stands for it, and what a report would still tell. Hikvision makes thousands of models, so the
pages go by group, not by model: a page per kind of device, and a section per series in it. A
series that grows may get a page of its own.

## Find your device

| A model that starts with | Is | Page |
|---|---|---|
| `DS-2CD`, `iDS-2CD` | a network camera | [Cameras](cameras.md#network-cameras) |
| `DS-2D`, `iDS-2D` | a PTZ camera | [Cameras](cameras.md#ptz-cameras) |
| `DS-2T` | a thermal camera | [Cameras](cameras.md#thermal-cameras) |
| `DS-2CE` | an analog camera (Turbo HD): not on the network, its DVR is the device | [Recorders](recorders.md) |
| another `DS-2` or `iDS-2` | another camera | [Cameras](cameras.md#other-cameras) |
| `DS-7`, `DS-8`, `DS-9`, `iDS-7`, `iDS-9`; of other brands `HWN-`, `NVR-`, `ERI-K` | a recorder (NVR or DVR) | [Recorders](recorders.md) |
| `DS-KD`, `DS-KV`, `DS-KB` | a door station: modular, villa, doorbell | [Door stations](door-stations.md) |
| `DS-KH` | an indoor station | [Indoor stations](indoor-stations.md) |
| `DS-PWA`, `DS-PHA` | an alarm panel: the AX PRO, the AX Hub | [Other devices](other-devices.md#series) |
| anything else | access control, alarm hubs, encoders, master stations… | [Other devices](other-devices.md) |

The longest prefix wins, in any case (`iDS` or `IDS`): a `DS-2CE` is not another `DS-2`.

The library itself goes by what the device says: its `deviceType`, `subDeviceType` and capabilities
(`Kind`, in `aiohikvision.patterns.hikvision`, which `hik.kind` gives), and the start of its model
where older firmwares write a `deviceType` that misleads (`DS-KH`, `DS-KD`, `DS-KV`, `DS-KB` and the
recorders' prefixes, with `HWN-`, `NVR-` and `ERI-K` of other brands). The first line
the report prints ends with the `deviceType`: `DS-KD8003-IME1(B) V3.7.3 build 260915 (VIS)`. A
device sold under another brand goes on the page of what it is, named there under "another brand".

## Send a report

Make the report of your device as
[When something does not work](../../README.md#when-something-does-not-work) says, and attach it
to a [device report](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml).
It is read and compared with the library, and becomes a test, a rule with its model and firmware,
or a fix. The page of its group says which, in its Reports table. To test a beta, or to lend or
donate a device: [Help us cover your device](../../README.md#help-us-cover-your-device).

## What these pages never hold

Addresses, serial numbers, MAC addresses, names and accounts. The answers of a report become test
data only anonymized.
