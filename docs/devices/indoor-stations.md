# Indoor stations

A device is an indoor station for the library (`Kind.INDOOR_STATION`) when its capabilities show
scenes (`isSupportSceneManage`) or an alarm armed from afar (`isSupportAlarmControlByPhone`), its
`subDeviceType` is `indoor` or its model starts with `DS-KH`, whatever its `deviceType`: a door
station's `VIS`, `DVR` on V2.1 and V2.2 (a DS-KH6320-WTE1, a DS-KH8350-WTE1), or `EmbeddedNetVIS` (a
DS-KH8301-WT). Its remote door control numbers the doors of the door stations it opens (0 to 99),
none of its own. It has `hik.indoor_station`, and no
`hik.door_station`: its scene, its alarm, its relays, its calls answered, refused and hung up, and
a door of its door station opened
([An indoor station](../../README.md#an-indoor-station-hikindoor_station)). Through port 8000 the
library rings it and shows a notice on its screen
([The `sdk` extra](../../README.md#the-sdk-extra)), and the call server can be one of its
extensions, whose calls then ring as a door's ([Its calls, over SIP](../../README.md#its-calls-over-sip)).

## Series

| Prefix | What it is | What we know |
|---|---|---|
| `DS-KH` | indoor stations | Their deviceInfo counts their alarm inputs and outputs (8 and 2 on a DS-KH6320-WTE1), which `hik.supports` takes when their capabilities count none |
| another brand: `SMA-VIPTS1-700407` | an indoor station, which says `VIS` as a door station does | Its `subDeviceType` `indoor` makes it an indoor station for the library ([Hikvision-Addons #327](https://github.com/pergolafabio/Hikvision-Addons/issues/327), V2.2.96) |

## Reports

None yet: [send the report](README.md#send-a-report) of yours.

## Rules

None yet. The rule of the `deviceType` `VIS`, on the [door stations' page](door-stations.md#rules),
also matches an indoor station that says `VIS`: 40 ms packets in a SIP call.

## Test data

None yet.

## Still unknown

- Nothing of `hik.indoor_station` was tried on an indoor station yet: the scene, the alarm, the
  relays, the calls, opening a door ([changelog](../../CHANGELOG.md)).
- Ringing one and showing a notice on its screen, through port 8000, were not tried on a real
  device yet ([The `sdk` extra](../../README.md#the-sdk-extra)).
- Being one of its extensions (`indoor_extension()`) follows what the Hikvision Doorbell add-on
  says of a DS-KH9310 and a DS-KH9510, and was tested against a double only.
- Whether an indoor station sold under another brand, without the `subDeviceType` `indoor`, shows the
  flags that make it one for the library; one that shows neither is read as a door station.
- Whether every indoor station shows the flags that make it one for the library
  (`isSupportSceneManage`, `isSupportAlarmControlByPhone`): none has sent a report yet.
