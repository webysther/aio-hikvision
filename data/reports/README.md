# Device reports

The reports of real devices that users attached to their issues (`python -m aiohikvision
report`), kept as they came, byte for byte, so that they can be read again by hand when the
library needs something it did not use before. The library anonymized them when they were
made; each was checked before it was stored (`tests/test_stored_reports.py`): no IPv4 address
but loopback, 0.0.0.0, masks and the documentation ranges, no MAC address but
00:00:5e:00:53:xx, no e-mail, nothing shaped like a serial. A value that must still be
masked is masked in the file, and said below: the only change a report may get.

No test makes a device of them: `scripts/profile_from_report.py` turns each, once, into a profile of
the fake device in `tests/fakes/fixtures/reports/`, of the same name, and
`tests/isapi/test_reported_devices.py` snapshots what the library makes of it.

## Names

A report is named `<model>_<firmware>.json`: each written as the report command writes the
model in its file's name (what is not a letter, a digit, a dot or a dash becomes `-`), from the
report's `device`. A DS-2CD2347G3-LIS2UY/SL on V5.11.1 build 260826 is
`DS-2CD2347G3-LIS2UY-SL_V5.11.1-build-260826.json`. One report per model and firmware: a newer
one of the same replaces it, and its row names the issues of both.

## Reports

| Report | Model | Firmware | Library | Issue | Masked here |
|---|---|---|---|---|---|
| [DS-2CD2347G3-LIS2UY-SL_V5.11.1-build-260826.json](DS-2CD2347G3-LIS2UY-SL_V5.11.1-build-260826.json) | DS-2CD2347G3-LIS2UY/SL | V5.11.1 build 260826 | 0.2.11 | [#1](https://github.com/webysther/aio-hikvision/issues/1) | nothing |
