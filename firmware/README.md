# Firmware base
As of 2026-12-20, version 0.7.0. New are the early start of long responses and the base 26.12.0 (card 40). Checked on the device in cards 36 and 38 to 40 ([checks.md](https://github.com/ringind/voiceport/blob/main/docs/checks.md), "Device test" and following). The VoicePort firmware is in [core.yaml](core.yaml). [voiceport.yaml](voiceport.yaml) adds your own Wi-Fi credentials, [voiceport.factory.yaml](voiceport.factory.yaml) the Wi-Fi setup after flashing for the published image. It no longer plays responses internally but hands them over to HA ([uebergabe.yaml](uebergabe.yaml)) and holds the dialog until the external output has ended ([dialog.yaml](dialog.yaml), since card 27, [audio.md](audio.md)). [Deutsch](https://github.com/ringind/voiceport/blob/main/docs/de/firmware/README.md)

## Reference
| Item | Value | Evidence |
| --- | --- | --- |
| Source | `esphome/home-assistant-voice-pe`, release 26.12.0 of 2026-12-18, pre-release | [Release](https://github.com/esphome/home-assistant-voice-pe/releases/tag/26.12.0) |
| Commit | `2d48808b3a5b3be0a236998ca8b5c10830a69d0b` | Tag 26.12.0 |
| ESPHome | 2026.12.1. The release is built with it, `min_version` is 2026.12.0 | [Release](https://github.com/esphome/home-assistant-voice-pe/releases/tag/26.12.0) |
| Framework | ESP-IDF 6.1.1 | Build log |
| Build file | `home-assistant-voice.factory.yaml`, target ESP32-S3 | build.yml |
| XMOS firmware | 1.3.1, pinned by MD5 | `home-assistant-voice.yaml` |

Since card 40 the base is the pre-release 26.12.0 (Daniel's decision, 2026-12-20), because it is the first that allows speaking without a pause after the wake word ([audio.md](audio.md), "Speaking without a pause"). The latest stable release is 26.9.0, and the sections "Building the original" and "Back to the original firmware" refer to it. When a newer stable release appears, raise the commit (three times in `core.yaml`) and the ESPHome version together.

## License
- Code: [ESPHome license](https://github.com/esphome/home-assistant-voice-pe/blob/26.12.0/LICENSE). C++ and runtime code (`.c`, `.cpp`, `.h`, `.hpp`, `.tcc`, `.ino`) under GPLv3, Python and everything else under MIT.
- Sounds in `sounds/`: [CC BY 4.0](https://github.com/esphome/home-assistant-voice-pe/blob/26.12.0/sounds/LICENSE.md), © 2024 Clayton Charles Tapp. Attribution required.
- VoicePort itself is under the [MIT license](../LICENSE). It is compatible with GPLv3 and MIT. This project contains no code of the base but downloads it during the build.
- Finished firmware is linked with the ESPHome runtime code. Anyone who passes it on must fulfill the obligations of the GPLv3 (offer the source code) and credit the sounds. How VoicePort does this: "Published image".
- XMOS firmware 1.3.1, part of the image: [XMOS Public Licence 1](licenses/XMOS.rst). The license text must accompany every copy.

## VoicePort firmware
Run in the folder `firmware/`, requires `git` and [uv](https://docs.astral.sh/uv/):

```sh
cp secrets.example.yaml secrets.yaml   # then enter your own Wi-Fi credentials
uvx --python 3.13 --from esphome==2026.12.1 esphome config voiceport.yaml
uvx --python 3.13 --from esphome==2026.12.1 esphome compile voiceport.yaml
```

The example values are enough for `config` and `compile`. `secrets.yaml` and `.esphome/` are in `.gitignore`. The generated firmware and `.esphome/` contain the Wi-Fi credentials, so do not pass on images you built yourself from `voiceport.yaml`. `esphome run` and `esphome upload` flash the device. When working on this project, they are only allowed with Daniel's approval.

Decisions:
- **The base is `home-assistant-voice.yaml`, not the `factory` file.** The latter offers updates to the original firmware, which would overwrite VoicePort. In `voiceport.yaml` the Wi-Fi credentials come from `secrets.yaml`. `voiceport.factory.yaml` takes over only the Wi-Fi setup through Bluetooth and USB (Improv) from the `factory` file.
- **Pinned to commits** are the base, sounds, `voice_kit` and the models `hey_jarvis`, `hey_mycroft` and `vad`. `okay_nabu` has a version in its link. Not pinned are the model `stop` (link without a version) and transitive Python packages.
- **`dev` is still downloaded but not used.** ESPHome cannot replace the base's entry for `voice_kit`, only add to it. The later entry takes precedence. If `voice_kit` is ever missing on `dev`, `config` fails.
- **`project.name` stays** as in the original, the integration recognizes the device by it. `project.version` is the VoicePort version. The device name and API key (set by HA) are unchanged from the base.
- **No internal speech (cards 24 and 41):** Instead of `external_media_player`, `voice_assistant` uses the silent `vp_relay` ([components/voiceport_relay](components/voiceport_relay/media_player.py)). All places where `voice_assistant.cpp` plays responses or announcements end up there and go to VoicePort. No `speaker:` is set. Until 0.7.0 no player was assigned at all, so there were no announcements: [audio.md](audio.md), "Announcements".
- **Sounds, timers and music stay.** They use `external_media_player` directly. This includes the notice `error_cloud_expired` (8 s, on `cloud-auth-failed`, so an expired cloud login). According to a comment in the base it guides the user, so it is probably spoken (not listened to). It is an error message of the device, not a response, and therefore stays.
- **Announcement format MP3 instead of FLAC:** HA generates the response in the reported announcement format, even without an assignment to the player (`_update_tts_format` in `assist_satellite.py`). Sonos only accepts MP3 and WAV, and MP3 is smaller. Built-in sounds keep playing because every file carries its own type. Both decoders stay included.
- **No wake sound (card 40):** If HA requests the audio around the wake word, the wake sound and the waiting time are dropped, otherwise both stay. The waiting time for the verification is raised from 2 s to 5 s: [audio.md](audio.md), "Speaking without a pause".
- **New switch "Timer ringing":** It comes with the base 26.12.0.
- **Wake words:** They are selected through the fields of the ESPHome integration: [audio.md](audio.md), "Wake words".
- **Handover (card 25):** `on_speech` of the silent player (until 0.7.0 `on_tts_end`) calls `vp_send`, which assigns a new ID per response and sends `esphome.voiceport_tts`. Sequence, return channel and time limits: [protocol.md](../docs/protocol.md). `vp_release_satellite` has been in `dialog.yaml` since card 27, because it needs `va` and the protocol probe has no voice assistant.

Evidence card 41 (2026-12-20): Complete build successful, flash 35.5%, RAM 43.4%. Protocol and dialog probe on the computer without errors. Flashed on the same day.

Evidence card 40 (2026-12-20): Complete build with ESPHome 2026.12.1 successful, flash 35.5%, RAM 43.4%. Flashed and checked with speech (checks.md, "Performance").

The following evidence reflects the state of the respective card, so before the first flash in card 36.

Evidence card 27 (2026-12-19): Complete build of the final version with `dialog.yaml` and `dialog.h` successful, `firmware.factory.bin` 2,922,912 bytes, flash 35.2%, RAM 22.0%. Dialog sequences: audio.md, "Dialog". Not flashed, not checked on the device.

Evidence card 25 (2026-12-19): First complete build, `compile` successful after 940 s. `firmware.factory.bin` 2,920,672 bytes, flash 35.1%, RAM 21.7%. Exactly one handover per response: ESPHome triggers `on_tts_end` once per `TTS_END` (`voice_assistant.cpp`, 869 to 892), exactly one automation is attached to it in the generated `main.cpp`, and the probe on the computer (protocol.md, 22 of 22) sees one event per job. Not flashed, not checked on the device.

Evidence card 24 (2026-12-19): `config` valid. Resolved configuration and generated `main.cpp` compared before and after: in substance only `va->set_media_player(...)` and, when changing from `flac` to `mp3`, the `sample_bytes` value are gone. All sound files and timer triggers are unchanged. Not compiled, not listened to on the device.

Evidence card 23 (2026-12-19) with example values in an empty folder: `config` reports "Configuration is valid!", in the resolved configuration only the unused `voice_kit` entry still refers to `dev`. ESPHome loads `voice_kit` from the pinned commit (module path checked). `compile --only-generate` generates the source code with the correct `project.name`. Not fully compiled (see card 25). Nothing flashed.

## Published image
From version 0.9.0, GitHub builds the image when a release is published, attaches it and puts it into the [web installer](https://ringind.github.io/voiceport/). Sequence and settings: [checks.md](https://github.com/ringind/voiceport/blob/main/docs/checks.md), "CI: firmware".

- **No Wi-Fi credentials:** `voiceport.factory.yaml` and the files it includes contain no `!secret`, and the CI job has no `secrets.yaml`. `tools/release_firmware.py` checks the configuration and then searches the finished image for the values from `secrets.example.yaml` and, if present, `secrets.yaml`.
- **Wi-Fi setup** as with the original: in the browser after flashing (Improv through USB) or with the Home Assistant app (Improv through Bluetooth, confirmed with the center button). Bluetooth is off as long as Wi-Fi is connected.
- **No updates through Home Assistant:** The `update` entity of the original is missing on purpose, it would install the original firmware. There is none of our own yet.
- **GPLv3:** Every release contains the image, `voiceport-firmware-source.tar.gz` (our files, the project generated by ESPHome with all C++ code and libraries, the repositories downloaded) and `voiceport-firmware-licenses.txt` (license texts of all linked components). ESP-IDF, ESPHome itself and the XMOS sources are named in the archive with version and link. This is a careful reading of the licenses, not legal advice.
- **Installer:** [web/index.html](https://github.com/ringind/voiceport/blob/main/web/index.html) with ESP Web Tools 10.5.2, downloaded with a fixed checksum and served from the same page, so no third-party server is involved. The manifest is called "VoicePort", not like the project name of the device. Otherwise ESP Web Tools would treat an original Voice PE as an older version of VoicePort. It asks whether to erase, because it would otherwise always erase and the Wi-Fi credentials would be lost with every update.

Build the same image locally, in the folder `firmware/`. It is then in `dist/firmware/` in the project folder, together with the installer. The second command needs the whole repository:

```sh
uvx --python 3.13 --from esphome==2026.12.1 esphome compile voiceport.factory.yaml
uv run --no-project --python 3.13 python ../tools/release_firmware.py
```

Evidence (2026-12-20): Complete build in an empty folder without `secrets.yaml` on macOS successful, flash 39.7%, RAM 49.6%, image 3,289,568 bytes. Checks, sources, licenses and installer page created, page opened locally in a browser. The resolved configuration of `voiceport.yaml` is the same as before it was split. Not flashed. Wi-Fi setup, installer with a device and the CI run are unchecked.

## Building the original
The tag alone is not reproducible: `home-assistant-voice.yaml` loads the component `voice_kit` and 16 sound files from the branch `dev`. The command switches these 17 references to the tag. Run in the folder `firmware/`, requires `git`, `perl` and [uv](https://docs.astral.sh/uv/):

```sh
git clone --depth 1 --branch 26.9.0 https://github.com/esphome/home-assistant-voice-pe.git build/upstream
cd build/upstream
test "$(git rev-parse HEAD)" = 2644f4c794271d735d182ca7ebf899ed46164f4e
perl -pi -e 's{^(\s*ref:) dev$}{$1 26.9.0}; s{/raw/dev/}{/raw/26.9.0/}' home-assistant-voice.yaml
uvx --python 3.13 --from esphome==2026.6.0 esphome config home-assistant-voice.factory.yaml
uvx --python 3.13 --from esphome==2026.6.0 esphome compile home-assistant-voice.factory.yaml
```

`config` only checks, `compile` builds. Neither accesses the device. `esphome run` and `esphome upload` would flash and are only allowed with Daniel's approval.

Not pinned here are the wake word models (two without a version in the link or only by name) and transitive Python packages.

### Evidence
2026-12-19 on macOS (Apple silicon), Python 3.13.12, ESPHome 2026.6.0, with the 17 switched references: `compile` successful after 13 minutes with an empty cache. Result `firmware.factory.bin` 3,312,256 bytes, official image 3,315,584 bytes. Not bit-identical and not tested on the device. The build ran in a fixed Python environment instead of through `uvx`, the other commands were checked literally. About 5 GB of space needed.

## Back to the original firmware
The factory image of 26.9.0 is called `home-assistant-voice-esp32s3.factory.bin`, SHA-256 `98b7e304e6e91335384a66eaa73aa2bd2dd43c55460cce8694d40e6a7fb9d9da` (according to the release manifest). Alternatively, use the [official installer](https://esphome.github.io/home-assistant-voice-pe/). The way back has not been tried on the device yet (card 36).

Backed up on 2026-12-19 before the first flash in `build/rueckweg/` (in `.gitignore`, only on Daniel's Mac):
- Factory image 26.9.0, checksum matches.
- `vorher_boot_otadata.bin` (from 0x0, 64 KB) and `vorher_app1.bin` (from 0x7d0000, 4 MB): the actual state of the device. Active was `app1` with version 2026.9.2 (ESPHome 2026.9.0), image checksum valid. The `nvs` area (from 0xf90000, Wi-Fi and HA key) was deliberately not backed up.

**Finding when flashing (2026-12-19): `nvs` is lost.** The firmware 2026.9.2 (ESPHome 2026.9.0) contains `nvs_sec_provider`, and there is a key `HMAC_UP` in the chip: it apparently stores `nvs` encrypted. VoicePort (ESPHome 2026.6.0, `CONFIG_NVS_ENCRYPTION` off) cannot read this. `ESP32Preferences::open` then erases `nvs`. Observed: after flashing, the device no longer accepted the HA key, and HA reported that encryption was disabled. The Wi-Fi credentials set up with the app and the device settings are therefore gone too. So Wi-Fi has to be set up again after every way back (Bluetooth or USB). The factory image 26.9.0 does not contain `nvs_sec_provider`.

Restore exactly the old state, in the folder `build/rueckweg/` (flashes, only with approval, not tried):

```sh
uvx --python 3.13 --from esptool esptool --chip esp32s3 --port PORT write-flash 0x0 vorher_boot_otadata.bin 0x7d0000 vorher_app1.bin
```

On USB the device reports the factory MAC, in HA and on Wi-Fi its own MAC from the eFuses. Both are the same device (checked with `espefuse summary`). The values are only stored locally in `build/rueckweg/GERAET.md`.
