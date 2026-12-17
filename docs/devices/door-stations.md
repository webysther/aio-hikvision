# Door stations

A device is a door station for the library (`Kind.DOOR_STATION`) when its `subDeviceType` says so
(`doorStation`, `villaDoorStation`), its model starts with `DS-KD`, `DS-KV` or `DS-KB`, its
`deviceType` is a video intercom's (`VIS`, `Vis`; `EmbeddedNetVIS` and `Talkback` on older firmware) or
its capabilities show the calls of a video intercom, unless it says it is an
[indoor station](indoor-stations.md): scenes or an alarm armed from afar in its capabilities, the
`subDeviceType` `indoor` or a model that starts with `DS-KH`. A door station has
`hik.door_station`, which opens its doors and plays sound through its speaker outside a call
([Doors and speaker](../../README.md#doors-and-speaker)), and holds its settings, its people, cards
and door passwords, its touch screen, its VoIP lines and the rest of its video intercom
([A door station](../../README.md#a-door-station-hikdoor_station)). With the `sip` extra the
library is the server of its VoIP line, and answers, refuses and hangs up its calls
([Its calls, over SIP](../../README.md#its-calls-over-sip)); through port 8000 it brings its
alarms as they happen ([The `sdk` extra](../../README.md#the-sdk-extra)).

## Series

| Prefix | What it is | What we know |
|---|---|---|
| `DS-KD` | door stations | [Measured](#reports): a DS-KD8003-IME1(B); [the rule](#rules) of `DS-KD8003*`; the [test data](#test-data) |
| `DS-KV` | door stations | [A report](#reports) of a DS-KV6124-WBE1; [rules](#rules) for it, the DS-KV8113-WME1(B) and the DS-KV6113-WPE1(B) |
| `DS-KB` | door stations | [A rule](#rules) for the DS-KB8113-IME1(B) |
| another brand: `SF-VI111` | a video intercom, which the library reads as a door station | [A rule](#rules) for its V2.2.53 |

Every device whose `deviceType` is `VIS` has [a rule](#rules) too: 40 ms packets in a SIP call.

## Reports

| Model | Firmware | Report | What it showed | What came of it |
|---|---|---|---|---|
| DS-KV6124-WBE1 | V3.9.0 | [Hikvision-Addons #402](https://github.com/pergolafabio/Hikvision-Addons/issues/402) | Over HTTP its two door contacts come only by `subscribeEvent`, and the event says door 1 for either input. Through port 8000, a door contact's record (code 8) says 1 as the door opened and 2 as it closed, without the input; the alarm of a door forced open (code 23) names the input, but comes only as it opens. | [Its rule](#rules) of V3.9.0, and `IntercomRecord.door_open` ([alarm_frames.py](../../src/aiohikvision/sdk/alarm_frames.py)), which says whether a contact's record means open or closed. Asked on 2026-12-17 whether a contact's record keeps its input where an unlock keeps its door, and whether the access log answers through port 8000: waiting for the reporter. |
| DS-KD8003-IME1(B) | V3.7.1, V3.7.3 | [DEVICE_FINDINGS.md](../DEVICE_FINDINGS.md) | The maintainer's own, measured from 2026-11-24: how it calls a SIP peer directly, and that it slows its own sound to about two thirds of real time while it gets 20 ms packets; then its access log, touch screen, ringback tone, people and door passwords, web session login and port 8000. | The 40 ms rules (`talk_packet`); the SIP side of the library ([ADR-0001](../ADR-0001-hybrid-call.md), [ADR-0002](../ADR-0002-door-sound-over-sip.md)); the `door_station` [test data](#test-data). |

## Rules

| Model | Firmware | What changes |
|---|---|---|
| `DS-KD8003*` | any | `talk_packet` is `40ms`: each RTP packet sent to it in a SIP call carries 40 ms of sound; while it gets 20 ms ones, it slows its own |
| deviceType `VIS` | any | `talk_packet` is `40ms` for every video intercom, as 0.1.x sent every door station |
| `SF-VI111` | V2.2.53 | `call_status` is `always`: it answers the call status without offering it |
| `DS-KV8113-WME1(B)` | V2.2.53 | `alert_stream` is `none`: its alert stream sends 40 bytes and closes, so no event feed is run |
| `DS-KB8113-IME1(B)` | V2.2.60 | `alert_stream` is `none`, for the same reason; `talk_channel` is `switch_on`: its two-way audio channel leaves the factory off, and is switched on, once, before a talk |
| `DS-KV6113-WPE1(B)` | V2.2.53 | `alert_stream` is `none`: its alert stream answers an empty document; `talk_path` is `none`: it lists its two-way audio channel and refuses to open it, so talk in a SIP call or through port 8000 |
| `DS-KV6124*` | V3.9.0 | `alert_stream` is `subscription`: its events are asked for (`subscribeEvent`), where its door contacts come; `door_number` is `access_log`: the door of an event is read from the access log, as the event says door 1 for either input |

Where each rule was seen is printed by the example of
[How devices differ](../../README.md#how-devices-differ).

## Test data

The profile of `tests/fakes/fixtures` that the fake device serves:

- [`door_station`](../../tests/fakes/fixtures/door_station): the answers of the maintainer's
  DS-KD8003-IME1(B), firmware V3.7.3 (`VIS`), anonymized but for its model and firmware: its doors,
  inputs and outputs, streams, video intercom, access control, SIP lines and touch screen.

Its SIP side is a double of its own, [`tests/fakes/door.py`](../../tests/fakes/door.py), which
sends what that door station sent.

## Still unknown

- What the [findings leave open](../DEVICE_FINDINGS.md#still-open) on the DS-KD8003: which
  difference of an INVITE shaped like its own lets the peer call it, where the others are refused;
  whether it plays the peer's sound before the answer, or in Opus; whether the 20 ms frames of
  ISAPI talk slow its RTSP sound; how an indoor station opens its lock during a SIP call. Removing
  its ringback tone was not tried on it either ([Ringback tone](../DEVICE_FINDINGS.md#ringback-tone)).
- [Hikvision-Addons #402](https://github.com/pergolafabio/Hikvision-Addons/issues/402) waits for
  its reporter: whether a door contact's record keeps its input, and whether the access log
  answers through port 8000.
- Tested against doubles of what other projects and a report measured, not on those devices yet
  ([changelog](../../CHANGELOG.md)): the subscription and the door numbers of a DS-KV6124, how
  long a DS-KB8113-IME1(B) rings (`door.rings()`) and its talk channel, the talk a
  DS-KV6113-WPE1(B) refuses, and `SdkPortOnly`, for the kits of two wires.
- Not tried on a device yet, which the log says the first time: the writes of the rest of the
  video intercom (`door.station`, `buttons`, `lifts`) but a button of the touch screen and the
  plans of the buttons; all the writes of `door.voip`; and through port 8000, talking
  (`door.talk()`), a PUT and a DELETE.
