# pyHik

From [pyHik](https://github.com/mezz64/pyHik), commit `f6f93c3`.
MIT License, Copyright (c) John Mihalic 2016 (`LICENSE`).

- The files at the top are pyHik's `test/fixtures`, byte for byte, but one change:
  `alert_stream_json-VDM10.txt` named its device by a private address, written here
  `198.51.100.10` (a documentation address of the same length, so every
  `Content-Length` still holds).
- `inline/` holds answers pyHik writes inside its tests, one file each, named
  `<test module>.<constant>.xml`, the string as Python evaluates it (the `{NS}` of
  `test_io_holiday.py` filled in). In `test_device_info_fields.DEVICE_INFO_XML.xml`
  the MAC address (and the same digits ending its `deviceID`) is
  written `00:00:5E:00:53:D4`, a documentation address.
