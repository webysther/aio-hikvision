# Changelog

All notable changes to aiohikvision. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/). Before 1.0, a minor version may change the API.

## [Unreleased]

### Added

- A device in a browser: `python -m aiohikvision api [<address>]` (the new `api` extra) serves a page of
  what the library reads of it, as ESPHome's `web_server` shows a device. Its identity, inputs, outputs,
  doors, events and settings are rows of a table, each with a control for what can be changed, next to the
  library's log as it works. A protocol is chosen for what the page reads beyond that: ISAPI (the
  default) or CGI, each over HTTP or through port 8000 (SDK), RTSP, or the cloud with an account of the
  Hik-Connect app (Cloud, given on the connection page, with `--cloud-username` or as
  `DEVICE_CLOUD_USERNAME` and `DEVICE_CLOUD_PASSWORD`, as `.env.example` names them). What maps the
  device (the protocol, the scans, the checks) has a table of its own, above the device's. Each path goes as
  written, without the library's turn from ISAPI to CGI on a device of before ISAPI. A button downloads the device's
  anonymized report through it (RTSP's reads each stream for a few seconds: its codecs, how soon its
  first picture comes, its frame rate, the pictures between two key pictures, the length of its sound
  packets), another the profile the library's tests serve the device from, another the log of the
  session, which a button above the log empties. A scan reads, with GET only, every path of the writes Hikvision
  documents and its capabilities, to find what a device has that the library does not cover yet: their
  names in CGI, or each stream of each channel in RTSP, and the page says how many before it starts. A
  slider sets its pause between two requests, from 100 to 500 ms (the default). Another scan reads only
  the paths Hikvision documents for the products of a kind of device (camera, recorder, door station,
  indoor station), chosen as the kind the device seems; another only their capability documents, which
  say what the device has; another those first, then only the paths their flags announce and those no
  flag is known for. Each scan marks the paths it read that a flag announces or not, and names where the
  device says one thing and does another: announced but not answering, answering but not announced. Two
  switches, off at first, log each document a scan reads, anonymized, and how it reads: each element with
  its value and what it offers (`opt`, `min`, `max`), and the modules of the library that read its
  path, none for one it does not read yet (the scan's file keeps them as `read_by`). Below the table of
  what the library shows, a table of its own holds what "Map every resource" makes of the device,
  mapped as the page opens (a minute or more) and again on the button: each resource of the category with its capabilities, and each status, every element the
  entity it is (a switch, a choice, a number, a text, or shown only) with what it takes, named by the
  library's setting that shows it (`Door name 1`), else by where it is. Those the library's settings
  show change with `--allow-writes`; the others only with `--allow-generic-writes` too (an experiment):
  each change is written alone in its document, read back, and painted red with why when the device
  refuses it or keeps another value, and none ever touches the network, the accounts and security, the
  upgrades, the cloud, the calls' protocol, nor a document the library does not know a `PUT` for. The
  library has the reader as `aiohikvision.generic`. While "Only log answered" is on (at first), the log of a scan holds only what
  answered. A scan skips the paths whose GET acts (a restart, a reset) and keeps no personal data, only
  that it answered. "Check the mapped entities" reads each setting, resource and port of the tables again
  and paints red those that fail, with why; "Map the library's other settings" asks the device for
  every setting the library knows that the table lacks (a door station's camera has a picture too) and
  adds those it has.
  Without an address, the page asks for one. The page changes nothing unless the server was
  started with `--allow-writes`, and another site open in the same browser can neither change nor read
  anything: the server answers only under an address, `localhost` or a name given with `--allowed-host`
  (a proxy's), and takes a change only from its own page. `docker/api/Dockerfile` builds an image with its own copy of ESPHome's
  page (`esphome-webserver`, MIT), so the browser loads nothing from elsewhere.
- `Identity.inputs` and `Identity.relays`: the alarm inputs and relays a device counts in its deviceInfo
  (`alarmInNum`, `relayNum`; a DS-KH6320-WTE1 counts 8 inputs there). `hik.supports.inputs` and
  `outputs` take the deviceInfo's counts when the capabilities count none, and an indoor station without a
  relay status has as many relays as it counts, else one per alarm output as before.
- `device.events.triggers()`: every event trigger a device lists, also those that do not notify.
- The `shim` extra: stand-ins for hikvision and hikconnect, complete: every method, with
  the names, the arguments, the answers and the errors of the original, checked against each on the same
  doubles. Code written for one of them changes its import (`from aiohikvision.shim.hikvision.api import
  CreateDevice`) and keeps the rest. The docstring of each module says where it differs. hikconnect's has
  live video, talk, push messages (a stored state goes on being used), relays, scenes and alarm areas too. At
  the debug level it logs each answer of the cloud, the secrets and the serial numbers hidden, as hikconnect
  does. It was tested against a double of the cloud, not with a real account yet.
- What four more intercom projects do and the library did not: hikvision-isapi-bridge,
  hikvision-intercom-hass-integration, hikvision-intercom and intercom-homekit. It follows what they
  measured on their devices, and was tested against doubles of them, not on those models yet:
  - `device.events.subscribe(on_frame, on_state)` (level 2) asks a device for its events
    (`subscribeEvent`) and delivers them as they come. Some devices send there what their alert stream
    leaves out: the door contacts of a DS-KV6124 (V3.9.0), which is read so by itself.
    `subscription_limits()` says what may be asked for; `Subscription(heartbeat, events)` asks for some;
  - `door.access_log.latest()` and `door_states()` take `limit=`: how many entries of an event to look
    through, 300 unless you say. A door seldom used next to a busy one may need more;
  - an event whose door is always 1, on that same firmware, takes its door from the access log;
  - `door.rings()` tells each ring as it starts, then answered or missed, from the call status alone: for
    a door station that calls another indoor station. `unanswered_after=` is how long yours rings by
    itself (29 seconds, by what was measured on a DS-KB8113-IME1(B));
  - `door.talk()` switches on the two-way audio channel of a DS-KB8113-IME1(B), which leaves the factory
    with it off; and `door.info.talk` is None on a DS-KV6113-WPE1(B), which refuses to open it;
  - `SdkPortOnly`, an `Unreachable`: nothing answers over HTTP but port 8000 does, as in the kits of two
    wires, so connect with `sdk=True`;
  - `camera.snapshot(within=…)`: how many seconds to wait for a picture.
  Three new behaviours say where devices differ (`door_number`, `talk_channel`, `talk_path`), and
  `alert_stream` may be `subscription`: your own rules and overrides set them for another model.
- What sip-indoor-station, hikvision-doorbell-server and intercom-homekit still did and the library did
  not. All of it is off unless you ask for it, and was tested against doubles, not on a device yet:
  - `CallServer(rtp_ports=range(40000, 40100))` keeps the sound and the picture of the calls on those UDP
    ports, for a container without the host's network. With none left, `answer()` raises `CallError` and
    the call goes on ringing;
  - `Registrar(passwords={"100": "…"})` asks each line for its password (SIP digest) before it registers;
  - `CallHistory(path)`, given to a call server as its `on_change`, keeps the calls of the past days in a
    SQLite file: who rang, when, whether it was answered, rejected or missed, and a picture of it
    (`picture=`). Those older than `keep` (30 days) are deleted;
  - `door.talk(on_end, on_sound=)` gives what the microphone of the door hears while you talk, over ISAPI
    or through port 8000, and a camera with CGI too;
  - `door.read_video_clients()` says who takes its few video sessions: the address of each;
  - `BrowserSound`, with the new extra `webrtc` (aiortc): the sound of a door in a browser over WebRTC,
    both ways, in the door's own G.711. No server outside your network is asked anything by default.
- An event a device says is of before (`currentEvent` false) is left out of `hik.events`, whatever its
  clock says.
- A door station's whole video intercom: every documented resource of `/ISAPI/VideoIntercom/`, read
  and written, on `device.intercom` (level 2) and on the intercom of `hik.door_station`. Every read
  was checked on a DS-KD8003 (V3.7.3), or answers None there. So were changing a button of its touch
  screen, the plans of its buttons and its phone book; no other write was tried on a device yet,
  and the log says so once for each:
  - `station`: its place in the numbering of a building, the stations and the SIP server it is linked
    to, how it registers with them (Hikvision's private SIP, its password sent and never read),
    its protocol, security version and mode, whether its locks are online, whether it passes its
    settings on, the Hik-Connect service it calls the phones through, its voice. A change that
    restarts it needs `restart=True`;
  - `buttons`: its call buttons and the ten its touch screen draws, each with the room it calls and
    its text; those of a nametag module; and `buttons.plans`, when a button calls a room, calls the
    management center or opens the door, by week, holidays and templates (`ButtonPlanMode`);
  - `phone_book`: the numbers it calls for each room, searched, added, changed and removed;
  - `lifts`: the controller of each lift, and calling one to a floor;
  - `read_limits(IntercomSetting.…)`: what any of its settings takes (ranges, lengths, options);
  - `screen.module_picture()`: where it keeps the picture of its sub modules.
- `door.voip`: a door station's standard SIP, whole, to register it with any SIP server or PBX and not
  only with the library's. Every read but the search of P2P numbers was checked on a DS-KD8003
  (V3.7.3); no write was tried on a device yet, and the log says so once for each:
  - `register(VoipAccount(server=…, number=…, password=…))` sets the account of a line, its password
    included (sent, never read nor logged), turns it on and P2P off; `user_name` is for a server that
    tells the login from the number. `wait_registered()` says whether the server took it, and
    `turn_off()` turns a line off;
  - `limits()` says what a line takes, and `AccountRefused` names the field out of it before anything is
    sent: a DS-KD8003 takes passwords of 16 characters at most, shorter than those many servers make up;
  - `lines()` reads every line; `set_p2p()`, `p2p_numbers()`, `add_p2p_number()`, `change_p2p_number()` and
    `remove_p2p_numbers()` are for calling an address without a server;
  - `codecs()`, `codec_options()` and `set_codecs()`: the sound codecs of a call, G.711 alone by default.
- Being an extension of another SIP server: `calls.register(account)`, on the `CallServer` the door
  stations call. The calls to that number ring, are answered and hang up as a door station's. It
  registers again by itself when the server was away, and `extension.state` says where it is:
  - `ExtensionAccount(server, number, password)` for Asterisk, FreePBX, VoIP Stack or any other;
  - `indoor_extension(address, password)` for a Hikvision indoor station, which keeps ringing too. Add the
    extension on it first (number 5, serial number `Q12345678`). Tested against a double, not on
    an indoor station yet;
  - `calls.send_digit(call.id, "#")` presses a key of the phone, which asks an indoor station to open the door.
- Through port 8000 (`sdk=True`), the events of an access controller as they happen. They are who was let
  through
  and how, the doors, the alarms (`AccessRecord`, with its door, reader, card, employee number and
  picture), and the events a device sends there as ISAPI describes them (`DocumentAlarm`). `hik.events`
  has both; of an `AccessRecord`, not who it was. They are read where Hikvision's SDK reads them; no device sent one yet.
- A door station without the remote door control opens its door by its video intercom
  (`remoteOpenDoor`), when `open_door()` is refused as unsupported.
- `patch_json_and_verify(unread=…)`: members a device takes and never gives back, such as a password.
- ISAPI through port 8000, the one of Hikvision's SDK, for a device that does not support it over
  HTTP: `connect(host, username, password, sdk=True)`, with the new extra `aiohikvision[sdk]`. The
  rest of the library works on it as over HTTP, snapshots, events and talking included (the port's own
  commands), but downloads and files, which raise `Unsupported`. It is Python only,
  without any file of the SDK: the traffic of the SDK was read, and tests were written until the
  library reached the same result. Reads, snapshots, motion and the alarm channel, a door opened with
  a card included, were checked on a DS-KD8003 (V3.7.3); the rest was not tried on a real device yet, and the log says so. The README
  says when to use it (update the firmware first: Hikvision no longer recommends its SDK for new
  projects) and lists what only the SDK has. `python -m aiohikvision report <address> --sdk` writes the report of such a device.
- What an intercom does through port 8000 only, with `connect(..., sdk=True)`: ringing an indoor station,
  notices, alarms, door contacts, motion, rings, its identity, talking and opening doors. In detail:
  - `hik.indoor_station.ring()` rings an indoor station, and `ring.wait()` says what the household does;
  - `hik.indoor_station.notify(title, text, picture=…)` shows a notice on its screen;
  - `hik.door_station.alarms()` tells every alarm of an intercom as it happens (SOS, smart lock, a door
    forced or left open, a ring), each card shown and each door opened, with the picture taken then.
    Each says when it happened: a DS-KD8003 also sends some of hours ago, or of the day before;
    A door opened with a card, and a card shown, carry its number in `source`, which stays out of the
    `repr`;
  - a door contact's record says whether the door opened or closed (`IntercomRecord.door_open`), as a
    DS-KV6124 (V3.9.0) sends it for each of its two inputs, without saying which. Its door comes with the
    alarm of a door forced open, a second later, as it opens only: `DoorContacts`
    (`aiohikvision.sdk.contacts`) pairs the two, and gives each opening and closing its input when it can
    be told, None when it cannot (a bounce shorter than a second, or two inputs open; aiohikvision #2);
  - `link.read_identity()` says who the device is (its serial number and the number of its type) from
    the login alone, for a device that answers no ISAPI request;
  - `hik.events` has the motion of a door station without an event stream, and its ring (`doorbell`);
    a ring of before it connected is left out;
  - `hik.door_station.talk()` and opening a door work where the device has no ISAPI request for them, as
    do the call's status and commands.
- Devices your network does not reach, through Hikvision's cloud, with the user and password of the
  Hik-Connect app. It is `CloudAccount(username, password)`, with its `devices()`, and
  `connect_cloud(account, device)`, which gives the same object as `connect()`. Reads, changes and
  snapshots work so. It needs the new extra `aiohikvision[cloud]`. **It was tested against doubles of
  the cloud only, never with a real account.** Hikvision does not document the API of the app and may
  change it: the README says what to know first.
  - `account.at(device)` is what the cloud does with a device: opening a door (`open_door()`), its
    calls (`read_call()`, `answer_call()`, `reject_call()`, `hang_up()`), `snapshot()`, `live()` (the
    same pictures `hik.camera.live()` gives), `talk()`, `cameras()`, and the alarm areas of a recorder
    (`areas`);
  - `account.messages()` tells the rings, the alarms and the devices gone as they happen;
  - `verification_code=` reads what a device with "Image and Video Encryption" sends;
    `VerificationCodeNeeded` when it is missing or wrong;
  - `CaptchaNeeded` when the login asks for one: `account.captcha()` and `account.answer_captcha(code)`.
- The way an account takes through the cloud is the third argument of `CloudAccount`, and may be
  Hik-Connect for Teams. It is
  `HikConnectApp()` by default; `HikConnectTeams(CloudRegion.…)`, the official API of Hik-Connect for
  Teams, by its appKey and secretKey, which relays XML and JSON only
  (the log says once that nobody is known to have tried it); or a class of yours that
  implements `CloudRoute`. Either keeps to five requests a second.
- `python -m aiohikvision report <serial> --cloud --username <user>` writes the report of a device
  reached through the cloud; `--cloud <region> --username <appKey>` does it with a Teams account.
- FEATURES.md and the README have hikconnect, at 100%.
- The README and FEATURES.md give a percentage for five intercom projects too, 100% each. They are
  hikvision-intercom-hass-integration, hikvision-intercom, intercom-homekit, sip-indoor-station and
  hikvision-doorbell-server, counted from their table.
  Both list the libraries apart from the projects (integrations, add-ons and servers).
- The README draws the projects as circles inside aiohikvision's: as large as the
  features each has, in the colour of what it is for (cameras, door stations, others). The README also
  shows how those projects overlap without it: none of them does it all.
- The README draws how devices differ: what most do as lines, and where each firmware the library has a
  rule for breaks them. Three devices on the same V2.2.53 behave in three ways.
  Its example prints where each rule was seen.
- The README says which devices the library reaches and by which ways in, and lists what indoor
  stations, alarm panels and the cloud do; the description on PyPI says the same.
- The README says how the library is tested: more than 4,400 tests, 100% of lines and branches. The clients
  of hikvision and hikconnect run against the same doubles as the library and its stand-ins; what the other
  projects read and write is held by tests of the library alone.
- The report of a device says how its requests got in (`signed_in`: `digest`, `sdk`, `cloud`…).
- `NotImplementedYet`: what aiohikvision does not do yet says so, instead of failing in silence.
  `aiohikvision.uncovered` lists the 846 documented writes no service implements, each with what
  it does; `device.not_yet(method, path)` raises the error for one of them and logs it once,
  with how to get it: the report of the device, an issue, a test, a device to try it on. Nothing
  is sent to the device. Those that can lose the device, its data or the access to it (a factory
  reset, a format, a firmware, the accounts) say they were left out on purpose.
- The 45 writes not implemented yet that are most likely to be asked for have their method already, in the
  service they belong to. Among them `alarm_panel.switch_siren()`, `recorder_cameras.add()`,
  `areas.add_line()`,
  `plates.import_lists()`, `network.test_mail()`… Awaiting one raises `NotImplementedYet`; what it
  takes may change once it is written. `FEATURES.md` lists them.
- A write never known to work on a real device, by us or in another project, says so in the log (a
  warning, once for each) and is sent all the same. It asks to check what the device did and to
  tell us whether it worked. `SettingSpec.tried` is False for such a setting.
- The report of a device lists what the device offers and aiohikvision cannot do yet
  (`report.not_covered`, the lines marked `+` of `python -m aiohikvision report`). To know it, it
  also reads the capabilities of the network, the analyses, the traffic, the thermal camera and
  the alarm panel.
- The README says how to help with a device aiohikvision does not cover: its report, the test of
  a beta, a device lent or donated. The device report form asks for it too.
- Issue forms next to the device report: Bug, Feature request, Confirm a device works, and Question. Bug
  is for something that should work and fails, with the debug log; Feature request for what you need, or
  what `NotImplementedYet` names; Confirm a device works also for a feature the log says was never tried.
  The README links each where it fits, in every
  language: when something does not work, below the tested devices, and in the `cgi` and `cloud` extras.
  The log's notice of a write never tried on a real device links to Confirm a device works.
- The README opens with its contents, in every language, and its sections come in a new order. It goes
  from what the library reaches and the
  first steps to the door stations, how to help, every function, the extras, the levels, why another
  project, migrating to it and how the library is tested. The examples after the first one and the tables
  of every function are folded, each under its heading. The READMEs of the other languages are in
  [assets/readme/](https://github.com/webysther/aio-hikvision/tree/main/assets/readme), and the figures
  in a folder each under assets/, with the script that draws them.
- [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md), a section per kind of device: cameras, recorders, door
  stations, indoor stations and the others. Each says what aiohikvision does with the kind, the
  reports received and what came of each, its rules and test data, and what a report would still
  tell; the index finds the section of a model by the start of its name. It opens with what is
  supported and whether it was tested (Tested: Yes, Partial or No), and the tested devices, which every
  README lists below its table of what the library reaches, the Partial ones folded: Yes for those
  Hikvision Bridge and Hikvision Virtual Indoor Station confirm in their READMEs, Partial for those whose
  answers stand in the test data. The door stations' section also says how a call is carried and why, and what was measured
  on one.
- The README says how much aiohikvision covers of what six other projects do, 100% each, in every
  language. They are pyHik, hikvision_next, hikaxpro (the AX PRO alarm panel), hikvision,
  homeassistant_hikvision and the Hikvision Doorbell add-on of Hikvision-Addons.
  [FEATURES.md](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md) has the details: each feature, what aiohikvision offers for it, and what
  it still lacks, most needed first.
- Every known code of an access control log has a name. `aiohikvision.parsers.acs_codes`
  holds an `IntEnum` per major type (`AcsAlarm`, `AcsException`, `AcsOperation`, `AcsEvent`)
  and `acs_code(major, minor)`. A frame of the access log carries its code's name in
  `extra["minor_name"]` (`face_verify_pass`), None for a code without one; its `raw_type` does
  not change, so an entry without a name of its own is still `acs_5_75`.
- The access log tells face and fingerprint passes: `AccessKind.FACE` and
  `AccessKind.FINGERPRINT`, from `access_event_of()`.
- `DeviceRejected.error_code` and `DeviceStatus.error_code`: the `errorCode` of the device's
  answer, read from XML and JSON, in decimal or hex. `aiohikvision.isapi.wire.codes` names
  each known error code (`ERROR_CODES`, `sub_status_of()`).
- `DeviceRejected.retryable`: True when the device said it is busy (`deviceBusy`, `upgrading`,
  `noMemory`), so the same request may work later.
- Five event kinds that arrived as `other`: `video_mismatch`, `bad_video`,
  `attended_baggage`, `unattended_baggage` and `recording_failure`. A disk's bad blocks,
  failure, missing format, temperature and impact (`hdBadBlock`, `severeHDFailure`,
  `diskUnformat`, `highHDTemperature`, `lowHDTemperature`, `hdImpact`) are `storage`.
- `hik.video_encryption()` and `Streaming.encryption()`: whether the device encrypts its
  video (a player then needs the stream's key). Read in JSON, else as older firmware answers
  it (`/ISAPI/Security/videoEncryption`); None for a device without the setting.
- Alarm panels (AX PRO and other security control panels): `hik.alarm_panel`, and `Device.alarm_panel` at
  level 2. A device has them when its capabilities show one (`Domain.ALARM_PANEL`), or its model
  (`DS-PWA`, `DS-PHA`) or `deviceType` names one.
  `status()` reads the whole panel at once: its partitions (armed away or stay, disarmed, in
  alarm), its zones (the detector's state, armed, bypassed,
  tampered, battery, signal), its sirens, keypads, repeaters, outputs, card readers,
  modules, key fobs and transmitters, its own batteries, mains power, networks and cloud.
  `partitions()`, `zones()`, `peripherals()`, `batteries()` and `links()` read one part each.
  The panel is reached over the device's usual link, with digest or the web session login.
- The web session login, as a device's own web page logs in. The link answers the device's
  challenge with the password hashed (SHA-256, salted when the device keeps it so), never the
  password itself, and signs every request with the session's cookie, logging in again when
  the session expires. It is used for a device that offers no HTTP authentication, or only
  Basic over plain HTTP (which raised `InsecureAuth`), and when asked for with
  `connect(session_login=True)` (an alarm panel that refuses digest). A refused login blocks
  the link as a refused digest does; a device that has digest keeps using it.
- An alarm panel can be armed, disarmed and bypassed. `hik.alarm_panel.arm_away()`, `arm_stay()` (home)
  and `disarm()` act on one partition (its id or the `Partition`) or all of
  them (no argument), with the keypad's operation code when the panel asks for one (`code=`,
  never logged); `clear_alarm()` clears a partition's alarms; `bypass()` leaves a zone (its
  id or the `Zone`) out of arming and `end_bypass()` watches it again. A refusal raises the
  panel's fault (`DeviceRejected`, `Forbidden`, `Unsupported`). No panel was tried yet.
- `aiohikvision.connect(allow_basic_over_http=True)`: a device that offers only basic authentication over
  plain HTTP, and no web session login, is sent it instead of being refused with `InsecureAuth`.
  `HikvisionClient.connect()` and `IsapiLink` take it too. It is off by
  default: the password then travels readable on the network, and a warning says so once
  per connection. Digest and the web session login still come first. RTSP is not affected:
  FFmpeg answers whatever challenge the device's RTSP makes.
- `aiohikvision.connect(rtsp_port=)`: the RTSP port to use instead of the one the device reports, for a
  device behind port forwarding or a proxy. `HikvisionClient.connect()`, `Device.from_link()` and
  `Streaming(link, rtsp_port=)` take it too.
  `camera.stream_url()`, `camera.live()` and every RTSP address use it, and the device's own
  port is no longer asked for.
- The custom text a camera writes over its picture can be read and changed. `camera.text_overlays()` lists
  them
  (`TextOverlay`: id, whether it shows, its text, its position), and
  `camera.set_text_overlay(overlay, text=, enabled=)` changes one, writing only what changes
  and reading it back (nothing is written when nothing changes). On level 2:
  `device.image.text_overlays()` and `set_text_overlay()`.
- Thermometry on and off: `Detection.THERMOMETRY` works with `camera.detections()` and
  `camera.switch()`, asked only of devices whose capabilities say they measure temperature.
- `camera.set_image()` and `Settings.write()` make room for a change: when a camera refuses it because
  another feature is on, they switch off what the camera names and try again. Such features are WDR
  against BLC and HLC, and HLC against WDR and defog. They return what else they changed
  (`{"HLC/enabled": "false"}`, or the setting keys `("hlc",)`). `ImageConflict` is raised
  when that is not enough. Choosing a BLC or HLC mode, or an image-flip direction, switches
  that feature on or off with it when the camera shows them as one control.
- Detections that exclude each other: `camera.switch()` raises `DetectionExcluded`, which names them and
  their channels, instead of switching on a detection that others keep from running. Before switching on a
  detection that is off, it asks the camera which detections that are on keep it from running (motion
  against line crossing, intrusion and scene change, on the cameras that cannot run them together), and
  writes nothing when there are some. `camera.exclusions()` asks alone and returns `DetectionExclusion`
  values. Only
  cameras whose capabilities say they answer (`isSupportGetmutexFuncErrMsg`) are asked; a
  camera that does not answer is switched as before.
- `camera.analysis()` (`Detections.analysis()`): the kind of analysis a camera runs, on the cameras that
  run one at a time. It is one of those it can run (`Analysis`, with the names the camera gives
  them: `smart`, `facesnap`…). When such a camera lacks a detection of the picture's analysis
  (line crossing, intrusion, regions, scene change, faces), or refuses to switch it on, the error
  says which kind it runs. It is only read: change it on the camera's web page. The report of a
  device reads it too.
- `SettingCapability.step` and `ImageSetting.step`: how far apart the numbers a setting takes are,
  when the device says so (a motion sensitivity of 0, 20, 40… to 100); 1 otherwise. A number in
  between is sent as before.
- Older cameras without ISAPI, which have Hikvision's CGI instead (the same resources without
  `/ISAPI` in front), with the new extra `aiohikvision[cgi]`. There is nothing to turn on: when
  `/ISAPI/System/deviceInfo` is missing and `/System/deviceInfo` answers, the link speaks CGI from
  then on; the log, `hik.device.link.cgi` and the device's summary say so. Such a camera connects (was
  `NotIsapi` or `Unsupported`), and the methods of any other camera work on what it has:
  - who it is, its clock, its log, its disks, restarting it, its network and its protocols;
  - its streams, snapshots and RTSP address, also on a camera that numbers its streams `1` and `2`
    (they are `101` and `102` here), and the settings of each stream;
  - the settings of its picture, the date, name and texts written over it, its privacy mask;
  - its motion detection, the regions it looks in (`Area.excluded` tells those taken out of the
    others) and their sensitivity; tampering; the week each detection is armed in; its events;
  - its recording schedule, as that of the track `101`;
  - moving it, its presets, patrols, focus, iris and auxiliaries; its inputs and outputs; its speaker.

  What ISAPI added later is missing: the smart detections, the search of the recordings. It was
  tested against doubles only, not on a camera yet, and the log says so the first time something is
  changed (but for the switch of the motion detection, which the project hikvision has long sent).
  In the betas of 0.3 `hik.device.link.cgi` was `hik.device.link.legacy_paths`, and these cameras
  had their motion detection only.
- The README says what to know before using `cgi`, why a library supports something this old, and
  draws how Hikvision's APIs follow each other: PSIA, then the SDK and CGI, now ISAPI. PSIA is not
  supported: open an issue if your camera has nothing newer.
- `hik.events.off_after` sets when an event the device stopped posting turns off, for every
  event or per event: a mapping keyed by `EventSource`, event type (`vmd`) or kind
  (`motion`). Other events keep 5 seconds.
- Indoor stations: `hik.indoor_station` (`IndoorStation`; on level 2 `device.indoor`, `Indoor`) reads and
  sets the scene, the alarm and the relays, and answers, rejects and hangs up its calls. The scene
  (`Scene`) is at home, out, asleep or custom; it arms and disarms the alarm and reads whether it is
  armed, and reads and switches the relays (`Relay`, numbered from 0). A device is an indoor
  station when its capabilities show scenes or an alarm armed from afar
  (`Domain.INDOOR_STATION`, `Kind.INDOOR_STATION`). Not tried on an indoor station yet.
- `CallCommand` and `aiohikvision.services.intercom.call_signal`: the commands a device's
  calls take, and sending one (`callSignal`).
- The intercom alarms of the access log have their own `AccessKind`: `DURESS` (hijacking),
  `PANIC_BUTTON`, `FIRE_INPUT`, `FIRE_BUTTON`, `MODULE_TAMPER` and `CARD_FAILURES`.
  `access_event_of()` also reads the alert stream's access controller events, whose frames
  carry `extra["major"]`, `["minor"]` and `["door"]`.
- `device.indoor.open_door(door=1)` (level 2): an indoor station opens a door of the door
  station linked to it. Not tried on an indoor station yet.
- `Disk.path`: the folder a NAS shares (`hik.disks()`), None for a disk of the device.
- Twenty more access control codes have a name. They are a face together with a fingerprint, card or
  password (`AccessKind.FACE` when it opened the door), a person compared with their ID card,
  no living face detected, and others.
- New services of a device, at level 2 (`hik.device`), listed below. What a DS-KD8003 has of
  them was read on one (its overlays, motion area and week, system, accounts, log, network, card
  reader and the limits of its people's plans); no write was tried on a device yet, nor anything
  of the other devices. A device without the resource answers None or an empty list, and a write
  to it raises `Unsupported`.
- `device.ptz` does the whole PTZ (`aiohikvision.services.ptz.Ptz`): patrols, positions, moves, focus and
  iris, presets, the wiper, light, fan and heater, the control lock and tracking. That is patrols (list,
  state,
  start, pause, stop), where the camera looks (`position()`) and turning to a position
  (`move_to()`), centring and zooming on a rectangle (`position_3d()`), moves the camera ends by
  itself (`momentary()`), auto pan, focus and iris each with its stop, one-touch focus, presets
  stored and removed, the wiper, light, fan and heater, the control lock, and the tracking of
  what moves. `features()` tells what a channel says it can do. `device.relayed_ptz` is the same
  for the cameras a recorder relays.
- `device.areas` reads and changes the regions and lines of the detections, the privacy masks, the regions
  of interest, and where motion is looked for (a grid or a polygon). The detections are intrusion, line
  crossing, region entrance, region exiting and loitering. `device.schedules` reads and writes the week in
  which each detection is armed (26 detections).
- `device.overlays`: how and where the date and the channel's name are written over the picture.
- 87 more settings of a camera's picture, each offered only when the camera describes it. They are
  corridor mode, gamma, HDR, slow shutter, dark and bright enhancement, contrast and detail
  enhancement, iris, focus, lens correction, capture mode, e-PTZ, thermal palettes, JPEG size and
  the details of noise reduction, exposure and supplement light. A section a camera names only by
  a flag (`isSupportHdr`) is read from its own resource. `PICTURE_SOURCES` of
  `aiohikvision.services.settings` adds the mounting scenario, target enhancement and e-PTZ
  tracking, and `services.settings.temperature_range` the limits of a thermal picture.
- `device.recorder`: what each track records and when, what is recorded now and what prevents it,
  recording by hand, and locking a recording so that it is not overwritten. The tracks are `tracks()`,
  `set_schedule()` and `change()`, what is recorded `states()`, and recording by hand `start()` and
  `stop()`.
- `device.storage` tells the health of the disks, starts a SMART test, and gives each disk's details, the
  storage mode, the channels' quotas, the SSDs and how the device writes on its disks. The health is
  `smart()` and `sector_test()`, and disks can be let sleep.
- `device.recorder_cameras`: whether a recorder reaches each camera and why not, who each camera
  is, and the cameras it finds on its network.
- `device.plans`, the plans of an access controller or a door station: the week plans, holiday plans,
  holiday groups and templates of its doors, its people and its card readers. Those of the doors follow
  the lock, stay open or stay closed, and those of the card readers say what each asks for; it also says
  which template a door or a reader follows, and `weekly()` makes the periods of a week. Anti-passback,
  interlocked doors, whether a
  door needs the cards of several people, and the groups of those people too.
- `device.biometrics`: the fingerprints and faces of the persons of a door station or an access
  controller, read, set and removed one person and one item at a time. It also captures a card,
  a finger or a face at the reader, with its progress. Templates, pictures and card numbers never
  appear in a `repr`, a log or an error.
- `device.readers`: what each card reader reads, its buzzer, NFC, the kinds of card taken, QR
  codes, mask detection, Wiegand, the secure door control unit and OSDP readers. Twenty settings
  of a card reader (`reader_*`) join those of a door station, when the device offers them.
- `device.system` sets the clock, the time zone and the time servers, the weekly restart, the
  hardware switches (infrared light, indicator LED, defogging…) and the language. It reads the
  serial ports, whether a newer firmware is offered and how far an upgrade is; it never starts
  one.
- `device.logs`, the log a device keeps: `entries(start, end)` yields its entries page by page, by major
  and minor type. Each comes with what its type means, the alarms of a video intercom (the SOS
  key, the smart lock) and how its door was opened. `server()` and `set_server()` read and change
  where it is sent.
- `device.accounts` reads the accounts' names and levels, who is logged in, the addresses locked
  out and when they are. It reads no password and writes nothing.
- `device.network`, read only: the interfaces, bonds, Wi-Fi, mobile network, Hik-Connect, dynamic DNS,
  UPnP, the SIP lines, FTP, e-mail, SSH, telnet and SNMP, all at once with `overview()`. That is the
  interfaces (addresses, MAC address, DHCP, link), the ports the router has open by UPnP, the FTP and
  e-mail settings, and whether SSH, telnet and SNMP are on. `access_points()` lists the Wi-Fi networks in
  reach and `bandwidth()` what is
  received and sent now. Passwords, keys, verification codes and community strings are never
  kept.
- People counting, queues and heat maps: `device.counting`, `device.queues` and `device.heat_map`, with
  their switches and settings. `device.counting` tells the people who entered, left and passed, today or
  over a day, week, month or year; `device.queues` how many people queued and how long they waited;
  `device.heat_map` its values and picture.
- `device.thermal`, for a device whose capabilities show a thermal camera (`Domain.THERMAL`): its
  temperatures, its measuring rules and their alarms, and fire, smoke and ship detection. It reads the
  temperatures each rule measures, now, as they come or before, and a picture with the raw temperature of
  each pixel; and has the measuring rules and their alarms, fire and smoke detection,
  burn prevention, picture in picture, people screening and ship detection. Every model says the
  unit of its temperatures, and nothing is converted.
- `device.faces`, the face libraries of cameras and recorders: the libraries and their persons, which
  faces a channel compares, and the faces recorded. It lists, makes, renames and removes a library,
  searches its faces by page, by name or by a picture, adds a person (`FacePerson`) with a JPEG, changes
  who they are, removes one; says whether a channel compares the faces it sees, with which libraries and
  from what similarity; and gives the faces recorded between two times. Removing a
  library removes its faces.
- `device.plates`, number plates and barrier gates: allow and block lists, the pictures of vehicles, the
  plate in front of the camera now, how plates are read, and the gates. It has the plates on a camera's
  allow and block
  lists and their export as a spreadsheet, the pictures of vehicles kept in a period, the plate
  in front of the camera now, how a channel reads plates, and `command_gate()`, which opens,
  closes, stops, locks or unlocks a gate.
- `device.alarm_panel_config`: the configuration of an alarm
  panel. Zones, detectors, partitions with their delays and automatic times, sirens, outputs,
  keypads, card readers, remote controls, cards and users (names and permissions, never a code,
  password or card number), the schedules, the panel's options and its log; `arm_progress()` says
  which faults kept a partition from being armed. Everyday settings can be changed and are read
  back: names, delays, the chime, a siren's volume, duration, LED and arming beep, the panel's
  volume and voice, the hour it arms by itself, and what is in use. Some of them make a panel
  protect less: their docstrings say so.
- `FeedFrame.document`: the whole document of an event, for the parsers of what its fields leave out. They
  are `parse_plate_alert()` (`parsers.plates`), `parse_face_alert()` (`parsers.faces`),
  `parse_counting_alert()`, `parse_queue_alert()` and `parse_heat_map_alert()`
  (`parsers.counting`) and `parse_alert()` (`parsers.thermal`). It is left out of the `repr`.
- 34 event kinds that arrived as `other` have a name of their own. They are `loitering`, `gathering`,
  `fast_moving`, `running`,
  `parking`, `absence`, `overstay`, `people_number`, `people_counting`, `crowd_density`, `queue`,
  `violent_motion`, `fall`, `person`, `mixed_target`, `stranger`, `frequent_person`,
  `rare_person`, `no_mask`, `hard_hat`, `phone_use`, `reverse_entry`, `fire`, `smoke`,
  `fire_lane`, `ship`, `vibration`, `traffic_incident`, `traffic_violation`, `high_temperature`,
  `power`, `battery`, `certificate` and `data_usage`. More spellings of the kinds there were are
  known too (`TMA`, `TMPA` and `TDA` are `thermometry`, `alarmResult` is `face`,
  `vehicleMatchResult` is `anpr`, `recordException` is `recording_failure`…). `source.type` does
  not change.
- Five more event kinds that devices list or notify: `wireless_sensor`, `call_for_help`, `thrown_object`,
  `ebike_in_elevator` and `video_quality`. `wireless_sensor` (`WLSensor`) and `call_for_help` (`callhelp`)
  are of a wireless-alarm camera, `thrown_object` is `objectsThrownDetection`, `ebike_in_elevator` is
  `ebikeEnterElevator`, and `video_quality` is what a camera's diagnosis of its own
  picture finds (`luma`, `chroma`, `snow`, `freeze`, `sigLose`, `ICR`, `protectiveFilm`…). A recorder's
  `softIO`, an alarm input set off in software, is `io`. Those whose meaning is not known stay `other`
  (`channelOccupy`, `ChannelPassingEvent`), as do `temperatureIntervalMeasurement`, data sent at
  intervals, and `Unkown`, which an iDS-7616NXI-I2/X(C) sends for a face recognition.
- The types of a device's log have names: `aiohikvision.parsers.log_types` holds the minor types
  of each major type (`LOG_TYPES`), and `log_name()` says what a `metaId` means.
- The error codes numbered by functional module: `MODULE_ERRORS`, `module_of()` and
  `meaning_of()` in `aiohikvision.isapi.wire.codes`. The exceptions raised do not change.
- `aiohikvision.rtsp.status`: the status codes of RTSP and what each says.
- `IsapiLink.call(waits_for_someone=True)`: a command that only waits for a person (a finger on
  the reader) gives up its turn once the device has it, so that a door still opens meanwhile.
- An alarm panel's zones say what their detectors tell besides their state, as AX PRO users posted it
  (hikaxpro_hacs #178, a DS-PWA64-L-WE on V1.2.9; #45, #80). They say whether a door or window contact is
  `open`,
  and whether a contact with a shock and tilt sensor feels a `shock` or is tilted (`tilt`); the
  `humidity` of a temperature and humidity sensor; whether a water leak detector finds water
  (`water_alarm`); the zone's `partition`; whether its detector is covered (`masked`), talks by radio
  (`wireless`) and goes through a repeater (`via_repeater`). Each is None when the panel does not
  say it.

### Changed

- **License: MIT, all of it** (it was MIT with parts under the Apache License 2.0). Those parts
  are MIT now with their author's permission, or were written again, and the packages no longer carry
  the text of that license. A file adapted from another project names its author at the top. Nothing
  changes in the API.
- For packagers: the source distribution holds the library, its README, changelog and license. The tests
  stay in the repository, which they need (its docs, READMEs and scripts). The wheel is unchanged.
- The `video` and `webrtc` extras pin aiortc 1.17.2 (it was 1.17.0): with cryptography 51, of December 2026,
  the WebRTC connections of 1.17.0 never open.
- `Streaming.snapshot(width=, height=)` no longer fails on a camera that refuses the size: it is
  asked again without one and gives the picture at its own size. A DS-KD8003 (V3.7.3) takes
  704x576, 1280x720 and 1920x1080, and answers 640x360 with 404. A recorder's channel that
  answers something else than a JPEG is asked for its camera's relayed picture, as one that
  refuses already was.
- The JSON documents of alarm panels, access plans, card readers, fingerprints, faces, people counts,
  thermal cameras and mobile networks are read the same way whatever type a device writes a value in. A
  flag is read as `true`, `"true"` or `1`, a number as itself or as text. Some of
  these left the field unknown.
- Once digest has worked on a connection, it is never left for a weaker scheme, even when
  another scheme worked before it.
- An image setting whose section has no resource of its own, or whose section resource is
  refused, is written in the channel's whole image document instead of raising
  `Unsupported`.
- `Camera.set_image()`, `Image.set()`, `Settings.write()` and `Intercom.write_setting()`
  return what else changed (they returned `None`).
- An indoor station is no longer read as a door station: `hik.kind` is `indoor_station`, and
  `hik.door_station` is None for it.
- Switching something the device does not have (an unknown holiday, a document without an
  `enabled` element) raises `Unsupported`; it wrote the document back unchanged.
- The report of a device (`python -m aiohikvision report`, `device.report()`) also reads
  `/ISAPI/Image/channels/1`, its `supplementLight` and `/ISAPI/Event/triggersCap`. The first two are where
  the picture's settings are read from, and the events fall back on the last when the list of triggers
  fails.
- The report also reads `/ISAPI/AccessControl/AcsEvent/capabilities`, which says the searches of the
  access log a firmware takes; the log itself stays out of it (aiohikvision #2).
- A model and firmware no rule knows is no longer a line of the report marked `!`, as if something were
  missing. The command says plainly that the behaviours are the defaults, as nothing special was needed
  so far, and `report.unknown` leaves it out (each behaviour still says it was decided by `default`).
- How the report covers each domain now says what serves it on that device. Events, IO and two-way audio
  are `service` on a camera or a recorder (its speaker's volumes are settings), where they said
  `door_station` on every device; on an indoor station its calls and relays are `indoor_station`, and
  access control is `service` on any device but a door station. The debug log of a connection says the same.

### Removed

- The stand-ins for pyHik and hikaxpro (`aiohikvision.shim.pyhik`, `aiohikvision.shim.hikaxpro`), which only
  betas of 0.3.0 had. The library still does all that both do, by its own API: `hik.events` and
  `hik.cameras` for pyHik, `hik.alarm_panel` for hikaxpro. The extra `shim` no longer installs xmltodict.
- `aiohikvision.services.scrambling`, deprecated since 0.2.6: import
  `aiohikvision.services.crypto`, which has the same names, and install `aiohikvision[crypto]`.
- `docs/DEVICE_FINDINGS.md` and the two ADRs of the door station's calls (`docs/ADR-0001-hybrid-call.md`,
  `docs/ADR-0002-door-sound-over-sip.md`). What users need of them is now in
  [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip), the full measurements are kept outside
  the repository. `docs/coverage.md` is now [FEATURES.md](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md), and `docs/devices/` is
  DEVICES.md.
- The migration guides (`docs/migration/`). The `shim` extra takes their place for the libraries; for the
  projects nobody maintains, the README and FEATURES.md name the integration to move to.
  What each intercom project does, and what aiohikvision has for it, is now a table of
  [the features](https://github.com/webysther/aio-hikvision/blob/main/FEATURES.md#the-intercom-projects).

### Fixed

- A search of the access log the device refuses naming its minor is tried again in other forms. First
  without a period, then for the major alone (the library keeps the minor), and the form that works is
  kept for the connection. Through port 8000, a DS-KV6124 (V3.9.0) refused so
  `door.access_log.door_states()` (aiohikvision #2).
- The report of a device (and every log line that masks the account) no longer masks a secret that says
  nothing: shorter than three characters, or zeros and separators alone. A DS-PWA48-E-WB (V1.2.9) that
  gave its MAC address as `0` had every 0 of its report masked, the date of its firmware too
  (`build 24**REDACTED**621`). A secret is still masked wherever it appears, glued to other characters
  too (a serial in a file name, a token in a URL); in a report, though, no longer inside the name of an
  XML element or attribute, or of a JSON key, that it is only part of: an account called `operator` cut
  the element `<operatorKeypadPassword>` of an alarm panel's documents. A log line still masks it
  everywhere.
- Only an alarm panel has `hik.alarm_panel` (and `device.alarm_panel`, `device.alarm_panel_config`). A
  device whose capabilities are missing (none sent, or only CGI) had one whatever it was, a recorder, a
  camera, a door or an indoor station, an access terminal. A panel is one whose capabilities show the
  security control (`isSupportSecurityCP`), or whose model starts with `DS-PWA` or `DS-PHA` or whose
  `deviceType` is `PWA` or `PHA`, as the AX PRO, the AX Hub and a DS-PHA20-P write theirs: those keep it
  without capabilities.
- A camera whose `/ISAPI/Event/triggers` fails (HTTP 500) and that has no `/ISAPI/Event/triggersCap` has
  events again. They are those its video channels advertise (`/ISAPI/Event/channels/capabilities`), each
  trigger
  then read alone to keep only those it notifies (one it refuses still counts, as before for the other
  channels of a camera), or else those of the list cameras served before ISAPI, `/Event/triggers`. It had
  none at all, as hikvision_next and pyHik users saw on a DS-2CD1047G3H-LIU (V5.11.0), a DS-2CD2347G3-LIY
  (V5.8.13), a DS-2CD2386G2-I and a DS-2CV2046G0-IDW, among others. Only read: nothing is written. A
  recorder, whose channels may be dozens, has no trigger read alone: only the list of before ISAPI.
- The time of an event whose UTC offset has an hour of one digit (`2017-03-21T11:51:39-6:00`, from an
  LTN8716T-HT recorder) is read. `device_time` was None, so its replayed backlog was taken for live events
  and the device's clock was never learnt.
- The keep-alive of a DS-KB6003-WIP video doorbell (V1.4.62), an inactive event of type `other` described
  as `Heartbeat`, is a heartbeat: it was handed on as an event.
- `hik.kind` reads who a device says it is beyond its `deviceType`, which older firmwares write wrong:
  more indoor stations, intercoms and recorders are taken for what they are. In detail:
  - an indoor station that says `VIS` as a door station does, with a `subDeviceType` of `indoor` (a
    DS-KH6320-WTE1 on V2.2.100, an SMA-VIPTS1-700407) or a model that starts with `DS-KH` (a
    DS-KH9310-WTE1(B) on V2.2.36), is an indoor station: it has `hik.indoor_station`, and no longer a
    `hik.door_station` that offered its 100 doors;
  - a DS-KH indoor station that says `DVR` (a DS-KH6320-WTE1 on V2.2.24, a DS-KH8350-WTE1 on V2.1.20) is an
    indoor station, no longer a recorder;
  - an intercom that says `Talkback` (a DS-KD8003-IME1 on V2.0.8) or `EmbeddedNetVIS` (a DS-KB6403-WIP, a
    DS-KB8112-IM; a DS-KH8301-WT, an indoor station) is a door or an indoor station, no longer other, and
    its door station is read though its intercom says nothing of itself;
  - a recorder that says `IPC` (a DS-7616NI-E2/16P on V3.4.96, a DS-7108HQHI-K1, an iDS-7208HUHI-M1/S) is a
    recorder, by the IP cameras it reaches (`inputProxyNums`) or by its model (`DS-7`, `DS-8`, `DS-9`,
    `iDS-7`, `iDS-9`, `HWN-`, `NVR-`, `ERI-K`), no longer a camera.

  `Kind.of()` takes the `model` and `sub_type` for it, and `Kind.of_identity()` an `Identity`. A door station
  that says `VIS` is a door station as before.
- The doors of a door station never include a door 0, and the remote door control of an indoor station
  gives door 1 alone. Its 0 to 99 (with its `controlType`, as it opens a door of the door station it
  watches or calls) numbers the doors of any door station, none of its own, and made 100 doors.
- A call command the device refuses as having no call (`noRequest`) raises `NoCall`, a `DeviceRejected`: it
  was a `DeviceRejected` like any other refusal. So do `answer_call()`, `reject_call()` and `hang_up()` of
  an indoor station, and of a device of the Hik-Connect app reached by ISAPI. Most often nothing rings, as
  when a DS-KH6320-WTE1 is told to hang up; but a DS-KH8520 not registered with Hik-Connect answers the same
  to `answer_call()` while a call rings.
- A write a device refuses with `invalidOperation` (a DS-KV6113 told to hang up out of a call) no longer
  makes its path one the device lacks. An optional read of it answered None from then on, without asking.
- A camera whose `/ISAPI/Streaming/channels` numbers its streams 1 and 2 has them, as 101 and 102: a
  DS-2CD2132F-IS (V5.2.5) lists them so, and had no stream at all (hikvision_next #159).
- A device that writes the namespace of a document without quotes
  (`xmlns=http://www.isapi.org/ver20/XMLSchema`) is read. A DS-K1T342MFWX access terminal (V3.16.1) does,
  and `connect()` failed with `NotIsapi` (Hikvision-Addons #148). Only the attributes of the first element
  are put in quotes, and the document is parsed as safely as any other.
- A notification posted to a notification host whose header values end in a space, as a DS-2CD2132F-IS
  (V5.2.5) writes them, is read: `hik.events.push()` found no boundary in `boundary=… ` and no event.
- A sound codec the device says it does not know is the new `AudioCodec.UNKNOWN`, and the report no longer
  lists it as a codec the library does not recognise. It is `UNKOWN`, so spelt by a DS-7608NI-K2 on
  V4.32.115 and a DS-7608NI-K1/8P on V4.75.206 for the cameras they relay.
- An alarm panel's key fobs (`PeripheralKind.REMOTE`, with their battery) and transmitters
  (`PeripheralKind.TRANSMITTER`) are among its peripherals. The betas of 0.3.0 left them out of
  `status()` and `peripherals()`, so a key fob's low battery went unseen.
- The limits of the supplement light are found where a DS-2CD2347G3-LIS2UY/SL (V5.11.1) keeps them: a
  limit per light mode, each in the block of its mode, all in the same document whatever the mode on. The
  betas of 0.3.0 looked only directly under `SupplementLight`, so that camera had none.
  `white_light_brightness_limit` is the white light mode's (`colorVuWhiteLightModeCfg`),
  `ir_light_brightness_limit` the infrared mode's (`IrLightModeCfg`), each then as documented; the new
  `smart_white_light_brightness_limit` and `smart_ir_light_brightness_limit` are the smart mode's
  (`eventIntelligence`). Each is read and written in its own block, so changing one mode's limit leaves the
  others as they were. Its user read and wrote them: a limit is what dims the light while
  `light_brightness_control` is `auto`, the brightness while it is `manual`. All four are offered whatever
  the mode and the control, shown from the start (`enabled_default`) as the brightness is, and the log no
  longer says they were never tried.
- The brightness of the supplement light is that of the mode it lights in, as the limits are. On the same
  camera, `white_light_brightness` and `ir_light_brightness` read the smart mode's block first, so they
  showed and changed the smart mode's brightness in every mode. They are now the white light's and the
  infrared's modes' (`whiteLightBrightness` and `irLightBrightness`, directly under `SupplementLight`), and the
  new `smart_white_light_brightness` and `smart_ir_light_brightness` are the smart mode's (in
  `EventIntelligenceModeCfg`), shown from the start. Its user set each mode apart in the camera's web page and
  read them back (aiohikvision #1).
- `light_brightness_control` is written in both elements that camera holds it in
  (`mixedLightBrightnessRegulatMode` and the smart mode's `brightnessRegulatMode`), as its web page does. A
  change wrote only the first one found and left the other as it was.
- An event stream that worked and that the device ends is no longer told as a drop while it is opened again:
  `hik.events.connected` turns off only when the reconnect fails. Some devices end it from time to time, and
  their entities were unavailable for five seconds each time. A subscription (`device.events.subscribe()`, and
  `hik.events` of a DS-KV6124) goes on telling it, and that it is back: another is asked for only after three
  heartbeats, and what happens meanwhile is never sent, so read the states again then. 0.3.0b8 did not tell it.
- `hik.events.fault` is `Unsupported` for a device known to have no event stream, as for one that turns out to
  have none: it was None, as if the stream were fine.
- A detection that names no target says none (`EventState.target`), instead of the target of the detection
  before.
- `device.events` and `hik.events` are there for a door station or an access controller whose capabilities
  show no events (`EventCap`): its doors and calls imply them, so the device is asked. They were None, though
  it may send them by its alert stream or a subscription.
- The access log of a device that lists its oldest entry first is read to its very first entry. The last
  few were skipped: an event could be lost after a busy moment, and a door's state be unknown.
- The access log of a device that does not number its entries, as a DS-KD8003, no longer loses an entry
  written in the same second as the last one read. It lost the door opening right after its card, for one.
  Entries of one
  second now come in the order of the log, where a door opened and closed was told closed, then opened.
- Through port 8000, the log no longer says that a POST was never tried on a real device: a DS-KD8003
  (V3.7.3) answered the searches of its access log. It still says so of a PUT and a DELETE.
- `cloud.talk()` closed as it opens ends: whoever read its sound waited forever.
- A door or a call of another channel than the first goes to that channel through the Hik-Connect cloud.
- A device busy for a moment as it connects (HTTP 503) no longer loses part of itself until the next
  connection, without an error. A recorder could have one camera of its six, or no event, and a camera
  be taken for one of before ISAPI. Who it is, what it can do, its streams and its events are asked for
  again, for 3.5 seconds at most. One that stays busy raises `DeviceRejected`, with `retryable` true:
  connect again later. Anything else a device may lack is asked for once more.
- A picture refused by a busy device (HTTP 503), as while it takes one for another client, is asked for
  once more.
- `VoipLine.number` and `VoipLine.user_name` were swapped: the number is what the line registers as (the
  **Number** of the web page), the user name what it logs in with (**Register User Name**). Nothing
  changes for a line whose two are the same.
- `aiohikvision.services.crypto` without its extra raises `MissingExtra`, which says to install
  `aiohikvision[crypto]`, as the other parts do; it raised `ModuleNotFoundError`.
- An optional JSON document a device fails to give (HTTP 400, 500 or 501) is taken as missing, as an
  XML one was: one failing path no longer takes `read_settings()` of a door station down.
- A door station whose capabilities show neither `isSupportSnapshot` nor `VideoCap` now has its streaming
  service (`device.streaming`) and its camera. The camera is `hik.camera`, with the streams
  `/ISAPI/Streaming/channels` lists; its calls imply streaming, so the domain is unknown
  rather than absent, and the device is asked. A door station that lists no streams has no
  camera; other devices are unchanged.
- The states of the alarm inputs and relay outputs are read from the device's list in one
  request: the list names each port in `ioPortID`, which was not read, so every port was
  asked for one by one.
- The alert stream keeps reading after a part whose `Content-Length` was counted too long (a VDM10's
  access events). It resynchronises at the next boundary instead of stalling,
  and the event's JSON is read without the bytes it took.
- `hik.device.system.set_holiday()` did nothing, silently, on the recorders that write
  `<enabled opt="true,false">`.
- `hik.events.sources` leaves fewer events out: a scene change the camera has but does not
  list among its triggers, and the events of a camera's second and later channels, are asked
  for on their own. A trigger that names its channel only in its id (`VMD-2`) belongs to that
  channel, no longer to the first.
- The video loss of a recorder's IP camera is read and switched at the recorder's path for
  its cameras.
- `VMDHumanVehicle` is a motion event (it was `other`).
- A document whose own `enabled` holds another word than `true` or `false` is no longer
  switched by turning on the first region inside it: `Unsupported` is raised instead.
- A line nobody drew, which recorders write with both ends in one corner, no longer counts as an
  area (`DetectionState.area_defined`).
- A flag a device keeps as text in a JSON document (`"true"`) is written as text and read back
  without a false `VerifyMismatch`.
- The line crossing and intrusion of a camera that names them `LineDetectTriggerCap` and
  `FiledDetectTriggerCap` have their own event types. They are those of the alerts they stand for
  (`linedetection`, `fielddetection`).

## [0.2.11] - 2026-12-11

### Fixed

- `ensure_center` adds the center linkage to a trigger whose notification list has a namespace
  prefix (`<hik:EventTriggerNotificationList>`) or is an empty element written with a space
  or attributes (`<EventTriggerNotificationList />`): it said no change was needed and added
  none. The entry takes the list's prefix, so it lands in its namespace.
- `AccessLog.poll` and `AccessLog.latest` no longer search one page more than they read once
  they reach `MAX_PAGES`: a poll of a long backlog made 11 searches for 10 pages.

## [0.2.10] - 2026-12-11

### Added

- `Transport(on_dropped=)`: called with the address of each datagram dropped because its
  host is not among `allowed_hosts`. A door station behind a router that translates its
  address (NAT, as between two subnets) arrives from the router's, and was only told in
  the debug log: an integration can now say so, and where it came from.
- `DoorStation.set_door_password(name, code, lock=, alias=)`: sets a public door password
  (`public1` to `public16`, 4 to 6 digits, the lock it opens and a name), read back
  (`VerifyMismatch` naming only the element that did not stick); the code is never logged nor
  put in an error. One already set raises `ValueError`: remove it first, since changing it
  wants its old code. `DoorStation.remove_door_passwords(*names)` removes them, signed with
  the account's password as the door station's web page asks for it. Measured on a
  DS-KD8003: public1 to public3 are the numbers 5 to 7 and public4 to public16 are 9 to 21, so
  the Hikvision-Addons add-on's public N as N + 5 writes the next one from public1 on.

### Fixed

- `DoorPassword.lock_ids` holds the numbers of the locks a password opens, as the door station
  reads them back (`1`, `2`); a 0 is no longer listed as a lock.

## [0.2.9] - 2026-12-11

Thanks to Fabio Pergola (@pergolafabio), whose
[Hikvision-Addons](https://github.com/pergolafabio/Hikvision-Addons) add-on and years of
findings shared in the Home Assistant forum mapped what Hikvision's door and indoor stations
answer, and who released it under the MIT license so that its work can live on here. The
persons, cards, door passwords and caller of this release follow what the add-on reads and
writes.

### Added

- The persons a door station lets in and their cards, `DoorStation.people` (`People`):
  `persons()` and `person(employee_no)`, `cards()` (all, or a person's) and `card(card_no)`
  (whose a card is), each search read a page at a time to its end. A `Person` has their
  doors, when they may open them (`Validity`, None for at all times), room, floor, call
  numbers, how many cards, fingerprints and faces, and whether they have a password of their
  own; the password itself, which the door station gives back in clear, never leaves the
  library, and names and card numbers stay out of the `repr` of `Person` and `Card`.
- Writing them, each read back (`VerifyMismatch` naming only the element that did not
  stick): `set_person()` adds a person or changes one, keeping what it is not asked to change
  (room, call numbers, their password); `remove_person()` removes a person and their cards;
  `add_card()`, `remove_card()` and `remove_cards()`. A number or name the door station would
  not take, no door, or a period that ends before it begins raise `ValueError` before
  anything is sent. These are the documents the Hikvision-Addons add-on writes; on the door
  stations measured here they were only read.
- `DoorStation.read_door_passwords()`: which of its door passwords are set (16 public ones,
  engineering, arming, duress…), with the name a person gave each and its locks. The door
  station never gives a password back.
- `DoorStation.read_caller()`: the device of the call, in the numbering of a building's
  intercom (building, unit, floor, zone, device number and type), and where the call stands
  (`CallerInfo`).

## [0.2.8] - 2026-12-11

### Fixed

- `CallServer` takes an INVITE that a door station sends again, when our answer to it was
  lost on the way (UDP), for the call it already is: a ringing call hears its 180 again and
  stays the same call. It took it for a second call of the same door and refused it with
  486, and aiosipua's later ACK, BYE and CANCEL of that call reached the refused INVITE.

### Changed

- `DoorStation.call_status()` says what it cannot tell: `ON_CALL` is not "answered" (an
  unanswered ring becomes a call while the visitor leaves a message), and a door can stay
  `IDLE` while it rings an indoor station; SIP (`CallServer`) tells both.
- The guide for the intercom projects (`docs/migration/intercom-projects.md`) is up to date
  with 0.2.7: what each project relies on that the library now has (reboot, call buttons,
  button backlight, door modes, call times, the counts of persons and cards, the identity's
  locks and sub type, notification hosts), where each finding stands, and examples that
  start from `aiohikvision.connect()` and `hik.door_station`, checked by mypy.

## [0.2.7] - 2026-12-11

### Added

- The name of each door of a door station as a setting, `door_name` (its `doorName`, "Door1"
  and "Door2" from the factory), offered by `DoorStation.read_settings()` beside the open
  time and written the same way, read back. Its length is the one the door's capabilities
  give: 1 to 32 characters on a DS-KD8003 (V3.7.3), and so when they give none.
  `DoorStationInfo.door_names` still holds the names read on connecting.
- `SettingKind.TEXT`: a setting that is a text, whose capability's `minimum` and `maximum`
  are its length. `Setting.written` takes a `str` and writes it without the spaces around
  it; one shorter or longer raises `ValueError`, and nothing is sent.

### Fixed

- `patch_and_verify` reads back a value holding `&`, `<`, `>` or quotes as it was written:
  it compared the escaped text of the document, so it raised `VerifyMismatch` although the
  device kept the value.

## [0.2.6] - 2026-12-07

### Added

- `DoorStation.read_overview()`: what the home page of a door station's web page shows, as an
  `Overview`. Its persons, cards, fingerprints and access log entries, each a `Capacity` (how
  many it holds, out of how many it can hold); whether its wired network is connected and
  whether it is online on Hik-Connect; the door stations and indoor stations linked to it, as
  `LinkedDevices` (online, offline). What it does not answer is None; what it can hold is read
  once. None of these reads is written into its access log (a DS-KD8003, V3.7.3).

### Changed

- The extra `[scrambling]` is named `[crypto]`, and the module `services.scrambling` is
  `services.crypto`: install `aiohikvision[crypto]` and import `aiohikvision.services.crypto`
  to undo the stream encryption of recordings.

### Deprecated

- `aiohikvision.services.scrambling`: it gives the names of `services.crypto` with a
  `DeprecationWarning`, and goes in 0.3. Home Assistant ships cryptography, so an integration
  still asking for `[scrambling]` keeps working meanwhile.

## [0.2.5] - 2026-12-07

### Added

- Events posted to a notification host: `EventMonitor.push(body, content_type)` takes what
  the device posted there (a multipart body or a bare XML or JSON event) as the alert stream's
  events, the same states and subscribers, with or without the stream; `EventMonitor.pushed`
  says when the last one came. For a door station whose alert stream another client holds.

### Changed

- `Events.set_alarm_server()` writes the whole list of notification hosts, the other slots as
  they were (a DS-KD8003 given one slot alone turns its HTTP into HTTPS and its authentication
  into digest), falls back to the slot alone on a device that refuses the list, and reads it
  back: `VerifyMismatch` when it did not stick (only its port and protocol are shown).

## [0.2.4] - 2026-12-07

### Added

- Whether a door station's VoIP line rings first: `DoorStation.read_voip_first()` reads its
  call priorities (`callPriority`), where a line behind another target rings only after that
  one's timeout; None when no priority calls the line. `DoorStation.ring_voip_first()` puts
  the line in the first priority, next to the targets already there, and reads it back.
- Where each camera of a device comes from: `Hikvision.channels()` gives each camera with
  the recorder's proxy channel that reaches it (`Channel.source`, its name, and whether it
  is online now), or none for a channel of the device itself (`Channel.local`).
  `ProxyChannel` gains `online` and `channel`, read from the proxy channels' status, and
  is exported with `Channel`.
- `DoorStation.read_health(cpu=False)` leaves the CPU out: on a DS-KD8003 every read of
  `/ISAPI/System/status` is an operation in its access log (major 3, minor 120): read every
  minute, they were 757 of the 913 entries its log held.
- The video and sound of a door station's streams among its settings (`read_settings`), next
  to the I-frame interval: the video codec, the resolution (`1920x1080`: its width and height
  written together), the frame rate (pictures a second: the device's `3000` is `30`), the
  bitrate control (`VBR`, `CBR`), the quality, the maximum bitrate (kbit/s: the cap of a
  variable bitrate or the rate of a constant one, written to the one the stream has) and the
  sound codec, each with the choices or the range its capabilities give.
- A door station's ringback tone, what a visitor hears while it rings:
  `DoorStation.read_ringback_limits()` (`RingbackLimits`: the largest WAV and name it takes;
  None without one to import), `read_ringback()` (`RingbackTone`: its name, size and whether
  it is enabled; None with none set), `set_ringback(name, wav)` (checks the file is a WAV
  within the limits, imports it, enables it and reads it back) and `remove_ringback()`
  (deletes it and reads back that none is left).

### Changed

- The README's License section, measured again against Hikvision Bridge: the reading of a
  door station's inputs, outputs and two-way audio no longer holds code of it, while the
  privacy masks, the motion regions, the recordings' clock, the PTZ moves and the models of
  the settings still do, and are now listed.

## [0.2.3] - 2026-12-07

### Fixed

- A door station's motion reaches the events: a DS-KD8003 posts it on the alert stream as an
  access controller event (major type 1, minor 3, its log's "Motion Detection Alarm Started")
  instead of `VMD`, so the `vmd` source of its triggers never turned on. The stream now names
  that event `VMD`; the door posts its start only, and it turns off as other such events do.

## [0.2.2] - 2026-12-06

### Added

- How long a door station's calls last, as settings of `DoorStation` (the source `calls`,
  from `/ISAPI/VideoIntercom/operationTime`): `talk_time`, after which the door hangs up an
  answered call; `max_ring_time`, how long it rings an indoor station (a VoIP line gives up at
  the timeout of its call priority instead); `message_time`, the longest message a visitor
  leaves. Each is offered with the range its capabilities give, and only then.
- How long a door station rings its VoIP line, the ring of a SIP call, as the setting
  `voip_ring_time` (the source `priority`, from `/ISAPI/VideoIntercom/callPriority`): the
  timeout of the call priority that calls the VoIP line, 30 to 120 s on a DS-KD8003. Changing it
  leaves the other priorities as they are.
- A door station's motion detection as settings (the source `motion`): `motion_detection`, a
  switch, and `motion_sensitivity`, 1 to 6 on a DS-KD8003, each offered when the capabilities
  of the camera's motion detection say so.
- `EventSource.kind`: what an event is, whatever the device calls it (`motion` for `vmd`).
- A door station's call buttons: `DoorStationInfo.call_buttons` (their ids, from
  `/ISAPI/VideoIntercom/keyCfg`) and the setting `call_button_number` (the source `button`, one
  per button): the room a button calls, 1 to 9999 on a DS-KD8003, offered when the button calls
  a room. Off by default: the room leads to the indoor station, or the SIP number, the button
  rings.
- When the call buttons light up, as the setting `button_backlight` (the source `backlight`,
  from `/ISAPI/VideoIntercom/SubModuleBacklight`): on, off, automatic or custom, as the device
  offers them. Changing it keeps the custom hours.
- A door station's VoIP line, the one that calls over SIP: `DoorStation.read_voip_line()`
  (`VoipLine`: on or off, registered or not, the server and port it registers with, its number,
  user name, name and expiry; never its password), `read_p2p()`, and `point_voip_line(server,
  port)`, which turns the line on, has it register with that server, turns P2P off, and reads
  it back. The line's name, password, expiry and number stay as they are; a line without a
  number takes `100`.
- Holding a door open: `DoorStation.hold_door_open(door, held=True)` (the remote control's
  `alwaysOpen`, and `resume` with `held=False`), offered when
  `DoorStationInfo.holds_doors_open` (from `door_commands`, the commands the remote control
  takes); `read_door_modes()` reads whether each door follows its lock or is held
  (`DoorMode`, from `/ISAPI/AccessControl/AcsWorkStatus`). A door without a lock raises
  `NotALock`, as for `open_door`.
- What a door station's access log tells a person: `DoorStation.read_access_events()` gives
  each new `AccessEvent` (`AccessKind`: opened by card, password, exit button, from afar or
  from an indoor station; held open; forced open; not closed; open too long; tamper), with
  its door and time. The status reads, the lock's own opening and closing and the wiring
  alarms are left out, and so is who held the card.
- What a door station's camera writes over its picture, as settings (the source `overlays`,
  from `/ISAPI/System/Video/inputs/channels/<n>/overlays`): `date_overlay` and `name_overlay`,
  switches, off by default. Hiding one keeps the other, and the name itself.
- How often a stream sends a whole picture, as the setting `keyframe_interval` (the source
  `stream`, one per stream: `101`, `102`), the `GovLength` of `/ISAPI/Streaming/channels/<id>`
  in frames, 1 to 400 on a DS-KD8003, off by default. A shorter interval starts the video
  sooner and costs bandwidth.
- The time a device keeps: `System.clock()` and `DoorStation.read_clock()` give a `Clock`
  (how it is set, its time with its offset from UTC, its time zone), and `Clock.ahead_of(now)`
  how far it is from another clock.

### Fixed

- A JSON answer followed by other bytes is read: a DS-KD8003 (V3.7.3) follows its P2P setting
  with the tail of an older answer.

## [0.2.1] - 2026-12-06

### Added

- A door station chooses what reads its calls: `SipPeerProfile` takes `rtp_parser` and
  `video_source`, in place of the `CallServer`'s, so that one server answers each door
  station its own way (an application stores the choice as a string, an option of its
  configuration). A parser that is not installed leaves the door's calls to the server's,
  with a warning; a video source that is not installed answers them without video.
- `RtpParser.extra`, and `installed` on `RtpParser` and `VideoSource`: whether a choice can
  be used, found without importing it (to check an option before storing it).

### Fixed

- The SIP video read with PyAV no longer raises in its thread when FFmpeg wakes after the
  program has stopped its event loop (Home Assistant stopping during a call with video):
  the thread ends quietly, as the RTSP reader's does.

## [0.2.0] - 2026-12-06

The library moves onto one layout for every Hikvision device, a part at a time: a client,
a device that knows what it can do and how it behaves, one service per domain of ISAPI.
The parts it replaces leave as their replacement comes, without shims.

### Added

- **Three levels, like the constructs of the AWS CDK.** Level 3 answers what an integration
  asks, in a few lines: `async with aiohikvision.connect(host, user, password) as hik`
  gives `hik.name`, `hik.model`, `hik.firmware`, `hik.kind` (camera, recorder, door
  station), `hik.supports` (`Supports`: snapshot, PTZ, two-way audio, intercom, doors,
  inputs, outputs…) and its cameras (`hik.camera`, `hik.cameras`, one per channel on a
  recorder), each with `snapshot()` and `stream_url()` on the main stream unless told
  another. `hik.device` is level 2, `hik.device.link` level 1.
- **Events** (`hik.events`, `EventMonitor`): which events a device notifies, each on its
  channel or alarm input (`EventSource`: `vmd 2`, `io 1`), read from its triggers once; how
  each stands (`state(source)` → `EventState`: on or off, since when, the count, the
  target); `subscribe(callback, source)` to be told when one turns on or off or the alert
  stream connects or drops; `run()` keeps the alert stream open, and `watch()` yields each
  change while running it. An event the device stops posting turns off after 5 seconds.
  A device that fails on its triggers with a server error says its events in
  `/ISAPI/Event/triggersCap` (the `triggers` behaviour reads it first), and a device whose
  `alert_stream` behaviour is `none` is not asked for one. Level 2: `device.events`
  (`Events`: `sources()`, `feed()`) and `EventStates`, pure. The debug log lists the events
  of a device once, grouped (`vmd 1-6, io 1`).
- **Recorders**: a camera has the name the device gives its channel (`camera.name`), and a
  channel without a picture of its own gives the picture its recorder relays
  (`/ISAPI/ContentMgmt/StreamingProxy`). A snapshot whose device temporarily answers ISAPI
  `statusCode` 3 ("Device Error", with or without a `subStatusCode` such as `deviceError`) is
  requested once more, 0.3 s later, before it fails; `DeviceRejected.status_code` says the
  `statusCode` of a refusal.
- **Door stations at level 3**: a door station has `hik.door_station` (`DoorStation`), read
  when it connects, on the device's one link: `info` (doors, call status, speaker, outputs,
  inputs), `open_door()`, `read_outputs()`, `read_inputs()`, `read_health()`,
  `read_settings()`, `read_setting_values()`, `write_setting()`, `call_status()`
  (`CallStatus`: idle, ringing, on call), `talk()`. Level 2: `device.intercom` (`Intercom`).
  `info.door_names` and `info.door_name(door)` give the name its web page gives each door
  (`doorName`; "Door1" and "Door2" until someone changes them on a DS-KD8003).
- **The touch screen of a door station** (a DS-KD-TDM on a DS-KD8003): `info.sub_modules`
  (`SubModule`: its model, whether it is online, its firmware), and its settings among
  `read_settings()`: `screen_brightness`, `keypad_tone`, `home_screen` and `screen_theme`
  (source `screen`, whose channel is the sub module). `door.screen` (`Screen`) manages the
  pictures its screen saver shows: `limits()` (`ScreenLimits`: how many, how large, the size of
  its window, how long each shows), `pictures()` (`ScreenPicture`), `program()`
  (`ScreenProgram`), `show(pictures, seconds)`, `add_picture(name, jpeg)`, `remove_picture(id)`,
  `text()` and `set_text()` (`ScreenText`). A picture the door station refuses raises
  `PictureRefused`; every change is read back. The door station does not give its pictures
  back: whoever adds one keeps it to show it.
- `patch_json_and_verify` changes nested members too (`Backlight/brightness`).
- `IsapiLink.call(answer_within=...)`: its own timeout for a request the device takes long
  to answer (a DS-KD8003 answers the upload of a 300 KB picture after 30 s).
- `TwoWayAudio.play(sound)` plays recorded G.711 (a greeting) through a door station's speaker,
  20 ms at a time at the pace it plays them: sent at once, most of it would be dropped.
- **What a door's entries in the access log say**
  (`aiohikvision.services.intercom.access_log`): `DoorEvent` names the door codes (unlocked,
  locked, opened, closed, forced open, open too long, exit button, held open or closed by
  schedule, from afar or by the fire relay, lock open too long, not closed, not opened,
  abnormally unlocked, opened from an indoor station or with the public password, and a
  shorted, cut or faulty wire of its lock, door contact or exit button), and
  `door_event_of(frame)` reads it from a frame of
  `AccessLog.poll()`, whose raw types now name these codes too (`door_open`,
  `door_unlocked`, ... in place of `acs_5_25`). `DoorState` (`open`, `unlocked`, `mode`:
  `DoorMode`) adds them up with `after(event)`. `AccessLog.latest(event, doors)` asks the
  device for the newest entry of one event per door, and `AccessLog.door_states(doors)`
  replays them into each door's state to start from, before the first poll. Entries that
  name no door add up under `None`.
- `Identity.sub_type` (`subDeviceType`: `doorStation` for a `VIS`), `Identity.locks`
  (`electroLockNum`) and `Identity.outputs` (`alarmOutNum`). A door station whose remote door
  control lists no doors opens one door per lock it counts.
- **How a SIP peer wants its calls** (`SipPeerProfile`, from its device's `talk_packet`
  behaviour): `CallServer(profiles={address: profile})`, or `server.profiles[address]`;
  the answer's `ptime` and the packets of the microphone (`AudioSender(packet=...)`) follow it.
  A peer without a profile gets 40 ms packets, as 0.1.x sent every door station.
- **H.264 video during SIP calls**: `CallServer(video=VideoAnswer.RECEIVE)` receives the
  door's picture over RTP with every call, or `answer(call_id, video=VideoAnswer.RECEIVE)` with
  that call. What receives it is a strategy, `video_source`: `VideoSource.AIORTC` (the default,
  the `[video]` extra) or `VideoSource.PYAV` (FFmpeg's SDP demuxer, PyAV only: the `[rtsp]`
  extra, no aiortc). Its viewers read it with `call.watch()`, a `LiveView` as a `LiveHub`'s
  (from the last key picture, ending with the call), and `on_video` takes every WebCodecs
  `DecoderConfig` and `VideoChunk` too; `call.request_keyframe()` asks for a fresh key picture.
  A source that is not installed raises `MissingExtra` when every call receives video, and
  leaves a call answered without it otherwise (`call.receives_video`), as does one that cannot
  open its ports. aiortc and PyAV are imported only when a call's video is received: a
  `CallServer` without video loads neither (`VideoAnswer` and `VideoSource` are in
  `sip.video_options`). The RTCP that asks for a key picture is built with the standard library
  (`rtp.feedback`).
- **What reads the RTP of a call's sound is a choice**: `CallServer(rtp_parser=...)`, an
  `RtpParser`, `STDLIB` (the standard library, the default) or `AIORTC` (aiortc's parser, with
  the `[video]` extra). Its values are strings, for an application to offer as an option, and
  one that is not installed raises `MissingExtra` when the `CallServer` is built.
  `RtpReceiver(parse=...)` takes the reader of a parser (`RtpParser.load()`).
- **Live video for browsers** (`[rtsp]`, which installs PyAV, the FFmpeg Home Assistant
  already ships): `async with camera.live() as view`, then `async for item in view`, gives
  what WebCodecs decoders take, not decoded: a `DecoderConfig` (`codec`: `avc1.…` for H.264,
  `hev1.…` for H.265, `jpeg` for MJPEG) before the first picture and when it changes, then
  each picture as a `VideoChunk` (key or delta, time in microseconds, Annex B or a JPEG),
  and with `live(audio=True)` an `AudioConfig` and `AudioChunk`s (G.711, AAC or Opus). The
  viewers of a stream share one RTSP session (`LiveHub`, one per device: `hik.hub`), which
  ends 10 seconds after the last leaves (a viewer that comes while it closes gets a new one);
  a new viewer starts at once from the last key picture, and one that falls behind by
  `max_lag` live pictures starts again at the next (the pictures replayed to it do not count;
  read a viewer at the pace of what it sends to, awaiting each send, or `max_lag` never
  applies). A key picture without all its parameter sets (SPS and PPS; VPS too for H.265) gets
  those of the description before it. The account is tried once (`RtspAuthFailed`) and kept
  out of every message (`RtspError`), whatever its password holds (quotes, `@`, `:`): a
  refused address is not tried again by the hub, and `camera.live()` stops the device's link
  instead (`BadCredentials`, until `link.replace_credentials()`), so that no viewer nor
  request logs in with it again; `streaming.rtsp_url()` raises the link's block rather than
  hand out an account the device refused (`LiveHub.view(on_refused=...)`,
  `Streaming.rtsp_refused()`, `IsapiLink.refuse_credentials()`). A codec no browser decodes
  raises `UnsupportedCodec`; `SessionBudget(limit)` caps the sessions, those still closing
  included (`SessionsExhausted`).
  `python -m aiohikvision live <address>` plays a stream for a few seconds and says how it
  came (codec, first picture, pictures a second, key pictures, sound).
- **Detections** (`Detection`: motion, tamper, line crossing, intrusion, region entrance
  and exiting, scene change, face, PIR): `await camera.detections()` says which a camera
  runs and whether each is on, `await camera.switch(detection, on=...)` switches one,
  through the recorder for a camera it relays. Only the switch changes: the rest of the
  device's document is written back as it was.
- **Alarm inputs and relay outputs** (`Port`, `PortKind`): `hik.ports` lists them, a
  recorder's cameras' too (`IOProxy`); `await hik.io_states()` says which are active, in
  one request when the device lists them all; `await hik.set_output(port, on=...)`.
  Level 2: `device.io` (`IO`: `ports()`, `states()`, `switch()`, `arm()`). Arming an input,
  like switching a detection, a privacy mask or a holiday, reads the document back: a device
  that answers 200 and keeps the old value raises `VerifyMismatch`.
- **The rest of the device**: `await hik.disks()` (`Disk`: local disks and NAS, their
  status, capacity and free space; `disk.healthy` for one that works, idle and sleeping
  disks too, as 0.1 had it), `await hik.reboot()`; at level 2,
  `device.system.protocols()` (`Protocol`: HTTP, HTTPS, RTSP… and their ports),
  `device.system.holidays()` and `set_holiday()` (`Holiday`),
  `device.events.alarm_servers()` and `set_alarm_server()` (`AlarmServer`, the
  `httpHosts` the device posts its events to).
- **Recordings**: `await camera.recorded_days(year, month)`, `await
  camera.recordings(start, end)` (`Recording`: its start, end, why it was recorded, size and
  playback address; every page of the search), and `camera.download(recording)`, which
  yields the file as the device sends it. Most devices write the times of a search on
  their own clock marked as UTC: the library reads that clock once and converts; the
  `search_clock` behaviour (`SearchClock.UTC`) is for those that use real UTC.
- **The picture of a camera**: `await camera.image()` returns every setting its
  capabilities describe (`ImageSetting`: a level with its range, or a choice with its
  options, and its value now), and `await camera.set_image(setting, value)` changes one,
  writing the rest of its section back as the device has it; through the recorder for a
  camera it relays (`ImageProxy`). `privacy_mask()` and `set_privacy_mask()`.
- **PTZ**: `await camera.presets()` (`Preset`), `goto()`, `move(pan=, tilt=, zoom=)` and
  `stop()`; a camera without PTZ answers `Unsupported`. `camera.step(direction)` nudges it
  (half speed for half a second, then stop, as 0.1 did), and `Ptz.move_for(seconds, ...)`
  stops the move even when it fails or is cancelled.
- **The faults are names of the package**: `aiohikvision.BadCredentials`, `Unreachable`,
  `LockedOut`, `Forbidden`, `Unsupported`, `DeviceRejected`, `InsecureAuth`, `NotIsapi`.
- **`HikvisionClient` and `Device`**: `await HikvisionClient(session).connect(host, user,
  password)` reads, once, who a device is (`device.identity`), what it can do
  (`device.capabilities`) and how it behaves (`device.behaviours`).
- **What a device can do** (`Capabilities`): every element of `/ISAPI/System/capabilities`
  by its path, and the domains it shows (`Domain`: streaming, events, io,
  video_intercom, access_control, two_way_audio, smart, ptz, holidays), each `Support`
  PRESENT, ABSENT, or UNKNOWN when the device does not say.
- **How devices differ** (`aiohikvision.behaviours`): each difference between models, or
  firmware of one model, is a named behaviour (`talk_packet`, `alert_stream`,
  `call_status`, `triggers`), set by rules matching a model or a glob of models, a range
  of firmware versions (`VersionRange.parse(">=3.7,<3.8")`) and a device type, the most
  specific winning. `KNOWN_RULES` holds those seen on real devices, with where; every door
  station (device type `VIS`) gets 40 ms packets (`talk_packet`), as 0.1.x sent them;
  `HikvisionClient(rules=..., overrides=...)` adds yours, and `device.resolved.decisions`
  says what decided each one.
- **The streams of a device** (`device.streaming`, `Streaming`): each stream with its
  codec, size, frame rate, key-frame interval (`gop_seconds`), bitrate and sound
  (`Stream`, `StreamId`, `VideoFormat`); a picture of any stream (`snapshot()`, at a
  size if asked, refused when the device answers no JPEG); the RTSP address of each,
  on the port the device says (`rtsp_url()`); the open video sessions (`sessions()`).
- **The report of a device** (`await device.report()`, or `python -m aiohikvision report
  <address>` from a terminal): its documents read with GET only and anonymized
  (`isapi.wire.anonymize.Anonymizer`: no account, address, serial, MAC or name given by
  people; addresses replaced by documentation ones), the domains it shows and how the
  library covers each, its behaviours and what decided them, and what the library did
  not recognise or failed to read. A path of `report.NEVER_READ` (GETs that act or hand
  out secrets) is never asked. The README says how to send it, with an issue form.
- **A lean debug log** (`aiohikvision`): how a device was recognised (model, firmware,
  domains and their coverage, the behaviours set by a rule and where it was seen) in one
  record when it connects; its streams when first read and when they change; each
  request that fails, once, and again when it answers. Requests that work log nothing.
- Rules for the alert stream of two more door stations that answer it with a short
  document and close it: DS-KB8113-IME1(B) V2.2.60 and DS-KV6113-WPE1(B) V2.2.53, as
  reported by other intercom projects.
- **Guides to migrate** to aiohikvision (`docs/migration/`): from pyHik (the `hikvision`
  integration of Home Assistant core) and from the ISAPI client of hikvision_next, with
  level-3-first replacements, concise before-and-after examples, and clear 0.2.0 boundaries;
  plus an intercom-project reference. The README says what the library covers and links them.
- **Tests against a real device, read-only** (`pytest -m device -s`): copy `.env.example`
  to `.env` and fill in the address and account. A guard fails, before it leaves, any request
  that could change the device.
- The README in Chinese, Spanish, Portuguese, French, Arabic, Russian, German and Italian
  (the introduction and the steps to meet a device and send its report).
- `Firmware`: the version and build of a device as numbers (`firmware.parts`,
  `firmware.build`); `str(firmware)` is what the device wrote.
- `Identity.device_id`: the `deviceID` the device reports, as it is.
- Every value of the new models is an enum with a numeric code that never changes
  (`.code`, `from_code()`).
- **Writing what the library has no service for**: `patch_and_verify(link, path, edits)`
  changes only the given elements of an XML resource, writes it back and reads it again;
  `patch_json_and_verify(link, path, root, edits)` does the same for a JSON one. A value the
  device did not keep raises `VerifyMismatch`, which names the element. Both are names of the
  package, from `aiohikvision.services.write` (formerly the private `services._write`).

### Changed

- **License: MIT** (it was Apache-2.0). The parts derived from Hikvision Bridge (the ISAPI
  layer, the digest authentication, the fake ISAPI device of the tests) keep its Apache
  License 2.0, whose text the build fetches into the sdist and the wheel
  (`LICENSES/Apache-2.0.txt`); the License section of the README says which parts, and
  replaces the NOTICE file. Releases 0.1.x stay Apache-2.0.
- **SIP and RTP are not only for door stations**: `DoorTransport`, `DoorRegistrar` and
  `DoorCall` are `Transport`, `Registrar` and `Call`; `Talkback` is `AudioSender`
  (`rtp.pacing`, with `AudioSenderStats`) and `call.talkback` is `call.microphone`;
  `DoorSound` is `RtpReceiver` (`rtp.receiver`, with `ReceiverStats`), whose listener takes
  each `RtpPacket` instead of its payload (`on_audio` still gets the payload). The packet
  time is the peer's profile: 40 ms without one, as before; `SipPeerProfile.of(device.behaviours)`
  gives a door station (device type `VIS`) 40 ms and another device the 20 ms of RFC 3551.
- **Settings are typed, and a service of their own** (`Settings`, level 2;
  `door_station.settings`): `Setting.read(value)` gives a switch as `bool`, a number as
  `int`, a choice as its option; `write_setting(setting, value, *, current=None)` takes the
  typed value and checks it before anything is sent (out of range, not an option, another
  type: `ValueError`), writing the element `current` was read from. `Setting` moved to
  `aiohikvision.services.settings`; `ImageSetting`, `ImageCapability`, `ImageValue` and the
  `platform` literal of the settings are `SettingSpec`, `SettingCapability`, `SettingValue`
  and `SettingKind` (`aiohikvision.models.settings`); `VerifyMismatch` is a name of the
  package. The keys of the settings did not change.
- **G.711 with audioop** (`audioop-lts`, which `[rtp]` installs and Home Assistant ships):
  the same codes as before, in C; `media.g711.decode` added; the reference encoders
  (`mu_law`, `a_law`, `table`) removed.
- **`DoorStation` comes from `connect()`** (`hik.door_station`), no longer from
  `DoorStation(session, host, username, password)`; `read_info()` reads again what
  `connect()` read, and `call_status()` returns a `CallStatus`.
- **Each part is an extra; the default install has no dependency.** Install
  `aiohikvision[isapi]` for the HTTP API, `[sip]` for the calls of door stations, `[rtsp]`
  for live video (PyAV), `[rtp]`, `[scrambling]`, or `[all]`. A part used without its extra raises `MissingExtra`, saying
  what to install; `import aiohikvision` no longer imports aiohttp nor aiosipua.
- **The video of a call needs the new `[video]` extra**, which installs aiortc, pinned at
  1.17.0; aiortc requires `av>=14,<20`. `[rtp]` and `[sip]` do not install it: the sound of
  a call reads its RTP packets with the standard library by default (`RtpParser.STDLIB`), so
  the calls' sound does not hold PyAV back (Home Assistant ships PyAV 19, and will move on).
- The base of every error is `aiohikvision.errors.HikvisionError` (it was
  `isapi.wire.faults.BridgeFault`).
- `Identity` is in `aiohikvision.models.identity` (and `from aiohikvision import Identity`),
  frozen; its `firmware` is a `Firmware`, and `firmware_build` is part of it.
- The digest authentication moved to `aiohikvision.auth.digest` (from
  `isapi.wire.signer`), to be shared with RTSP.
- A device answering 501 without saying more is `Unsupported`.
- defusedxml, installed with `[isapi]`, is no longer required: without it a guarded parser
  reads the XML of the devices (Home Assistant does not ship it).

### Removed

- `aiohikvision.isapi.door_station`: `DoorStation` is level 3 (`aiohikvision.patterns`), the
  rest level 2 (`aiohikvision.services.intercom`). The constants `sip.calls.PTIME`,
  `rtp.talkback.PACKET_BYTES` and `PACKET_SECONDS`: the packet time is the peer's profile.
- `aiohikvision.rtp.door_sound` and `aiohikvision.rtp.talkback`: `rtp.receiver` and
  `rtp.pacing`.
- **`aiohikvision.isapi.model`.** What it read is level 2 now: discovery and the channel
  profiles (`discover`, `inventory`, `audit`) are `Hikvision`/`Device`; its features of
  detections, IO, storage, recordings, PTZ and privacy mask are `services.detections`,
  `.io`, `.storage` and `.media`. The rest moved: settings to `services.settings`, the door
  station's capabilities, inputs, outputs, two-way audio and access log to
  `services.intercom`, `health`, `linkage` and `scrambling` to `services`, `ids` and
  `vocabulary` to `parsers`, the head of a downloaded program stream to
  `media.program_stream` and `starting_at` to `parsers.media`. Not carried over: the
  full-frame check of a privacy mask, the motion region written as a polygon, the learning
  of a recorder's search clock from its events (the `search_clock` behaviour says it), and
  the cache of recent searches.
- `isapi.model.discover.read_identity` and `read_identity_only`: `Device.identity`, or
  `services.system.System(link).identity()`.
- `DoorStation.snapshot()`, `DoorStation.rtsp_url()`, `DoorStationInfo.stream` and
  `DoorStationInfo.rtsp_port`, and `isapi.door_station.rtsp_port()`: `device.streaming`
  (`Device.from_link(door.link)` shares the door station's link).

### Fixed

- A fingerprint match in the access log (major 5, minor 0x26) no longer reads as the
  doorbell: only 0x25 rings.
- A door that hangs up while our hang-up (or rejection) closes the call's media no longer
  ends the call twice: the call is ended, with our reason, before the media close, and its
  end is notified once.
- A recording a recorder locks against overwriting reads as locked again: recorders say it
  as `mediaSegmentDescriptor/lockStatus` (`lock`), which 0.1 read and 0.2 had dropped for a
  `locked` flag (both are read now). A recording that its search does not name takes the
  name of its playback URI again, as in 0.1.

## [0.1.7] - 2026-11-27

### Added

- **The door's sound of a call, over SIP** (`CallServer(on_audio=...)`): the answer asks
  for the door's RTP (`a=sendrecv`), and each 40 ms G.711 payload of an answered call is
  handed on in order, for players that cannot play the sound of the RTSP stream (Home
  Assistant's HLS keeps no G.711). Without `on_audio` nothing changes (`a=sendonly`).
  `DoorSound` keeps the door's packets of the codec of the call and drops the rest
  (another address, a key press, a packet again or behind), counting them in
  `call.sound.stats`; `RtpPacket` reads an RTP datagram. See
  [DEVICES.md](https://github.com/webysther/aio-hikvision/blob/main/DEVICES.md#door-stations-calls-over-sip).
- `Talkback(received=...)`: what arrives on the socket of the call.

## [0.1.6] - 2026-11-26

### Added

- **The settings of a door station** (`DoorStation.read_settings`, `read_setting_values`,
  `write_setting`): what it offers comes from its capabilities, each value is read back after
  a change. Besides the image of its camera:
  - its volumes (`/ISAPI/System/Audio`): the microphone (`input_volume`), the speaker
    (`output_volume`) and the speaker during a call (`talk_volume`), with their ranges;
  - how long each door stays open (`open_time`, its channel is the door's number), from
    `AccessControl/Door/param`;
  - what it says when a door opens (`door_voice_prompt`, `door_voice_prompt_type`), from
    `AccessControl/AcsCfg`.
- **How loaded a door station is** (`DoorStation.read_health`): its CPU, and how many clients
  stream its video (only the count: the addresses of the clients are never read).
- **What the inputs of a door station read** (`DoorStationInfo.inputs`,
  `DoorStation.read_inputs`): a door contact, an exit button, or nothing, with the choices
  each input offers.
- **How the event stream of a device behaves** (`AlarmFeed.behaviour`, a `StreamBehaviour`:
  `live`, `quiet`, `quick_close`, `bare`, `no_stream`). The decision to connect again lives
  in `Reconnects`, which judges each connection (`Session`) without I/O.

### Fixed

- The event stream of a door station that answers 200 with only an XML declaration and closes
  is no longer reopened every 5 seconds: after 3 such answers in a row (`BARE_LIMIT`) the
  stream is reported `Unsupported` (`NO_STREAM`) with one warning, and tried again every hour
  (`UNSUPPORTED_RETRY`). A stream that closes right after connecting without sending anything
  now backs off (5 s, 10 s, … up to 5 minutes) instead of retrying every 5 seconds. Reported
  and fixed in Hikvision Bridge
  ([#84](https://github.com/yannik2480/hikvision_bridge/issues/84)); the names and values are
  theirs, so it can drop its own subclass.

## [0.1.5] - 2026-11-26

### Fixed

- A response whose `statusCode` is 0 is a success, as 1 is,
  no longer a `DeviceRejected`.

## [0.1.4] - 2026-11-26

### Added

- `BadCredentials.retries_left`: how many failed logins the device still allows before it
  locks the account, when it says.

### Fixed

- **The account is no longer brought to its lock.** When the device says that two failed
  logins or fewer remain, the link stops at once instead of trying again later: the last
  attempts are left to the person who types the password.
- A write the device applied but that takes effect after a reboot (`statusCode` 7, "Reboot
  Required") is a success, no longer a `DeviceRejected`.
- The lock fields are read under both of their names: `retryLoginTime` or `retryTimes`
  (failed logins left), `unlockTime` or `resLockTime` (seconds until the lock lifts).

## [0.1.3] - 2026-11-26

### Added

- **The main stream of a door station** (`DoorStationInfo.stream`): its codec and size,
  from `/ISAPI/Streaming/channels/101`, or None when the device does not say. Its pictures
  do not always have the shape of its stream (a DS-KD8003 takes them 11:9 while it streams
  16:9), so a picture can be shown in the shape of the live video. `read_stream` reads one
  stream of any device.

## [0.1.2] - 2026-11-26

### Added

- **What the outputs of a door station drive** (`/ISAPI/System/IO/outputs`): an electric
  lock, a mechanical doorbell, or nothing, as its web page sets them (Access Control → I/O
  Settings). `DoorStationInfo.outputs` lists them (`Output`, `OutputUse`), with the uses each
  can be set to when the device says, and `DoorStationInfo.locks` gives the doors that open.
  `DoorStation.read_outputs()` reads them again, as they can change at any time.

### Fixed

- `DoorStation.open_door` refuses a door whose output drives no lock (`NotALock`). A door
  station lists every door among those it can open remotely, even one whose relay rings a
  doorbell.

## [0.1.1] - 2026-11-26

### Fixed

- `aiohikvision.isapi` matches Hikvision Bridge 0.9.23b12, so that the integration can
  use it in place of its own copy: `model.audit.clock_skew_of` reads the clock error of a
  device whose heartbeats carry its local time as UTC.
- The task of an event stream is named after aiohikvision, not after an integration.
- A request without a TLS context of its own leaves the TLS settings of the session alone
  again (0.1.0 passed `ssl=True`, overriding a session made not to verify).

## [0.1.0] - 2026-11-26

The first version: Home Assistant can be the SIP server and the callee of a Hikvision door
station. The design is hybrid: the call and the microphone go over SIP, and the door's picture and
sound come over RTSP ([calls over SIP](DEVICES.md#door-stations-calls-over-sip)). It was measured on a
DS-KD8003-IME1(B), firmware V3.7.1 and V3.7.3 ([measured](DEVICES.md#door-stations-measured)).

### Added

- **`DoorTransport`:** UDP SIP that only hears the configured door stations. It drops eXosip2's
  `jaK` keepalives without logging a parse error, and counts them so the door is known to be
  alive.
- **`DoorRegistrar`:** the SIP server of the door's VoIP line. It grants a shorter registration
  than the hour the door asks, so the door comes back sooner after a restart, and reports when a
  line registers and when it expires.
- **`CallServer` and `DoorCall`:**
  - A call rings with 180 at once. Answering, rejecting (486, "busy") and hanging up happen on
    command, and every command names its call. Two answers at once (two phones) give the call
    to the first; a visitor who leaves while the answer is under way gets no 200 OK.
  - Stopping hangs up the answered calls and refuses the ringing ones; the calls that ended
    before are left as they were. Only the latest 20 ended calls are kept.
  - The answer is G.711 at `a=ptime:40` with `a=sendonly` and `m=video 0`.
  - A second press during a call gets "busy".
  - The `<locknumXML>` MESSAGE is answered and read.
  - A door that offers no G.711 is refused with a hint.
- **`Talkback`:** the microphone to the door.
  - The browser's 20 ms G.711 frames go two per packet. The door sends 40 ms packets, and slows
    its own audio to about 0.7 of real time while it receives 20 ms ones.
  - Packets leave on an absolute clock, in bursts, with nothing sent in silence. The marker bit
    starts each burst, and the timestamp counts the silence.
  - The delay is bounded: the oldest frames are dropped first.
- **`aiohikvision.media.g711`:** the reference µ-law and A-law encoders, identical to audioop on
  every 16-bit sample, plus tones and 20 ms framing.
- **`DoorStation`:** the ISAPI side of a door station. It reads what the device is (and refuses
  one that is no door station), its doors, its speaker and its RTSP port; it opens a door, takes
  a snapshot, gives the stream's RTSP address, checks that the device answers (`check`), and
  talks through the speaker outside a call (`TwoWayAudio`: one talk at a time, a new one takes
  the speaker over).
- **`aiohikvision.isapi`:** the ISAPI client and device model of Hikvision Bridge (see NOTICE).
- **`scripts/door_server.py`:** the library as the door's server, from a terminal. Its `facade`
  mode rings until the door gives up; its `hybrid` mode answers and talks in tone bursts.

[Unreleased]: https://github.com/webysther/aio-hikvision/compare/v0.2.10...HEAD
[0.2.10]: https://github.com/webysther/aio-hikvision/compare/v0.2.9...v0.2.10
[0.2.9]: https://github.com/webysther/aio-hikvision/compare/v0.2.8...v0.2.9
[0.2.8]: https://github.com/webysther/aio-hikvision/compare/v0.2.7...v0.2.8
[0.2.7]: https://github.com/webysther/aio-hikvision/compare/v0.2.6...v0.2.7
[0.2.0]: https://github.com/webysther/aio-hikvision/compare/v0.1.7...v0.2.0
[0.1.7]: https://github.com/webysther/aio-hikvision/compare/v0.1.6...v0.1.7
[0.1.6]: https://github.com/webysther/aio-hikvision/compare/v0.1.5...v0.1.6
[0.1.5]: https://github.com/webysther/aio-hikvision/compare/v0.1.4...v0.1.5
[0.1.4]: https://github.com/webysther/aio-hikvision/compare/v0.1.3...v0.1.4
[0.1.3]: https://github.com/webysther/aio-hikvision/compare/v0.1.2...v0.1.3
[0.1.2]: https://github.com/webysther/aio-hikvision/compare/v0.1.1...v0.1.2
[0.1.1]: https://github.com/webysther/aio-hikvision/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/webysther/aio-hikvision/releases/tag/v0.1.0
