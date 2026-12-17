# Assets of sip_probe.py

Made once with `make_assets.py` (ffmpeg with libopus, libx264 and drawtext):

- `opus_tone.bin`: the probe's soft test sound (440 Hz 1 s, pause, 880 Hz 1 s, pause) encoded by
  libopus at 16 kHz mono, 40 ms frames, `-application voip`, 32 kbit/s. Each packet is stored as a
  2-byte big-endian length and its bytes. The `opus` step sends them every 40 ms with the RTP
  timestamp +320, as the KD8003 packs its own Opus.
- `door_name.h264`: 4 s of a dark picture with "REDACTED" in white, 640x480 at 10 fps,
  H.264 Constrained Baseline level 3.0, IDR every second with SPS/PPS before each, no B-frames.
  The `vout` step sends it in a loop to see whether the door station's screen shows our video.

# Devices confirmed

`devices_confirmed.json`: the devices the projects built on aiohikvision confirm in their READMEs,
by project (its name and the section of its README that lists them), each device's model and
firmware as the project writes them, and a `note` in each README's language when the model's name
does not say what it is. `scripts/device_tables.py` reads it with the profiles of the test data to
write the tables of the tested devices: run it after changing the file.
