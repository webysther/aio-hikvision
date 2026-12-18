# Devices

What aiohikvision knows of each kind of Hikvision device: what the library does with it, the
reports received and what came of each, the rules of `KNOWN_RULES` that apply to it, the test data
that stands for it, and what a report would still tell. Hikvision makes thousands of models, so this
page goes by kind, not by model: a section per kind of device, and in it a part per series. A
series that grows may get a section of its own.

## Supported devices

What the library gives for each kind of device, and whether it was tested: Yes when the library ran
against a real device of that kind, confirmed by a project built on it, Partial when the answers of real
devices of that kind stand in its test data (the profiles made from their reports), No when only doubles
stand in. What was never tried follows Hikvision's documents, or what other projects and their users
measured: the log says so the first time it is used.

| Kind | What the library gives | Tested | Section |
|---|---|---|---|
| Network cameras | `hik.camera`: a picture and its RTSP address, live video, events, detections, recordings, the settings of its picture, privacy mask and texts; inputs and outputs; CGI for those without ISAPI | Yes: nine cameras in Hikvision Bridge ([below](#tested-devices)), and the report a user ran on theirs ([aiohikvision #1](https://github.com/webysther/aio-hikvision/issues/1)); over CGI, only the switch of motion detection | [Cameras](#cameras) |
| PTZ cameras | the same, and `hik.camera` moves it: presets, `goto()`, `move()`, `stop()`, `step()` | Yes: a DS-2DE5425IW-AE(T5)(B) in Hikvision Bridge ([below](#tested-devices)) | [Cameras](#ptz-cameras) |
| Thermal cameras | the same, and their temperatures and thermometry (`device.thermal`) | Partial: the answers of a DS-2TD1228-2/QA, in the [test data](#cameras-test-data) | [Cameras](#thermal-cameras) |
| Recorders (NVR, DVR) | `hik.cameras`, a camera per channel, and where each comes from; events, inputs and outputs, disks; at level 2, what it records, the health of its disks, the cameras it reaches and their PTZ | Yes: two NVRs and a DVR in Hikvision Bridge ([below](#tested-devices)) | [Recorders](#recorders) |
| Door stations | `hik.door_station`: doors and speaker, settings, people, cards and door passwords, touch screen, VoIP lines and the rest of the video intercom; its calls over SIP; its alarms through port 8000 | Yes: a DS-KD8003-IME1(B), [measured](#door-stations-measured), and those of Hikvision Virtual Indoor Station and Hikvision Bridge ([below](#tested-devices)); some writes not yet | [Door stations](#door-stations) |
| Indoor stations | `hik.indoor_station`: its scene, alarm, relays and calls, a door of its door station opened; ringing it and a notice on its screen through port 8000; the call server as one of its extensions | Partial: the answers of a DS-KH6320-WTE1 and a DS-KH8301-WT, in the [test data](#indoor-stations-test-data) | [Indoor stations](#indoor-stations) |
| Alarm panels (AX PRO, AX Hub) | `hik.alarm_panel`: partitions, zones and peripherals, armed, disarmed and bypassed, alarms cleared; its configuration at level 2 | Partial: the answers of the panels its users posted on other projects' issues, in the [test data](#other-devices-test-data) | [Other devices](#other-devices) |
| Access control | at level 2, the weekly plans of doors and people, fingerprints, faces and card readers; its events through port 8000 | Partial: the answers of the terminals other projects' users posted, in the [test data](#other-devices-test-data); on a real device, only a door station's card reader and the limits of its plans were read | [Other devices](#other-devices) |

### Tested devices

Each model known to answer the library, with its firmwares: Yes when a project built on aiohikvision
confirms one of them in its README (as it writes it), Partial when only their answers, from their
reports, stand in the test data. Yours works and is missing?
[Tell us](https://github.com/webysther/aio-hikvision/issues/new?template=confirm_device.yml).

<!-- device_tables.py: tested devices -->

| Kind | Model | Firmware | Tested | Source |
|---|---|---|---|---|
| Network cameras | DS-2CD1047G3H-LIU | V5.11.0 build 260701 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD1343G2-LIU | V5.8.10 build 250714 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD1643G2-LIZSU | V5.8.10 build 241205 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD20126G3-IUY | V5.8.3 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD2023G2-IU | V5.7.0 build 241023 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD2046G2-IU | V5.7.17 build 240424 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2132F-IS | V5.2.5 build 141201 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2146G2-ISU | V5.7.17 build 240606 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2187G3-LIS2UY | V5.8.40 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD2346G2-ISU/SL | V5.7.23 build 260320 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD2347G3-LIS2UY/SL | V5.8.13 build 250725 \| V5.11.1 build 260826 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2347G3-LIY | V5.8.13 build 250725 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2366G2-ISU/SL | V5.7.13 build 230504 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2386G2-ISU/SL | V5.7.18 build 240826 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2387G2P-LSU/SL | V5.7.20 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD2387G3-LIS2UY/SL | V5.8.32 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD2425FWD-IW | V5.5.5 build 180210 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2443G0-IW | V5.6.5 build 200316 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2532F-IWS | V5.2.0 build 140721 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2T166G3-IS2UY/SL | V5.8.3 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD2T47G1-L | V5.6.820 build 220519 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-2CD2T87G2-L | V5.7.23 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Network cameras | DS-2CD4A26FWD-IZS/P | V5.4.7 build 180309 | Partial | [test data](#cameras-test-data) |
| Network cameras | DS-I253M(C) | V5.7.3 build 260403 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| PTZ cameras | DS-2DE3A400BW-DE | V5.8.0 build 230519 | Partial | [test data](#cameras-test-data) |
| PTZ cameras | DS-2DE5425IW-AE(T5)(B) | V5.8.13 build 260402 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| PTZ cameras | DS-2SC3Q140MY-TE | V5.7.12 build 220819 | Partial | [test data](#cameras-test-data) |
| PTZ cameras | DS-2SE4C425MWG-E/26 | V5.8.1 build 240929 | Partial | [test data](#cameras-test-data) |
| PTZ cameras | PTZ-N4MP-P | V5.8.1 build 240116 | Partial | [test data](#cameras-test-data) |
| Thermal cameras | DS-2TD1228-2/QA | V5.5.98 build 240726 | Partial | [test data](#cameras-test-data) |
| Recorders (NVR, DVR) | DS-7104HQHI-K1 | V3.5.37 build 180928 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Recorders (NVR, DVR) | DS-7108HQHI-K1 | V4.20.000 build 181129 \| V4.30.301 build 210423 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7108N-SN/P | V3.0.13 build 150503 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7208HQHI-K1 | V4.20.000 build 181129 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7208HQHI-K1/E | V4.30.210 build 210111 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7608NI-E2/A | V3.4.92 build 170228 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7608NI-I2 | V4.31.108 build 210823 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7608NI-I2/8P | V4.50.015 build 210511 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7608NI-K1/8P | V4.75.206 build 240119 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7608NI-K2 | V4.32.115 build 211129 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7608NI-Q2/8P | V4.75.200 build 231110 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7608NXI-I2/8P/4S | V4.1.18 build 200120 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Recorders (NVR, DVR) | DS-7608NXI-I2/8P/S | V5.04.066 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices) |
| Recorders (NVR, DVR) | DS-7608NXI-K2/8P | V4.76.015 build 240108 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7616NI-E2/16P | V3.4.96 build 171128 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7616NI-K2 | V4.74.210 build 240108 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7616NI-M2/16P | V4.61.430 build 231017 \| V4.61.430 build 240315 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7616NI-Q2/16P | V4.30.097 build 240401 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7616NXI-K2 | V4.76.005 build 231012 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7616NXI-K2(D) | V4.84.100 build 250918 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7732NI-M4 | V5.03.010 build 240606 \| V5.03.020 build 240904 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | DS-7932N-Z4/X(B) | V4.84.000 build 250409 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | ERI-K104-P4 | V3.4.100 build 190222 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | HWN-2108MH-8P | V4.30.300 build 210813 \| V4.74.115 build 240106 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | HWN-4108MH | V4.32.110 build 211009 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | iDS-7204HUHI-M1/E | V4.75.011 build 240625 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | iDS-7204HUHI-M1/FA/A | V4.26.120 build 210304 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 build 240625 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | iDS-7208HUHI-M1/S | V4.26.131 build 210811 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | N46PCK | V4.30.216 build 211029 | Partial | [test data](#recorders-test-data) |
| Recorders (NVR, DVR) | NVR-104MH-C/4P | V4.83.006 build 240910 | Partial | [test data](#recorders-test-data) |
| Door stations | DS-KD-TDM | V1.0.3 | Yes | [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station#supported-devices) |
| Door stations | DS-KD8003-IME1(B) | V3.7.1 build 250929 \| V3.7.1 build 251215 \| V3.7.3 build 260915 | Yes | [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station#supported-devices); [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices); [test data](#door-stations-test-data) |
| Door stations | DS-KV6113-PE1(C) | V2.2.57 build 230110 \| V3.7.0 | Yes | [Hikvision Bridge](https://github.com/yannik2480/hikvision_bridge#tested-devices); [test data](#door-stations-test-data) |
| Door stations | DS-KV6113-WPE1(C) | V2.2.65 build 231221 | Yes | [Hikvision Virtual Indoor Station](https://github.com/webysther/ha-hikvision-virtual-indoor-station#supported-devices); [test data](#door-stations-test-data) |
| Door stations | DS-KV6124-WBE1 | V3.9.0 build 250929 | Partial | [test data](#door-stations-test-data) |
| Door stations | DS-KV8213-WME1(C) | V2.2.77 build 240515 | Partial | [test data](#door-stations-test-data) |
| Door stations | DS-KV9503-WBE1 | V2.3.5 build 230906 \| V2.3.13 build 240904 \| V2.3.13 build 250407 | Partial | [test data](#door-stations-test-data) |
| Door stations | VDM10-VM-POE-2.0 | V3.7.1 build 251112 | Partial | [test data](#door-stations-test-data) |
| Indoor stations | DS-KH6320-WTE1 | V2.2.20 build 230601 | Partial | [test data](#indoor-stations-test-data) |
| Indoor stations | DS-KH8301-WT | V1.5.1 build 190613 | Partial | [test data](#indoor-stations-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PHA20-P | V1.3.2 build 220121 | Partial | [test data](#other-devices-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PWA32-HG | V1.0.8 build 210809 | Partial | [test data](#other-devices-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PWA48-E-WB | V1.2.9 build 240621 \| V1.3.0 build 241205 | Partial | [test data](#other-devices-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PWA48-M-WB | V1.2.51 build 220309 | Partial | [test data](#other-devices-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PWA64-L-WE | V1.2.9 build 230711 \| V1.2.9 build 240516 \| V1.2.9 build 240621 | Partial | [test data](#other-devices-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PWA96-M-WB/12V | V1.2.8 build 230110 | Partial | [test data](#other-devices-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PWA96-M-WE | V1.2.9 build 240621 | Partial | [test data](#other-devices-test-data) |
| Alarm panels (AX PRO, AX Hub) | DS-PWA96-M2H-WE | V1.2.88 build 230216 | Partial | [test data](#other-devices-test-data) |
| Access control | DS-K1T341AM | V3.2.30 build 210609 \| V3.2.30 build 220210 | Partial | [test data](#other-devices-test-data) |
| Access control | DS-K1T341M | V3.2.30 build 221223 | Partial | [test data](#other-devices-test-data) |
| Access control | DS-K1T342MFWX | V3.16.1 build 230802 | Partial | [test data](#other-devices-test-data) |
| Access control | DS-K1T343MWX | V3.14.0 build 230117 | Partial | [test data](#other-devices-test-data) |

<!-- /device_tables.py -->

The same devices by firmware version, without the build:

<!-- device_tables.py: tested devices by version -->

| Kind | Firmware | Models |
|---|---|---|
| Network cameras | V5.2.0 | DS-2CD2532F-IWS |
| Network cameras | V5.2.5 | DS-2CD2132F-IS |
| Network cameras | V5.4.7 | DS-2CD4A26FWD-IZS/P |
| Network cameras | V5.5.5 | DS-2CD2425FWD-IW |
| Network cameras | V5.6.5 | DS-2CD2443G0-IW |
| Network cameras | V5.6.820 | DS-2CD2T47G1-L |
| Network cameras | V5.7.0 | DS-2CD2023G2-IU |
| Network cameras | V5.7.3 | DS-I253M(C) |
| Network cameras | V5.7.13 | DS-2CD2366G2-ISU/SL |
| Network cameras | V5.7.17 | DS-2CD2046G2-IU \| DS-2CD2146G2-ISU |
| Network cameras | V5.7.18 | DS-2CD2386G2-ISU/SL |
| Network cameras | V5.7.20 | DS-2CD2387G2P-LSU/SL |
| Network cameras | V5.7.23 | DS-2CD2346G2-ISU/SL \| DS-2CD2T87G2-L |
| Network cameras | V5.8.3 | DS-2CD20126G3-IUY \| DS-2CD2T166G3-IS2UY/SL |
| Network cameras | V5.8.10 | DS-2CD1343G2-LIU \| DS-2CD1643G2-LIZSU |
| Network cameras | V5.8.13 | DS-2CD2347G3-LIS2UY/SL \| DS-2CD2347G3-LIY |
| Network cameras | V5.8.32 | DS-2CD2387G3-LIS2UY/SL |
| Network cameras | V5.8.40 | DS-2CD2187G3-LIS2UY |
| Network cameras | V5.11.0 | DS-2CD1047G3H-LIU |
| Network cameras | V5.11.1 | DS-2CD2347G3-LIS2UY/SL |
| PTZ cameras | V5.7.12 | DS-2SC3Q140MY-TE |
| PTZ cameras | V5.8.0 | DS-2DE3A400BW-DE |
| PTZ cameras | V5.8.1 | DS-2SE4C425MWG-E/26 \| PTZ-N4MP-P |
| PTZ cameras | V5.8.13 | DS-2DE5425IW-AE(T5)(B) |
| Thermal cameras | V5.5.98 | DS-2TD1228-2/QA |
| Recorders (NVR, DVR) | V3.0.13 | DS-7108N-SN/P |
| Recorders (NVR, DVR) | V3.4.92 | DS-7608NI-E2/A |
| Recorders (NVR, DVR) | V3.4.96 | DS-7616NI-E2/16P |
| Recorders (NVR, DVR) | V3.4.100 | ERI-K104-P4 |
| Recorders (NVR, DVR) | V3.5.37 | DS-7104HQHI-K1 |
| Recorders (NVR, DVR) | V4.1.18 | DS-7608NXI-I2/8P/4S |
| Recorders (NVR, DVR) | V4.20.000 | DS-7108HQHI-K1 \| DS-7208HQHI-K1 |
| Recorders (NVR, DVR) | V4.26.120 | iDS-7204HUHI-M1/FA/A |
| Recorders (NVR, DVR) | V4.26.131 | iDS-7208HUHI-M1/S |
| Recorders (NVR, DVR) | V4.30.097 | DS-7616NI-Q2/16P |
| Recorders (NVR, DVR) | V4.30.210 | DS-7208HQHI-K1/E |
| Recorders (NVR, DVR) | V4.30.216 | N46PCK |
| Recorders (NVR, DVR) | V4.30.300 | HWN-2108MH-8P |
| Recorders (NVR, DVR) | V4.30.301 | DS-7108HQHI-K1 |
| Recorders (NVR, DVR) | V4.31.108 | DS-7608NI-I2 |
| Recorders (NVR, DVR) | V4.32.110 | HWN-4108MH |
| Recorders (NVR, DVR) | V4.32.115 | DS-7608NI-K2 |
| Recorders (NVR, DVR) | V4.50.015 | DS-7608NI-I2/8P |
| Recorders (NVR, DVR) | V4.61.430 | DS-7616NI-M2/16P |
| Recorders (NVR, DVR) | V4.74.115 | HWN-2108MH-8P |
| Recorders (NVR, DVR) | V4.74.210 | DS-7616NI-K2 |
| Recorders (NVR, DVR) | V4.75.011 | iDS-7204HUHI-M1/E \| iDS-7208HQHI-M1(A)/S(C) |
| Recorders (NVR, DVR) | V4.75.200 | DS-7608NI-Q2/8P |
| Recorders (NVR, DVR) | V4.75.206 | DS-7608NI-K1/8P |
| Recorders (NVR, DVR) | V4.76.005 | DS-7616NXI-K2 |
| Recorders (NVR, DVR) | V4.76.015 | DS-7608NXI-K2/8P |
| Recorders (NVR, DVR) | V4.83.006 | NVR-104MH-C/4P |
| Recorders (NVR, DVR) | V4.84.000 | DS-7932N-Z4/X(B) |
| Recorders (NVR, DVR) | V4.84.100 | DS-7616NXI-K2(D) |
| Recorders (NVR, DVR) | V5.03.010 | DS-7732NI-M4 |
| Recorders (NVR, DVR) | V5.03.020 | DS-7732NI-M4 |
| Recorders (NVR, DVR) | V5.04.066 | DS-7608NXI-I2/8P/S |
| Door stations | V1.0.3 | DS-KD-TDM |
| Door stations | V2.2.57 | DS-KV6113-PE1(C) |
| Door stations | V2.2.65 | DS-KV6113-WPE1(C) |
| Door stations | V2.2.77 | DS-KV8213-WME1(C) |
| Door stations | V2.3.5 | DS-KV9503-WBE1 |
| Door stations | V2.3.13 | DS-KV9503-WBE1 |
| Door stations | V3.7.0 | DS-KV6113-PE1(C) |
| Door stations | V3.7.1 | DS-KD8003-IME1(B) \| VDM10-VM-POE-2.0 |
| Door stations | V3.7.3 | DS-KD8003-IME1(B) |
| Door stations | V3.9.0 | DS-KV6124-WBE1 |
| Indoor stations | V1.5.1 | DS-KH8301-WT |
| Indoor stations | V2.2.20 | DS-KH6320-WTE1 |
| Alarm panels (AX PRO, AX Hub) | V1.0.8 | DS-PWA32-HG |
| Alarm panels (AX PRO, AX Hub) | V1.2.8 | DS-PWA96-M-WB/12V |
| Alarm panels (AX PRO, AX Hub) | V1.2.9 | DS-PWA48-E-WB \| DS-PWA64-L-WE \| DS-PWA96-M-WE |
| Alarm panels (AX PRO, AX Hub) | V1.2.51 | DS-PWA48-M-WB |
| Alarm panels (AX PRO, AX Hub) | V1.2.88 | DS-PWA96-M2H-WE |
| Alarm panels (AX PRO, AX Hub) | V1.3.0 | DS-PWA48-E-WB |
| Alarm panels (AX PRO, AX Hub) | V1.3.2 | DS-PHA20-P |
| Access control | V3.2.30 | DS-K1T341AM \| DS-K1T341M |
| Access control | V3.14.0 | DS-K1T343MWX |
| Access control | V3.16.1 | DS-K1T342MFWX |

<!-- /device_tables.py -->

## Find your device

| A model that starts with | Is | Section |
|---|---|---|
| `DS-2CD`, `iDS-2CD` | a network camera | [Cameras](#network-cameras) |
| `DS-2D`, `iDS-2D` | a PTZ camera | [Cameras](#ptz-cameras) |
| `DS-2T` | a thermal camera | [Cameras](#thermal-cameras) |
| `DS-2CE` | an analog camera (Turbo HD): not on the network, its DVR is the device | [Recorders](#recorders) |
| another `DS-2` or `iDS-2`; `DS-I` | another camera | [Cameras](#other-cameras) |
| `DS-7`, `DS-8`, `DS-9`, `iDS-7`, `iDS-9`; of other brands `HWN-`, `NVR-`, `ERI-K` | a recorder (NVR or DVR) | [Recorders](#recorders) |
| `DS-KD`, `DS-KV`, `DS-KB` | a door station: modular, villa, doorbell | [Door stations](#door-stations) |
| `DS-KH` | an indoor station | [Indoor stations](#indoor-stations) |
| `DS-PWA`, `DS-PHA` | an alarm panel: the AX PRO, the AX Hub | [Other devices](#other-devices-series) |
| anything else | access control, alarm hubs, encoders, master stations… | [Other devices](#other-devices) |

The longest prefix wins, in any case (`iDS` or `IDS`): a `DS-2CE` is not another `DS-2`.

The library itself goes by what the device says: its `deviceType`, `subDeviceType` and capabilities
(`Kind`, in `aiohikvision.patterns.hikvision`, which `hik.kind` gives), and the start of its model
where older firmwares write a `deviceType` that misleads (`DS-KH`, `DS-KD`, `DS-KV`, `DS-KB` and the
recorders' prefixes, with `HWN-`, `NVR-` and `ERI-K` of other brands). The first line
the report prints ends with the `deviceType`: `DS-KD8003-IME1(B) V3.7.3 build 260915 (VIS)`. A
device sold under another brand goes in the section of what it is, named there under "another brand".

## Send a report

Make the report of your device as
[Help us cover your device](README.md#help-us-cover-your-device) says, and attach it
to a [device report](https://github.com/webysther/aio-hikvision/issues/new?template=device_report.yml).
It is read and compared with the library, and becomes a test, a rule with its model and firmware,
or a fix. The section of its kind says which, in its Reports table. To test a beta, or to lend or
donate a device: [When something does not work](README.md#when-something-does-not-work).

## What this page never holds

Addresses, serial numbers, MAC addresses, names and accounts. The answers of a report become test
data only anonymized.

## Cameras

A device that is not a door station, an indoor station nor a recorder (one that reaches IP cameras,
or whose model is a recorder's, though it says `IPC`) is a camera for the library (`Kind.CAMERA`) when
its `deviceType` has `camera` or `dome` in it, as `IPCamera`, or its capabilities show video channels. A camera has `hik.camera`:
[a picture and its RTSP address](README.md#a-picture-and-a-stream),
[live video](README.md#live-video), [its detections](README.md#what-it-switches), its
recordings, the settings of its picture, its privacy mask, the texts over it and PTZ
([A camera](README.md#a-camera-hikcamera)). [Its events](README.md#its-events), inputs
and outputs are on `hik`. Where its detections look and when they are armed, and what it counts,
recognises and measures, are at [level 2](README.md#level-2-hikdevice). A camera without
ISAPI is reached over [CGI](README.md#the-cgi-extra).

### Cameras: series

#### Network cameras

A model that starts with `DS-2CD` or `iDS-2CD` is a network camera. The digit after `DS-2CD` is
its series: a DS-2CD2347G3-LIS2UY/SL is of the 2 series. G0 to G3 in a name is its generation (G3
there); older network cameras carry none. This page reads no more of a name. Some cameras carry
other names: [the index](#find-your-device) sends them by prefix, another `DS-2` and `DS-I` to [Other cameras](#other-cameras) and
the rest to [other devices](#other-devices), while the library still reads them as cameras by
their `deviceType` or capabilities.

| Prefix | What it is | What we know |
|---|---|---|
| `DS-2CD2` | the 2 series | [A report](#cameras-reports) of a DS-2CD2347G3-LIS2UY/SL; a DS-2CD2132F-IS (V5.2.5) numbers its streams 1 and 2 in `/ISAPI/Streaming/channels` and ends its posted header values with a space ([hikvision_next #159](https://github.com/maciej-or/hikvision_next/issues/159)): the library reads both |
| `DS-2CD3` | the 3 series | [A rule](#cameras-rules) for the DS-2CD3366WDV3-I, V5.8.22 |
| another `DS-2CD`, `iDS-2CD` | the other series | Cameras of the 1 and 4 series in the [test data](#cameras-test-data) |

Besides the profiles made from reports, the [test data](#cameras-test-data) has three network cameras
whose models were anonymized, of no known series.

#### PTZ cameras

A PTZ camera pans, tilts and zooms: its capabilities say so (`hik.supports.ptz`), `hik.camera`
moves it (`presets()`, `goto()`, `move()`, `stop()`, `step()`), and `device.ptz` does the rest.

| Prefix | What it is | What we know |
|---|---|---|
| `DS-2D`, `iDS-2D` | PTZ cameras | A DS-2DE3A400BW-DE in the [test data](#cameras-test-data) |
| another brand: `PTZ-N4MP-P` | a camera sold under another brand (`IPCamera`), which the library reads as a camera | Its profile in the [test data](#cameras-test-data) |

#### Thermal cameras

A thermal camera's capabilities show it (`Domain.THERMAL`): `device.thermal` reads its
temperatures and the rules that watch them, and `Detection.THERMOMETRY` switches its thermometry.

| Prefix | What it is | What we know |
|---|---|---|
| `DS-2T` | thermal cameras | A DS-2TD1228-2/QA in the [test data](#cameras-test-data) |

#### Other cameras

| Prefix | What it is | What we know |
|---|---|---|
| another `DS-2` or `iDS-2` | the cameras no section above takes | A DS-2SC3Q140MY-TE and a DS-2SE4C425MWG-E/26 (`IPDome`) in the [test data](#cameras-test-data) |
| `DS-I` | other network cameras | A DS-I253M(C) runs with Hikvision Bridge ([Tested devices](#tested-devices)) |

### Cameras: reports

| Model | Firmware | Report | What it showed | What came of it |
|---|---|---|---|---|
| DS-2CD2347G3-LIS2UY/SL | V5.11.1 build 260826 | [aiohikvision #1](https://github.com/webysther/aio-hikvision/issues/1) | Its `deviceType` is `IPCamera`; the report was made with aiohikvision 0.2.11, through Hikvision Bridge, and sent on 2026-12-16. Its supplement light has four modes: `eventIntelligence`, `colorVuWhiteLight`, `irLight` and `close`. With the brightness regulated automatically, the white and IR brightness stay at 100, and the camera offers limits instead, `whiteLightbrightLimit` and `irLightbrightLimit` (0 to 100), which each mode keeps in a block of its own. `/ISAPI/Event/triggers` answered HTTP 500. The reporter asks for the two limits, and can test a beta. | A fix: a limit per light mode, each read and written in its own mode's block (the camera's document holds every mode's block at once, each with its own values), the smart mode's two as new settings, all offered from the start; the report now also reads the picture's channel, its `supplementLight` and `/ISAPI/Event/triggersCap`. No rule: the 500 looks like the installation rather than the model, and the events fall back on `triggersCap`, and without it on the events its channel advertises (`/ISAPI/Event/channels/capabilities`), each trigger read alone. The report is kept outside the repository; its profile is in the test data. |

### Cameras: rules

| Model | Firmware | What changes |
|---|---|---|
| `DS-2CD3366WDV3-I` | V5.8.22 | `triggers` is `triggers_cap`: the events it notifies are read from `/ISAPI/Event/triggersCap`, as it fails on `/ISAPI/Event/triggers` |

Where each rule was seen is printed by the example of
[How devices differ](README.md#how-devices-differ).

### Cameras: test data

The profiles of `tests/fakes/fixtures` that the fake device serves, each the answers of a real
camera, anonymized. Three were captured here, their models written DS-0000… and their firmware
V1.0.0: `camera_g2`, a network camera (`IPCamera`) with its stream, events, motion and smart
detections, supplement light, inputs and outputs; `camera_g3`, another, with its privacy mask too;
and `camera_noio`, another, whose inputs and outputs answer 403.

The others were made once each from a device report kept outside the repository, received in an
issue of aiohikvision or made from what another project's issue recorded: the model and firmware as
reported, the serial numbers and addresses made up. A profile names no issue: it is named by its model
and the first 8 hex digits of its uid, the sha256 of its report, which ties it to the report and its
issue. Of the reports of a model and firmware, the most complete made a profile, and so did each other
that answers a path or a section the ones before it do not.

<!-- device_tables.py: cameras test data -->

| Profile | Model | Firmware | UID |
|---|---|---|---|
| [`camera_g2.json`](tests/fakes/fixtures/camera_g2.json) | DS-0000CAM-G2A | V1.0.0 build 260101 | `96c0e4bb` |
| [`camera_g3.json`](tests/fakes/fixtures/camera_g3.json) | DS-0000CAM-G3A | V1.0.0 build 260101 | `71a50f51` |
| [`camera_noio.json`](tests/fakes/fixtures/camera_noio.json) | DS-0000CAM-G3B | V1.0.0 build 260101 | `8f6afc98` |
| [`DS-2CD1047G3H-LIU_fbd3d5bb.json`](tests/fakes/fixtures/reports/DS-2CD1047G3H-LIU_fbd3d5bb.json) | DS-2CD1047G3H-LIU | V5.11.0 build 260701 | `fbd3d5bb` |
| [`DS-2CD1343G2-LIU_faf0f54d.json`](tests/fakes/fixtures/reports/DS-2CD1343G2-LIU_faf0f54d.json) | DS-2CD1343G2-LIU | V5.8.10 build 250714 | `faf0f54d` |
| [`DS-2CD1643G2-LIZSU_47b38381.json`](tests/fakes/fixtures/reports/DS-2CD1643G2-LIZSU_47b38381.json) | DS-2CD1643G2-LIZSU | V5.8.10 build 241205 | `47b38381` |
| [`DS-2CD2046G2-IU_b747f8fb.json`](tests/fakes/fixtures/reports/DS-2CD2046G2-IU_b747f8fb.json) | DS-2CD2046G2-IU | V5.7.17 build 240424 | `b747f8fb` |
| [`DS-2CD2132F-IS_d44cd8be.json`](tests/fakes/fixtures/reports/DS-2CD2132F-IS_d44cd8be.json) | DS-2CD2132F-IS | V5.2.5 build 141201 | `d44cd8be` |
| [`DS-2CD2146G2-ISU_b5447b9a.json`](tests/fakes/fixtures/reports/DS-2CD2146G2-ISU_b5447b9a.json) | DS-2CD2146G2-ISU | V5.7.17 build 240606 | `b5447b9a` |
| [`DS-2CD2347G3-LIS2UY-SL_e89aef6d.json`](tests/fakes/fixtures/reports/DS-2CD2347G3-LIS2UY-SL_e89aef6d.json) | DS-2CD2347G3-LIS2UY/SL | V5.11.1 build 260826 | `e89aef6d` |
| [`DS-2CD2347G3-LIS2UY-SL_525c60b3.json`](tests/fakes/fixtures/reports/DS-2CD2347G3-LIS2UY-SL_525c60b3.json) | DS-2CD2347G3-LIS2UY/SL | V5.8.13 build 250725 | `525c60b3` |
| [`DS-2CD2347G3-LIY_22f72f8b.json`](tests/fakes/fixtures/reports/DS-2CD2347G3-LIY_22f72f8b.json) | DS-2CD2347G3-LIY | V5.8.13 build 250725 | `22f72f8b` |
| [`DS-2CD2366G2-ISU-SL_a7cc6bbb.json`](tests/fakes/fixtures/reports/DS-2CD2366G2-ISU-SL_a7cc6bbb.json) | DS-2CD2366G2-ISU/SL | V5.7.13 build 230504 | `a7cc6bbb` |
| [`DS-2CD2386G2-ISU-SL_98b4f6ee.json`](tests/fakes/fixtures/reports/DS-2CD2386G2-ISU-SL_98b4f6ee.json) | DS-2CD2386G2-ISU/SL | V5.7.18 build 240826 | `98b4f6ee` |
| [`DS-2CD2425FWD-IW_9d44b2b0.json`](tests/fakes/fixtures/reports/DS-2CD2425FWD-IW_9d44b2b0.json) | DS-2CD2425FWD-IW | V5.5.5 build 180210 | `9d44b2b0` |
| [`DS-2CD2443G0-IW_63b5294c.json`](tests/fakes/fixtures/reports/DS-2CD2443G0-IW_63b5294c.json) | DS-2CD2443G0-IW | V5.6.5 build 200316 | `63b5294c` |
| [`DS-2CD2532F-IWS_035f3a63.json`](tests/fakes/fixtures/reports/DS-2CD2532F-IWS_035f3a63.json) | DS-2CD2532F-IWS | V5.2.0 build 140721 | `035f3a63` |
| [`DS-2CD2T47G1-L_68211b3b.json`](tests/fakes/fixtures/reports/DS-2CD2T47G1-L_68211b3b.json) | DS-2CD2T47G1-L | V5.6.820 build 220519 | `68211b3b` |
| [`DS-2CD4A26FWD-IZS-P_4cc136c1.json`](tests/fakes/fixtures/reports/DS-2CD4A26FWD-IZS-P_4cc136c1.json) | DS-2CD4A26FWD-IZS/P | V5.4.7 build 180309 | `4cc136c1` |
| [`DS-2DE3A400BW-DE_27cfc9b0.json`](tests/fakes/fixtures/reports/DS-2DE3A400BW-DE_27cfc9b0.json) | DS-2DE3A400BW-DE | V5.8.0 build 230519 | `27cfc9b0` |
| [`DS-2SC3Q140MY-TE_26de6137.json`](tests/fakes/fixtures/reports/DS-2SC3Q140MY-TE_26de6137.json) | DS-2SC3Q140MY-TE | V5.7.12 build 220819 | `26de6137` |
| [`DS-2SE4C425MWG-E-26_5f3c7bd9.json`](tests/fakes/fixtures/reports/DS-2SE4C425MWG-E-26_5f3c7bd9.json) | DS-2SE4C425MWG-E/26 | V5.8.1 build 240929 | `5f3c7bd9` |
| [`DS-2TD1228-2-QA_5682b7ce.json`](tests/fakes/fixtures/reports/DS-2TD1228-2-QA_5682b7ce.json) | DS-2TD1228-2/QA | V5.5.98 build 240726 | `5682b7ce` |
| [`PTZ-N4MP-P_ae642082.json`](tests/fakes/fixtures/reports/PTZ-N4MP-P_ae642082.json) | PTZ-N4MP-P | V5.8.1 build 240116 | `ae642082` |

<!-- /device_tables.py -->

### Cameras: still unknown

- Whether `/ISAPI/Event/triggersCap` gives the events of the camera of
  [issue #1](https://github.com/webysther/aio-hikvision/issues/1), whose `/ISAPI/Event/triggers`
  answers 500 (likely as it has no memory card): its next report, which reads it, will say. Without
  it, its events are those its channel advertises, each trigger read alone; whether it answers those
  triggers, or refuses them and still notifies their events, is not known yet. The behaviour
  `triggers` (`triggers_cap`, see [Rules](#cameras-rules)) is for a camera that always fails there;
  `overrides=` sets it for another one.
- Which cameras still answer `/Event/triggers`, the list of before ISAPI, when
  `/ISAPI/Event/triggers` fails: [pyHik #62](https://github.com/mezz64/pyHik/issues/62) saw it on
  a DS-2CD2386G2-I and a DS-2CV2046G0-IDW, whose channel capabilities nobody read.
- A camera without ISAPI, over CGI, was tested against doubles only: changing one this way was
  never tried on a real camera, but for the switch of motion detection, which the project
  hikvision has long sent ([The `cgi` extra](README.md#the-cgi-extra)).
- What 0.3 adds at level 2 was not tried on a camera yet: the whole PTZ of `device.ptz`, and
  `device.areas`, `schedules`, `overlays`, `counting`, `queues`, `heat_map`, `faces`, `plates`
  and `thermal` ([changelog](CHANGELOG.md)).
- No PTZ or thermal camera has sent a report through an issue of aiohikvision: those of the test
  data were made from what other projects' issues recorded, a few documents each. A PTZ camera runs
  with Hikvision Bridge ([Tested devices](#tested-devices)); reading a thermal camera's
  temperatures was tested against doubles only.
- The writes a camera may offer and the library does not do yet raise `NotImplementedYet`; among
  them `device.areas.add_line()`, `add_intrusion_area()`, `add_privacy_mask()` and their
  removals, `device.image.rename()` and `restore()`, `device.detections.switch_sound()`,
  `device.streaming.set_encryption()`, `device.ptz.return_after_power_cut()` and
  `device.thermal.correct()`. The lines marked `+` of a report name those of them its
  capabilities show.

## Recorders

A device whose `deviceType` has `NVR`, `DVR`, `HVR`, `DVS` or `recorder` in it, in any case, is a
recorder for the library (`Kind.RECORDER`), unless it says it is a door or indoor station (an indoor
station that says `DVR`, a `DS-KH`). So is one whose capabilities count the IP cameras it reaches
(`inputProxyNums`), or whose model starts with `DS-7`, `DS-8`, `DS-9`, `iDS-7`, `iDS-9`, `HWN-`, `NVR-` or
`ERI-K`, whatever its `deviceType`: some say `IPC` (a DS-7616NI-E2/16P on V3.4.96, a DS-7108HQHI-K1, an
iDS-7208HUHI-M1/S). It has a camera per channel, `hik.cameras`, each with
[its picture and RTSP address](README.md#a-picture-and-a-stream),
[live video](README.md#live-video), detections and recordings
([A camera](README.md#a-camera-hikcamera)); `await hik.channels()` says where each comes
from: a camera it reaches, online or not, or one of its own. `hik` has its
[events](README.md#its-events), its inputs and outputs (its cameras' too) and the disks it
records on (`hik.disks()`). At [level 2](README.md#level-2-hikdevice): what it records and
when (`device.recorder`), the health of its disks (`device.storage`), the cameras it reaches
(`device.recorder_cameras`) and their PTZ (`device.relayed_ptz`). An analog camera is not on the
network: it is a channel of its DVR.

### Recorders: series

| Prefix | What it is | What we know |
|---|---|---|
| `DS-7`, `iDS-7` | recorders: NVR or DVR | A DS-7608NI-K2 (V4.32.115) and a DS-7608NI-K1/8P (V4.75.206) write `UNKOWN` for the sound of the cameras they relay ([hikvision_next #105](https://github.com/maciej-or/hikvision_next/issues/105), [#288](https://github.com/maciej-or/hikvision_next/issues/288)): `AudioCodec.UNKNOWN` |
| `DS-8` | recorders: NVR or DVR | Nothing yet |
| `DS-9`, `iDS-9` | recorders: NVR or DVR | Nothing yet |
| `DS-2CE` | analog cameras (Turbo HD): each is a channel of the DVR it is wired to | Nothing yet |
| another brand: `N46PCK` | a recorder sold under another brand (`NVR`) | Its profile in the [test data](#recorders-test-data) |
| another brand: `HWN-`, `NVR-`, `ERI-K` | recorders of HiWatch (`HWN-`), HiLook (`NVR-`) and others, which the library reads as recorders by their model | An ERI-K104-P4 (V3.4.100) says `IPC` ([hikvision_next #50](https://github.com/maciej-or/hikvision_next/issues/50)): a recorder, by its model |

Besides the profiles made from reports, the [test data](#recorders-test-data) has an NVR whose model was
anonymized, of no known series.

### Recorders: reports

None yet: [send the report](#send-a-report) of yours.

### Recorders: rules

None yet.

### Recorders: test data

The profiles of `tests/fakes/fixtures` that the fake device serves, each the answers of a real
recorder, anonymized. One was captured here: `nvr`, a recorder (`NVR`), its model written
DS-0000NVR-T8 and its firmware V1.0.0, with six cameras it reaches, all online: their streams, its
events and smart detections, inputs and outputs, disks and network. Some of its paths answer 400,
403 or 503, as it did.

The others were made once each from a device report kept outside the repository, received in an
issue of aiohikvision or made from what another project's issue recorded: the model and firmware as
reported, the serial numbers and addresses made up. A profile names no issue: it is named by its model
and the first 8 hex digits of its uid, the sha256 of its report, which ties it to the report and its
issue. Of the reports of a model and firmware, the most complete made a profile, and so did each other
that answers a path or a section the ones before it do not.

<!-- device_tables.py: recorders test data -->

| Profile | Model | Firmware | UID |
|---|---|---|---|
| [`nvr.json`](tests/fakes/fixtures/nvr.json) | DS-0000NVR-T8 | V1.0.0 build 260101 | `7df2749e` |
| [`DS-7108HQHI-K1_5ed48c9d.json`](tests/fakes/fixtures/reports/DS-7108HQHI-K1_5ed48c9d.json) | DS-7108HQHI-K1 | V4.20.000 build 181129 | `5ed48c9d` |
| [`DS-7108HQHI-K1_a818d760.json`](tests/fakes/fixtures/reports/DS-7108HQHI-K1_a818d760.json) | DS-7108HQHI-K1 | V4.30.301 build 210423 | `a818d760` |
| [`DS-7108N-SN-P_4272a905.json`](tests/fakes/fixtures/reports/DS-7108N-SN-P_4272a905.json) | DS-7108N-SN/P | V3.0.13 build 150503 | `4272a905` |
| [`DS-7208HQHI-K1_ae7408c5.json`](tests/fakes/fixtures/reports/DS-7208HQHI-K1_ae7408c5.json) | DS-7208HQHI-K1 | V4.20.000 build 181129 | `ae7408c5` |
| [`DS-7208HQHI-K1-E_6359cceb.json`](tests/fakes/fixtures/reports/DS-7208HQHI-K1-E_6359cceb.json) | DS-7208HQHI-K1/E | V4.30.210 build 210111 | `6359cceb` |
| [`DS-7608NI-E2-A_d83aac42.json`](tests/fakes/fixtures/reports/DS-7608NI-E2-A_d83aac42.json) | DS-7608NI-E2/A | V3.4.92 build 170228 | `d83aac42` |
| [`DS-7608NI-I2_9c44d17a.json`](tests/fakes/fixtures/reports/DS-7608NI-I2_9c44d17a.json) | DS-7608NI-I2 | V4.31.108 build 210823 | `9c44d17a` |
| [`DS-7608NI-I2-8P_57774f11.json`](tests/fakes/fixtures/reports/DS-7608NI-I2-8P_57774f11.json) | DS-7608NI-I2/8P | V4.50.015 build 210511 | `57774f11` |
| [`DS-7608NI-I2-8P_b536e348.json`](tests/fakes/fixtures/reports/DS-7608NI-I2-8P_b536e348.json) | DS-7608NI-I2/8P | V4.50.015 build 210511 | `b536e348` |
| [`DS-7608NI-K1-8P_fda2c75e.json`](tests/fakes/fixtures/reports/DS-7608NI-K1-8P_fda2c75e.json) | DS-7608NI-K1/8P | V4.75.206 build 240119 | `fda2c75e` |
| [`DS-7608NI-K2_2a6c6661.json`](tests/fakes/fixtures/reports/DS-7608NI-K2_2a6c6661.json) | DS-7608NI-K2 | V4.32.115 build 211129 | `2a6c6661` |
| [`DS-7608NI-Q2-8P_2c6e6f46.json`](tests/fakes/fixtures/reports/DS-7608NI-Q2-8P_2c6e6f46.json) | DS-7608NI-Q2/8P | V4.75.200 build 231110 | `2c6e6f46` |
| [`DS-7608NXI-K2-8P_751a9aca.json`](tests/fakes/fixtures/reports/DS-7608NXI-K2-8P_751a9aca.json) | DS-7608NXI-K2/8P | V4.76.015 build 240108 | `751a9aca` |
| [`DS-7616NI-E2-16P_375568a6.json`](tests/fakes/fixtures/reports/DS-7616NI-E2-16P_375568a6.json) | DS-7616NI-E2/16P | V3.4.96 build 171128 | `375568a6` |
| [`DS-7616NI-K2_ab321b21.json`](tests/fakes/fixtures/reports/DS-7616NI-K2_ab321b21.json) | DS-7616NI-K2 | V4.74.210 build 240108 | `ab321b21` |
| [`DS-7616NI-M2-16P_2734704d.json`](tests/fakes/fixtures/reports/DS-7616NI-M2-16P_2734704d.json) | DS-7616NI-M2/16P | V4.61.430 build 231017 | `2734704d` |
| [`DS-7616NI-M2-16P_d5dc11ef.json`](tests/fakes/fixtures/reports/DS-7616NI-M2-16P_d5dc11ef.json) | DS-7616NI-M2/16P | V4.61.430 build 240315 | `d5dc11ef` |
| [`DS-7616NI-Q2-16P_0b1b2202.json`](tests/fakes/fixtures/reports/DS-7616NI-Q2-16P_0b1b2202.json) | DS-7616NI-Q2/16P | V4.30.097 build 240401 | `0b1b2202` |
| [`DS-7616NXI-K2_6c5f27ea.json`](tests/fakes/fixtures/reports/DS-7616NXI-K2_6c5f27ea.json) | DS-7616NXI-K2 | V4.76.005 build 231012 | `6c5f27ea` |
| [`DS-7616NXI-K2-D_7f657b82.json`](tests/fakes/fixtures/reports/DS-7616NXI-K2-D_7f657b82.json) | DS-7616NXI-K2(D) | V4.84.100 build 250918 | `7f657b82` |
| [`DS-7732NI-M4_e22c9640.json`](tests/fakes/fixtures/reports/DS-7732NI-M4_e22c9640.json) | DS-7732NI-M4 | V5.03.010 build 240606 | `e22c9640` |
| [`DS-7732NI-M4_033c7d4f.json`](tests/fakes/fixtures/reports/DS-7732NI-M4_033c7d4f.json) | DS-7732NI-M4 | V5.03.020 build 240904 | `033c7d4f` |
| [`DS-7932N-Z4-X-B_400212dc.json`](tests/fakes/fixtures/reports/DS-7932N-Z4-X-B_400212dc.json) | DS-7932N-Z4/X(B) | V4.84.000 build 250409 | `400212dc` |
| [`ERI-K104-P4_97913070.json`](tests/fakes/fixtures/reports/ERI-K104-P4_97913070.json) | ERI-K104-P4 | V3.4.100 build 190222 | `97913070` |
| [`HWN-2108MH-8P_21bca43b.json`](tests/fakes/fixtures/reports/HWN-2108MH-8P_21bca43b.json) | HWN-2108MH-8P | V4.30.300 build 210813 | `21bca43b` |
| [`HWN-2108MH-8P_8529449f.json`](tests/fakes/fixtures/reports/HWN-2108MH-8P_8529449f.json) | HWN-2108MH-8P | V4.74.115 build 240106 | `8529449f` |
| [`HWN-4108MH_aaeb67fa.json`](tests/fakes/fixtures/reports/HWN-4108MH_aaeb67fa.json) | HWN-4108MH | V4.32.110 build 211009 | `aaeb67fa` |
| [`iDS-7204HUHI-M1-E_1d583475.json`](tests/fakes/fixtures/reports/iDS-7204HUHI-M1-E_1d583475.json) | iDS-7204HUHI-M1/E | V4.75.011 build 240625 | `1d583475` |
| [`iDS-7204HUHI-M1-FA-A_a3347b19.json`](tests/fakes/fixtures/reports/iDS-7204HUHI-M1-FA-A_a3347b19.json) | iDS-7204HUHI-M1/FA/A | V4.26.120 build 210304 | `a3347b19` |
| [`iDS-7208HQHI-M1-A-S-C_10e8c6ab.json`](tests/fakes/fixtures/reports/iDS-7208HQHI-M1-A-S-C_10e8c6ab.json) | iDS-7208HQHI-M1(A)/S(C) | V4.75.011 build 240625 | `10e8c6ab` |
| [`iDS-7208HUHI-M1-S_b88135cb.json`](tests/fakes/fixtures/reports/iDS-7208HUHI-M1-S_b88135cb.json) | iDS-7208HUHI-M1/S | V4.26.131 build 210811 | `b88135cb` |
| [`N46PCK_efeefad2.json`](tests/fakes/fixtures/reports/N46PCK_efeefad2.json) | N46PCK | V4.30.216 build 211029 | `efeefad2` |
| [`NVR-104MH-C-4P_4876dcf9.json`](tests/fakes/fixtures/reports/NVR-104MH-C-4P_4876dcf9.json) | NVR-104MH-C/4P | V4.83.006 build 240910 | `4876dcf9` |

<!-- /device_tables.py -->

### Recorders: still unknown

- The DVRs of the test data (a DS-7108HQHI-K1, an iDS-7208HUHI-M1/S…) were made from what other
  projects' issues recorded, a few documents each; no analog camera stands there.
- What 0.3 adds at level 2 was not tried on a recorder yet: `device.recorder`, the health of the
  disks in `device.storage`, and `device.recorder_cameras` ([changelog](CHANGELOG.md)).
- The writes a recorder may offer and the library does not do yet raise `NotImplementedYet`;
  among them adding, changing and removing the cameras it reaches
  (`device.recorder_cameras.add()`, `change()`, `remove()`) and powering a PoE port
  (`power_port()`). The lines marked `+` of a report name those of them its capabilities
  show.

## Door stations

A device is a door station for the library (`Kind.DOOR_STATION`) when its `subDeviceType` says so
(`doorStation`, `villaDoorStation`), its model starts with `DS-KD`, `DS-KV` or `DS-KB`, its
`deviceType` is a video intercom's (`VIS`, `Vis`; `EmbeddedNetVIS` and `Talkback` on older firmware) or
its capabilities show the calls of a video intercom, unless it says it is an
[indoor station](#indoor-stations): scenes or an alarm armed from afar in its capabilities, the
`subDeviceType` `indoor` or a model that starts with `DS-KH`. A door station has
`hik.door_station`, which opens its doors and plays sound through its speaker outside a call
([Doors and speaker](README.md#doors-and-speaker)), and holds its settings, its people, cards
and door passwords, its touch screen, its VoIP lines and the rest of its video intercom
([A door station](README.md#a-door-station-hikdoor_station)). With the `sip` extra the
library is the server of its VoIP line, and answers, refuses and hangs up its calls
([Its calls, over SIP](README.md#its-calls-over-sip)); through port 8000 it brings its
alarms as they happen ([The `sdk` extra](README.md#the-sdk-extra)).

### Door stations: series

| Prefix | What it is | What we know |
|---|---|---|
| `DS-KD` | door stations | [Measured](#door-stations-measured): a DS-KD8003-IME1(B); [the rule](#door-stations-rules) of `DS-KD8003*`; the [test data](#door-stations-test-data) |
| `DS-KV` | door stations | A DS-KV6124-WBE1 on V3.9.0 ([Hikvision-Addons #402](https://github.com/pergolafabio/Hikvision-Addons/issues/402)) sends its two door contacts over HTTP only by `subscribeEvent`, the event saying door 1 for either input; through port 8000 a contact's record (code 8) says 1 as the door opened and 2 as it closed (`IntercomRecord.door_open`, [alarm_frames.py](src/aiohikvision/sdk/alarm_frames.py)), never the input, which the alarm of a door forced open (code 23) names about a second after an opening: `DoorContacts` ([contacts.py](src/aiohikvision/sdk/contacts.py)) pairs them. There it refused a search of its access log, naming its minor: the library tries it again without a period, then for the major alone. [Its rule](#door-stations-rules), and its profile in the [test data](#door-stations-test-data). [Rules](#door-stations-rules) for the DS-KV8113-WME1(B) and the DS-KV6113-WPE1(B) too |
| `DS-KB` | door stations | [A rule](#door-stations-rules) for the DS-KB8113-IME1(B) |
| another brand: `VDM10-VM-POE-2.0` | a video intercom sold under another brand (`VIS`), which the library reads as a door station | Its profile in the [test data](#door-stations-test-data) |
| another brand: `SF-VI111` | a video intercom, which the library reads as a door station | [A rule](#door-stations-rules) for its V2.2.53 |

Every device whose `deviceType` is `VIS` has [a rule](#door-stations-rules) too: 40 ms packets in a SIP call.

### Door stations: calls over SIP

How the library carries a door station's call, and why, as measured on a DS-KD8003-IME1(B) (V3.7.3,
its VoIP line in standard SIP, peer to peer; [measured](#door-stations-measured)):

- **The call goes over SIP.** The library is the server of the door's VoIP line (its registrar)
  and the callee: 180 rings it, 200 answers, 486 refuses and BYE hangs up; the door's screen shows
  the call and its timer. SIP is needed for the call itself: without a callee the door does not
  call at all, and ISAPI two-way audio does not reach its speaker while a SIP call rings or is up.
- **The microphone goes into the call,** in 40 ms G.711 packets (`a=ptime:40`), sent on an
  absolute clock, in bursts while someone talks and nothing in silence: the door slows its own sound
  while it receives 20 ms ones. Outside a call it goes through ISAPI two-way audio.
- **The door's picture, and its sound outside a call, come over RTSP** (`LiveHub`): a call does not
  disturb them. The answer says `m=video 0` unless the call's own video is asked for.
- **The door's sound of an answered call comes over SIP when asked** (`CallServer(on_audio=...)`):
  the answer says `a=sendrecv`, and its 40 ms G.711 payloads are handed on in order
  (`RtpReceiver`), with no jitter buffer, no decoding and no transcoding: the player has a buffer
  of 100 to 120 ms. It is for the players that lose the RTSP sound: Home Assistant's HLS, which an
  iPad falls back to, keeps only AAC and MP3, and the door's sound is G.711. Without `on_audio` the
  answer stays `a=sendonly`, and the door sends nothing. What reads its RTP is a choice
  (`rtp_parser`): the standard library, or aiortc's parser.
- **A caller that plays the RTSP sound too mutes it during the call,** or the visitor is heard twice;
  the door sends about 64 kbit/s for the whole answered call, listened to or not.
- **Push to talk.** The door is half duplex: it plays what it receives, and its echo canceller
  takes it out of its microphone (our tones came back at least 40 dB lower), so a peer that sends
  all the time cuts the visitor off.
- **G.711 only.** Its Opus and G.722.1 are not standard: their RTP timestamps advance at 8 kHz
  though its SDP says 16 kHz.
- **Its talk time still applies:** it hangs up at `talkTime`, 90 s by default and up to 1800 s.

### Door stations: measured

What the maintainer's DS-KD8003-IME1(B) did, firmware V3.7.1 and V3.7.3, from 2026-11-24 on: what
the library and its rules are made from. Each fact comes from a capture or a reading, not a
datasheet.

**Its calls** (2026-11-24, 32 calls):

- It calls the address and port of its P2P entry directly, over UDP, and its INVITE carries no
  called number: a peer that serves several numbers needs a port or an address for each. Its From
  has no user part, and it sends no `Supported`, `Allow` nor `Session-Expires`.
- **The 40 ms rule.** It always sends 40 ms packets, and its offer has no `a=ptime`. While it
  *receives* 20 ms packets, whatever paces them, its own sound arrives at 0.67 to 0.70 of real time
  and falls 6 to 9 s behind in 20 to 30 s, choppy; with 40 ms packets, or none at all, at 1.00.
  Video, packet loss and the peer's jitter buffer were ruled out. Hence `talk_packet`
  ([rules](#door-stations-rules)).
- It rings for the time of its Call Priority entry (60 s), then cancels, and hangs up at
  `talkTime` (`/ISAPI/VideoIntercom/operationTime`) with a BYE, measured at 90.0 s.
- 486 and 603 both show "busy". Its screen shows the peer's address; a display name in the answer
  changes nothing.
- Its sound starts 0.4 to 1.1 s after the 200 OK, never before it (not after a 183 either): about
  200 ms of it in a burst, then a packet every 33 ms (median), up to 106 ms late. It keeps sending
  without any RTP from the peer.
- Its SIP video is an encoding of its own, not an RTSP stream: H.264 Baseline, 1280×720 at about
  30 fps and 1.85 Mbit/s, level 5.0 though its SDP says 3.1 (`42801F`), a key picture every 2 s;
  it starts in the middle of a group of pictures, so the first comes up to 2 s later. It shows
  none the peer sends.
- `callStatus` follows the SIP call (`ringing`, `on_call`, `idle`), the doorbell event fires, and a
  bell wired to one of its outputs still rings.
- Called by the peer, it takes only an INVITE shaped like its own (four others got
  `400 Bad Request`), and answers it by itself in about 1 s, silently: nothing rings nor shows at the
  door. It is a way to listen and talk at the door, not to ring it. It then tells its number of
  locks in a `MESSAGE` (answer it 200) and in its SDP (`a=lockNum:1`).
- Its VoIP line logs in as `userName` and registers as `authID`, the number; over UDP only, with
  no outbound proxy.

**Its access log** (2026-12-06): it keeps about a thousand entries, newest first, and every read
from afar adds one ("remote: get status"), so at a read a minute a door's event is gone in about 16
hours: a client asks for one code at a time (`AccessLog.latest`). The codes are named as the table
its own web interface serves names them. With no sensor on its door contact (input 1), every
opening adds "door not closed" (0xD8) and "door abnormally unlocked" (0x5C): turn input 1 off where
no contact is wired, and then only the lock is reported.

**Its touch screen** (a DS-KD-TDM, 2026-12-06): up to 5 JPG pictures of 1 MB at most, one shown at a
time on a screen saver of 600×1024, each named without its extension; the door station never gives
its pictures back (their address answers 404).

**Its ringback tone** (2026-12-07): one slot, a WAV of at most 819200 bytes (an 8 kHz mono 16-bit
PCM one was taken), imported by a PUT of the file and then of its parameters. Deleting it was not
tried.

**Its people and door passwords** (2026-12-11): the person search answers `localPassword` in clear,
kept only to write the person back; public password 1 to 3 are numbers 5 to 7, and 4 to 16 are 9 to
21; `lockIDList` is written as a flag per lock and read back as the lock's number; a password set
changes only with its old code, and is removed only by `DeletePrivilegePasswordList` with the
account's password.

**Its web session login** (2026-12-15): offered beside digest, with the hashed answer, and a
cookie named `WebSession_` and a suffix.

**Its port 8000** (2026-12-15 and 16): it answers the ISAPI documents of the web server, as fast
(11 ms a request), but not the pictures of the streams; a POST works. Its alarm channel sends
motion again every second while it lasts, blocks of 568 zeros between alarms (skipped), and alarms
of before. A card that opens the door sends seven frames, among them "door not closed" and "opened
by force" where no contact is wired: no sign of a break-in.

### Door stations: reports

None yet: [send the report](#send-a-report) of yours.

### Door stations: rules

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
[How devices differ](README.md#how-devices-differ).

### Door stations: test data

The profiles of `tests/fakes/fixtures` that the fake device serves, each the answers of a real door
station, anonymized. One was captured here: `door_station`, the maintainer's DS-KD8003-IME1(B),
firmware V3.7.3 (`VIS`), anonymized but for its model and firmware: its doors, inputs and outputs,
streams, video intercom, access control, SIP lines and touch screen. Its SIP side is a double of its
own, [`tests/fakes/door.py`](tests/fakes/door.py), which sends what that door station sent.

The others were made once each from a device report kept outside the repository, received in an
issue of aiohikvision or made from what another project's issue recorded: the model and firmware as
reported, the serial numbers and addresses made up. A profile names no issue: it is named by its model
and the first 8 hex digits of its uid, the sha256 of its report, which ties it to the report and its
issue. Of the reports of a model and firmware, the most complete made a profile, and so did each other
that answers a path or a section the ones before it do not.

<!-- device_tables.py: door stations test data -->

| Profile | Model | Firmware | UID |
|---|---|---|---|
| [`door_station.json`](tests/fakes/fixtures/door_station.json) | DS-KD8003-IME1(B) | V3.7.3 build 260915 | `88137a78` |
| [`DS-KD8003-IME1-B_741c1cc8.json`](tests/fakes/fixtures/reports/DS-KD8003-IME1-B_741c1cc8.json) | DS-KD8003-IME1(B) | V3.7.1 build 250929 | `741c1cc8` |
| [`DS-KD8003-IME1-B_fe4f1cf7.json`](tests/fakes/fixtures/reports/DS-KD8003-IME1-B_fe4f1cf7.json) | DS-KD8003-IME1(B) | V3.7.1 build 251215 | `fe4f1cf7` |
| [`DS-KV6113-PE1-C_625e879f.json`](tests/fakes/fixtures/reports/DS-KV6113-PE1-C_625e879f.json) | DS-KV6113-PE1(C) | V2.2.57 build 230110 | `625e879f` |
| [`DS-KV6113-WPE1-C_1679c68d.json`](tests/fakes/fixtures/reports/DS-KV6113-WPE1-C_1679c68d.json) | DS-KV6113-WPE1(C) | V2.2.65 build 231221 | `1679c68d` |
| [`DS-KV6124-WBE1_d57739eb.json`](tests/fakes/fixtures/reports/DS-KV6124-WBE1_d57739eb.json) | DS-KV6124-WBE1 | V3.9.0 build 250929 | `d57739eb` |
| [`DS-KV8213-WME1-C_915d1266.json`](tests/fakes/fixtures/reports/DS-KV8213-WME1-C_915d1266.json) | DS-KV8213-WME1(C) | V2.2.77 build 240515 | `915d1266` |
| [`DS-KV9503-WBE1_30be215a.json`](tests/fakes/fixtures/reports/DS-KV9503-WBE1_30be215a.json) | DS-KV9503-WBE1 | V2.3.13 build 240904 | `30be215a` |
| [`DS-KV9503-WBE1_76a9ef51.json`](tests/fakes/fixtures/reports/DS-KV9503-WBE1_76a9ef51.json) | DS-KV9503-WBE1 | V2.3.13 build 250407 | `76a9ef51` |
| [`DS-KV9503-WBE1_baf84b8a.json`](tests/fakes/fixtures/reports/DS-KV9503-WBE1_baf84b8a.json) | DS-KV9503-WBE1 | V2.3.5 build 230906 | `baf84b8a` |
| [`VDM10-VM-POE-2.0_3d6f1f80.json`](tests/fakes/fixtures/reports/VDM10-VM-POE-2.0_3d6f1f80.json) | VDM10-VM-POE-2.0 | V3.7.1 build 251112 | `3d6f1f80` |

<!-- /device_tables.py -->

### Door stations: still unknown

- What is still open on the DS-KD8003 ([measured](#door-stations-measured)): which
  difference of an INVITE shaped like its own lets the peer call it, where the others are refused;
  whether it plays the peer's sound before the answer, or in Opus; whether the 20 ms frames of
  ISAPI talk slow its RTSP sound; how an indoor station opens its lock during a SIP call. Removing
  its ringback tone was not tried on it either.
- Which search of its access log a DS-KV6124-WBE1 (V3.9.0) takes
  ([aiohikvision #2](https://github.com/webysther/aio-hikvision/issues/2), measured in
  [Hikvision-Addons #402](https://github.com/pergolafabio/Hikvision-Addons/issues/402)): through port
  8000 it refused one with a period and a minor, naming the minor, and the library then tries one
  without a period, then for the major alone; which of them works, and whether over HTTP too, was not
  tried yet. The report now reads `/ISAPI/AccessControl/AcsEvent/capabilities`, which says the
  searches a firmware takes.
- Tested against doubles of what other projects and a report measured, not on those devices yet
  ([changelog](CHANGELOG.md)): the subscription and the door numbers of a DS-KV6124, how
  long a DS-KB8113-IME1(B) rings (`door.rings()`) and its talk channel, the talk a
  DS-KV6113-WPE1(B) refuses, and `SdkPortOnly`, for the kits of two wires.
- Not tried on a device yet, which the log says the first time: the writes of the rest of the
  video intercom (`door.station`, `buttons`, `lifts`) but a button of the touch screen and the
  plans of the buttons; all the writes of `door.voip`; and through port 8000, talking
  (`door.talk()`), a PUT and a DELETE.

## Indoor stations

A device is an indoor station for the library (`Kind.INDOOR_STATION`) when its capabilities show
scenes (`isSupportSceneManage`) or an alarm armed from afar (`isSupportAlarmControlByPhone`), its
`subDeviceType` is `indoor` or its model starts with `DS-KH`, whatever its `deviceType`: a door
station's `VIS`, `DVR` on V2.1 and V2.2 (a DS-KH6320-WTE1, a DS-KH8350-WTE1), or `EmbeddedNetVIS` (a
DS-KH8301-WT). Its remote door control numbers the doors of the door stations it opens (0 to 99),
none of its own. It has `hik.indoor_station`, and no
`hik.door_station`: its scene, its alarm, its relays, its calls answered, refused and hung up, and
a door of its door station opened
([An indoor station](README.md#an-indoor-station-hikindoor_station)). Through port 8000 the
library rings it and shows a notice on its screen
([The `sdk` extra](README.md#the-sdk-extra)), and the call server can be one of its
extensions, whose calls then ring as a door's ([Its calls, over SIP](README.md#its-calls-over-sip)).

### Indoor stations: series

| Prefix | What it is | What we know |
|---|---|---|
| `DS-KH` | indoor stations | Their deviceInfo counts their alarm inputs and outputs (8 and 2 on a DS-KH6320-WTE1), which `hik.supports` takes when their capabilities count none |
| another brand: `SMA-VIPTS1-700407` | an indoor station, which says `VIS` as a door station does | Its `subDeviceType` `indoor` makes it an indoor station for the library ([Hikvision-Addons #327](https://github.com/pergolafabio/Hikvision-Addons/issues/327), V2.2.96) |

### Indoor stations: reports

None yet: [send the report](#send-a-report) of yours.

### Indoor stations: rules

None yet. The rule of the `deviceType` `VIS`, in the [rules of the door stations](#door-stations-rules),
also matches an indoor station that says `VIS`: 40 ms packets in a SIP call.

### Indoor stations: test data

The profiles of `tests/fakes/fixtures` that the fake device serves, each the answers of a real
indoor station, anonymized, made once from a device report kept outside the repository, received in an
issue of aiohikvision or made from what another project's issue recorded: the model and firmware as
reported, the serial numbers and addresses made up. A profile names no issue: it is named by its model
and the first 8 hex digits of its uid, the sha256 of its report, which ties it to the report and its
issue. Of the reports of a model and firmware, the most complete made a profile, and so did each other
that answers a path or a section the ones before it do not.

<!-- device_tables.py: indoor stations test data -->

| Profile | Model | Firmware | UID |
|---|---|---|---|
| [`DS-KH6320-WTE1_2e481b21.json`](tests/fakes/fixtures/reports/DS-KH6320-WTE1_2e481b21.json) | DS-KH6320-WTE1 | V2.2.20 build 230601 | `2e481b21` |
| [`DS-KH8301-WT_1b746055.json`](tests/fakes/fixtures/reports/DS-KH8301-WT_1b746055.json) | DS-KH8301-WT | V1.5.1 build 190613 | `1b746055` |

<!-- /device_tables.py -->

### Indoor stations: still unknown

- Nothing of `hik.indoor_station` was tried on an indoor station yet: the scene, the alarm, the
  relays, the calls, opening a door ([changelog](CHANGELOG.md)).
- Ringing one and showing a notice on its screen, through port 8000, were not tried on a real
  device yet ([The `sdk` extra](README.md#the-sdk-extra)).
- Being one of its extensions (`indoor_extension()`) follows what the Hikvision Doorbell add-on
  says of a DS-KH9310 and a DS-KH9510, and was tested against a double only.
- Whether an indoor station sold under another brand, without the `subDeviceType` `indoor`, shows the
  flags that make it one for the library; one that shows neither is read as a door station.
- Whether every indoor station shows the flags that make it one for the library
  (`isSupportSceneManage`, `isSupportAlarmControlByPhone`): none has sent a report through an issue
  of aiohikvision yet, and the two of the test data hold two documents each, neither of them the
  capabilities that show those flags.

## Other devices

Access control, alarm hubs, encoders, master stations and the rest. The library counts a device as
other (`Kind.OTHER`) when what it says makes it no other kind. It reads, in this order: scenes or an
alarm armed from afar in its capabilities, the `subDeviceType` `indoor` or a model that starts with
`DS-KH` make an [indoor station](#indoor-stations); a door station's `subDeviceType`, a model that
starts with `DS-KD`, `DS-KV` or `DS-KB`, a `deviceType` with `VIS` in it or `Talkback`, or the calls of a
video intercom in its capabilities, a [door station](#door-stations); a recorder's model, the IP
cameras it reaches in its capabilities, or `NVR`, `DVR`, `HVR`, `DVS` or `recorder` in its `deviceType`,
a [recorder](#recorders); `camera` or `dome` in it, or video channels in its capabilities, a
[camera](#cameras). A device of this section may so be read as one of those. Whatever its kind, what
its capabilities show decides what it has: an alarm panel has `hik.alarm_panel`, its partitions,
zones and peripherals, armed, disarmed and bypassed
([An alarm panel](README.md#an-alarm-panel-hikalarm_panel)), when its capabilities show the
security control (`isSupportSecurityCP`) or its model (`DS-PWA`, `DS-PHA`) or `deviceType` (`PWA`, `PHA`)
names a panel: a device that sends no capabilities has none otherwise; an access controller has, at
[level 2](README.md#level-2-hikdevice), the weekly plans of its doors and people, the
fingerprints and faces of its persons and its card readers, and through port 8000 its events as
they happen (`AccessRecord`, [changelog](CHANGELOG.md)).

### Other devices: series

| Prefix | What it is | What we know |
|---|---|---|
| anything else | access control: controllers and terminals of doors, people and cards | A DS-K1T342MFWX terminal (V3.16.1) writes the namespace of its documents without quotes ([Hikvision-Addons #148](https://github.com/pergolafabio/Hikvision-Addons/issues/148)), which the library reads |
| `DS-PWA`, `DS-PHA` | alarm hubs: the AX PRO, the AX Hub and other alarm panels | They say `PWA` or `PHA` in their `deviceType` (a DS-PWA64-L-WE on V1.2.9, [hikaxpro_hacs #178](https://github.com/petrleocompel/hikaxpro_hacs/issues/178); a DS-PHA20-P on V1.3.2, [#56](https://github.com/petrleocompel/hikaxpro_hacs/issues/56)), which makes them panels when their capabilities are missing |
| anything else | encoders, master stations and the rest | Nothing yet |

### Other devices: reports

None yet: [send the report](#send-a-report) of yours.

### Other devices: rules

None yet.

### Other devices: test data

The profiles of `tests/fakes/fixtures` that the fake device serves, each the answers of a real
device, anonymized, made once from a device report kept outside the repository, received in an
issue of aiohikvision or made from what another project's issue recorded: the model and firmware as
reported, the serial numbers and addresses made up. A profile names no issue: it is named by its model
and the first 8 hex digits of its uid, the sha256 of its report, which ties it to the report and its
issue. Of the reports of a model and firmware, the most complete made a profile, and so did each other
that answers a path or a section the ones before it do not.

<!-- device_tables.py: other devices test data -->

| Profile | Model | Firmware | UID |
|---|---|---|---|
| [`DS-K1T341AM_3ce65b0d.json`](tests/fakes/fixtures/reports/DS-K1T341AM_3ce65b0d.json) | DS-K1T341AM | V3.2.30 build 210609 | `3ce65b0d` |
| [`DS-K1T341AM_89e94be1.json`](tests/fakes/fixtures/reports/DS-K1T341AM_89e94be1.json) | DS-K1T341AM | V3.2.30 build 220210 | `89e94be1` |
| [`DS-K1T341M_ff0608e5.json`](tests/fakes/fixtures/reports/DS-K1T341M_ff0608e5.json) | DS-K1T341M | V3.2.30 build 221223 | `ff0608e5` |
| [`DS-K1T342MFWX_f59742a3.json`](tests/fakes/fixtures/reports/DS-K1T342MFWX_f59742a3.json) | DS-K1T342MFWX | V3.16.1 build 230802 | `f59742a3` |
| [`DS-K1T343MWX_cf20350d.json`](tests/fakes/fixtures/reports/DS-K1T343MWX_cf20350d.json) | DS-K1T343MWX | V3.14.0 build 230117 | `cf20350d` |
| [`DS-PHA20-P_4c3c3290.json`](tests/fakes/fixtures/reports/DS-PHA20-P_4c3c3290.json) | DS-PHA20-P | V1.3.2 build 220121 | `4c3c3290` |
| [`DS-PWA32-HG_0c98cabf.json`](tests/fakes/fixtures/reports/DS-PWA32-HG_0c98cabf.json) | DS-PWA32-HG | V1.0.8 build 210809 | `0c98cabf` |
| [`DS-PWA48-E-WB_d2452666.json`](tests/fakes/fixtures/reports/DS-PWA48-E-WB_d2452666.json) | DS-PWA48-E-WB | V1.2.9 build 240621 | `d2452666` |
| [`DS-PWA48-E-WB_a04068a7.json`](tests/fakes/fixtures/reports/DS-PWA48-E-WB_a04068a7.json) | DS-PWA48-E-WB | V1.3.0 build 241205 | `a04068a7` |
| [`DS-PWA48-M-WB_27dc1c52.json`](tests/fakes/fixtures/reports/DS-PWA48-M-WB_27dc1c52.json) | DS-PWA48-M-WB | V1.2.51 build 220309 | `27dc1c52` |
| [`DS-PWA64-L-WE_12f9be84.json`](tests/fakes/fixtures/reports/DS-PWA64-L-WE_12f9be84.json) | DS-PWA64-L-WE | V1.2.9 build 230711 | `12f9be84` |
| [`DS-PWA64-L-WE_53a5614a.json`](tests/fakes/fixtures/reports/DS-PWA64-L-WE_53a5614a.json) | DS-PWA64-L-WE | V1.2.9 build 240516 | `53a5614a` |
| [`DS-PWA64-L-WE_f27a7674.json`](tests/fakes/fixtures/reports/DS-PWA64-L-WE_f27a7674.json) | DS-PWA64-L-WE | V1.2.9 build 240621 | `f27a7674` |
| [`DS-PWA96-M-WB-12V_69b6c24d.json`](tests/fakes/fixtures/reports/DS-PWA96-M-WB-12V_69b6c24d.json) | DS-PWA96-M-WB/12V | V1.2.8 build 230110 | `69b6c24d` |
| [`DS-PWA96-M-WE_93088d99.json`](tests/fakes/fixtures/reports/DS-PWA96-M-WE_93088d99.json) | DS-PWA96-M-WE | V1.2.9 build 240621 | `93088d99` |
| [`DS-PWA96-M2H-WE_0c911468.json`](tests/fakes/fixtures/reports/DS-PWA96-M2H-WE_0c911468.json) | DS-PWA96-M2H-WE | V1.2.88 build 230216 | `0c911468` |

<!-- /device_tables.py -->

### Other devices: still unknown

- No alarm panel was tried yet: neither arming, disarming, bypassing and clearing its alarms with
  `hik.alarm_panel`, nor its configuration (`device.alarm_panel_config`)
  ([changelog](CHANGELOG.md)). Its zones and peripherals are read as the answers AX PRO users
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
