# Other devices

Access control, alarm hubs, encoders, master stations and the rest. The library counts a device as
other (`Kind.OTHER`) when what it says makes it no other kind. It reads, in this order: scenes or an
alarm armed from afar in its capabilities, the `subDeviceType` `indoor` or a model that starts with
`DS-KH` make an [indoor station](indoor-stations.md); a door station's `subDeviceType`, a model that
starts with `DS-KD`, `DS-KV` or `DS-KB`, a `deviceType` with `VIS` in it or `Talkback`, or the calls of a
video intercom in its capabilities, a [door station](door-stations.md); a recorder's model, the IP
cameras it reaches in its capabilities, or `NVR`, `DVR`, `HVR`, `DVS` or `recorder` in its `deviceType`,
a [recorder](recorders.md); `camera` or `dome` in it, or video channels in its capabilities, a
[camera](cameras.md). A device of this page may so be read as one of those. Whatever its kind, what
its capabilities show decides what it has: an alarm panel has `hik.alarm_panel`, its partitions,
zones and peripherals, armed, disarmed and bypassed
([An alarm panel](../../README.md#an-alarm-panel-hikalarm_panel)), when its capabilities show the
security control (`isSupportSecurityCP`) or its model (`DS-PWA`, `DS-PHA`) or `deviceType` (`PWA`, `PHA`)
names a panel: a device that sends no capabilities has none otherwise; an access controller has, at
[level 2](../../README.md#level-2-hikdevice), the weekly plans of its doors and people, the
fingerprints and faces of its persons and its card readers, and through port 8000 its events as
they happen (`AccessRecord`, [changelog](../../CHANGELOG.md)).

## Series

| Prefix | What it is | What we know |
|---|---|---|
| anything else | access control: controllers and terminals of doors, people and cards | A DS-K1T342MFWX terminal (V3.16.1) writes the namespace of its documents without quotes ([Hikvision-Addons #148](https://github.com/pergolafabio/Hikvision-Addons/issues/148)), which the library reads |
| `DS-PWA`, `DS-PHA` | alarm hubs: the AX PRO, the AX Hub and other alarm panels | They say `PWA` or `PHA` in their `deviceType` (a DS-PWA64-L-WE on V1.2.9, [hikaxpro_hacs #178](https://github.com/petrleocompel/hikaxpro_hacs/issues/178); a DS-PHA20-P on V1.3.2, [#56](https://github.com/petrleocompel/hikaxpro_hacs/issues/56)), which makes them panels when their capabilities are missing |
| anything else | encoders, master stations and the rest | Nothing yet |

## Reports

None yet: [send the report](README.md#send-a-report) of yours.

## Rules

None yet.

## Test data

None yet.

## Still unknown

- No alarm panel was tried yet: neither arming, disarming, bypassing and clearing its alarms with
  `hik.alarm_panel`, nor its configuration (`device.alarm_panel_config`)
  ([changelog](../../CHANGELOG.md)). Its zones and peripherals are read as the answers AX PRO users
  posted on hikaxpro_hacs's issues show them (#178, a DS-PWA64-L-WE on V1.2.9), but for its
  transmitters: every panel seen sent their list empty, so a transmitter is read as the other
  peripherals are.
- The events of an access controller through port 8000 (`AccessRecord`), and those a device sends
  there as ISAPI describes them (`DocumentAlarm`), are read where Hikvision's SDK reads them; no
  device sent one yet.
- Of the plans, fingerprints, faces and card readers of level 2 (`device.plans`, `biometrics`,
  `readers`), only what a DS-KD8003 has was read on one: its card reader and the limits of its
  people's plans. No write was tried on a device yet.
- The writes such a device may offer and the library does not do yet raise `NotImplementedYet`;
  among them an alarm panel's `device.alarm_panel.switch_siren()`, `switch_outputs()`,
  `raise_alarm()`, `acknowledge_faults()` and `take_picture()`, its users
  (`device.alarm_panel_config.add_user()`, `change_user()`, `remove_user()`), and an access
  controller's `device.plans.forget_passages()`, `link_event()`, `set_attendance_mode()`,
  `set_remote_password()` and `device.readers.set_spoken_result()`. The lines marked `+` of a
  report name those of them its capabilities show.
