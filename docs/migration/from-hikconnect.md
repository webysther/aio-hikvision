# Migrating from hikconnect to aiohikvision

For maintainers of the Hik-Connect integration for Home Assistant and other consumers of
[hikconnect](https://github.com/tomasbedrich/hikconnect), the library that reaches devices through
the cloud of the Hik-Connect app, by the user and password of a person. This guide maps its public
API to aiohikvision after 0.3.0b1, from its release 3.5.2 (460a719). hikconnect was
MIT-licensed up to that commit, and has been under the AGPL-3.0 since the next one, which changes
the license only. `aiohikvision.cloud.app` is adapted from the MIT code, and is MIT.

Both are asynchronous. **aiohikvision was tested against a double of the cloud only, never with a
real account**; hikconnect is used with real ones. The tests run both against the same double.

```sh
pip install "aiohikvision[cloud]"
```

If your network reaches the device, you do not need the cloud: `aiohikvision.connect()` talks to it
directly, and a door station calls Home Assistant over SIP.

## What changes

| hikconnect | aiohikvision |
|---|---|
| `HikConnect()`, its own aiohttp session | `CloudAccount(username, password, session=)`: pass Home Assistant's session, or let it open its own |
| `login()`, `is_refresh_login_needed()`, `refresh_login()` | Nothing to call: the account logs in at its first request and renews its session. `await account.log_in()` checks the credentials |
| `BASE_URL` | `CloudAccount(username, password, HikConnectApp(address=...))` |
| A device is its serial number, with `isapi=`, `is_encrypted=` and `verification_code=` at each call | `account.at(device, verification_code=code)` once, with a device of `account.devices()`: it knows how the device is asked |
| Locks from 0 | Doors from 1 |
| `get_relays()`, `set_relay()`, `is_alarm_armed()`, `get_scene()`, `get_intercom_capabilities()` | `async with connect_cloud(account, device) as hik`, then `hik.indoor_station`, as on the network: every read and change of ISAPI goes through the cloud so, not only these |
| `Push.run()` with `on_message` | `async for message in account.messages(state, on_state=...)` |
| `LoginError`, `CaptchaRequired` | `BadCredentials`, and `CaptchaNeeded`, which is one too |
| `DeviceOffline` | `Unreachable` |
| `StreamError`, `SnapshotError`, `UnlockError`, `CallError`, `IsapiError` | `Unreachable` when trying again may work, `Unsupported` for what the device does not have, `VerificationCodeNeeded` when the code is missing or wrong, `DeviceRejected` for a refusal |
| As many requests as you send | Five a second for each account, in the order they were asked for |

## Your account

- Refused credentials, and a captcha, stop every request of the account: `account.refused` says
  why. `replace_credentials()`, or `answer_captcha()`, starts it again. Do not log in in a loop: the
  cloud answers with a captcha, or refuses logins for a while.
- What the cloud tells your program apart by (`HikConnectApp(terminal=...)`) is made from the user
  name unless you give it, and hikconnect has one of its own: the cloud sees another terminal. An
  account with terminal binding on refuses a new one.
- The state of the messages (`on_state`) has another shape: start without the one you kept.

<!-- reference: start. Written by scripts/migration_guides.py: edit the parity tests -->

## Reference: every feature, before and after

The rows come from tests that run the project's own client and aiohikvision against the same fake
device, and compare what they read and write.
They describe the library in the same commit as this page: what the
[changelog](../../CHANGELOG.md) lists as unreleased is not on PyPI yet.

### Connection

| Feature | Before | After |
|---|---|---|
| Asynchronous (asyncio) | `async with HikConnect() as api: await api.login(username, password)`, and `refresh_login()` when `is_refresh_login_needed()` | `async with CloudAccount(username, password) as account` |

### Door and indoor stations

| Feature | Before | After |
|---|---|---|
| An indoor station's scene (at home, out, asleep, custom) | `api.get_scene(serial)` and `set_scene(serial, scene_id)`, a number | `async with connect_cloud(account, device) as hik`, then `await hik.indoor_station.read_scene()` and `set_scene()`, a `Scene` |
| An indoor station's alarm on and off, and its state | `api.is_alarm_armed(serial)` and `set_alarm_armed(serial, True)` | `await hik.indoor_station.read_alarm()` and `set_alarm(armed=True)` |
| An indoor station's relays | `api.get_relays(serial, device["relays"])` and `set_relay(serial, relay_id, True)`, the relays by their place in the list | `await hik.indoor_station.read_relays()` and `set_relay(relay.id, on=True)` |

### Through Hikvision's cloud

| Feature | Before | After |
|---|---|---|
| Log in with the user and password of the Hik-Connect app | `async with HikConnect() as api: await api.login(username, password)`, and `refresh_login()` when `is_refresh_login_needed()` | `async with CloudAccount(username, password) as account` |
| A login that asks for a captcha | `CaptchaRequired`, then `get_captcha(username)` and `login(username, password, image_code=code)` | `CaptchaNeeded`, then `await account.captcha()` and `await account.answer_captcha(code)` |
| The devices of the account: whether each is online, its addresses, its updates | `async for device in api.get_devices()`, a dict | `for device in await account.devices()`, a `HikConnectDevice`: `id`, `serial`, `name`, `model`, `version`, `online`, `local_address`, `public_address`, `wifi_signal`, `update_available`, `encrypted`, `locks`, `relays`, `answers_isapi`, `intercom` |
| A device's cameras, as the account has them | `async for camera in api.get_cameras(serial)` | `await account.at(device).cameras()` |
| Open a door through the cloud | `api.unlock(serial, 1, 1, isapi=device["isapi"])`, the locks from 0 | `await account.at(device).open_door(2, channel=1)`, the doors from 1 |
| Calls through the cloud: state, who rings, answer, reject, hang up | `api.answer_call(serial, isapi=…)`, `cancel_call()`, `hangup_call()` | `await account.at(device).answer_call()`, `reject_call()`, `hang_up()` |
|  | `api.get_call_status(serial, isapi=…)`, a dict with `status` and `info` | `state, caller = await account.at(device).read_call()`, a `CallStatus` and a `CloudCaller` |
| Snapshot through the cloud, encrypted ones too | `api.get_snapshot(serial, 1, is_encrypted, verification_code)` | `await account.at(device, verification_code=code).snapshot(1)`, or `await hik.camera.snapshot()` after `connect_cloud(account, device, verification_code=code)` |
| Live video through the cloud, encrypted by the device too | `async for frame in api.live_stream(serial, 1)`, a `Frame` with `pts` on a 90 kHz clock | `async for part in account.at(device).live(1)`: first a `DecoderConfig`, then `VideoChunk` with `timestamp_us`, as `hik.camera.live()` gives them |
|  | `api.live_stream(serial, 1, verification_code=code)` | `account.at(device, verification_code=code).live(1)` |
| Two-way audio through the cloud | `async with api.talk(serial, 1) as session`: `session.codec`, a number, `send()`, `received()` | `async with await account.at(device).talk(1) as talk`: `talk.codec`, a `TalkCodec`, `send()`, `received()` |
| Rings, alarms and devices gone, as the cloud tells them | `api.push(on_message, state, on_state).run()`, then `parse_message(message)` | `async for message in account.messages(state, on_state=…)`, a `CloudMessage` with its `kind`, `serial`, `channel`, `call`, `alarm`, `text` and `topic` |
| The alarm areas of the app: read, arm, make, change, remove | `create_area()`, `get_areas()`, `get_area()`, `arm_area()`, `arm_area_silent()`, `disarm_area()`, `edit_area_members()`, `delete_area()` | `account.at(device).areas`: `create()`, `read()`, `cameras()`, `arm()`, `arm(silently=True)`, `disarm()`, `change_cameras()`, `remove()` |

### What changes when you move

Where the same call does not give the same thing:

- **Asynchronous (asyncio)**: the library logs in at the first request, renews the session by itself, keeps to five requests a second, and stops asking once the cloud refuses the credentials.
- **An indoor station's scene (at home, out, asleep, custom)**: the library asks for XML, as it does on the network, and reads the scene again after it changes it.
- **Log in with the user and password of the Hik-Connect app**: the library logs in at the first request, renews the session by itself, keeps to five requests a second, and stops asking once the cloud refuses the credentials.
- **The devices of the account: whether each is online, its addresses, its updates**: `talk` is a `CloudTalkMode` instead of the number of the cloud.
- **Open a door through the cloud**: the library picks the way the device takes by itself.
- **Live video through the cloud, encrypted by the device too**: the time starts at 0.
- **Rings, alarms and devices gone, as the cloud tells them**: a state hikconnect kept is not read: the cloud makes a new client.

<!-- reference: end -->
