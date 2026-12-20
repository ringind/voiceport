# Changelog
The integration and the firmware share the same version. Details are in the respective [release](https://github.com/ringind/voiceport/releases). [Deutsch](docs/de/CHANGELOG.md)

## 0.9.0 (2026-12-20)
Firmware: no need to flash again.
- **Firmware without building:** Every release now contains a finished image, and there is an [installer for the browser](https://ringind.github.io/voiceport/). You enter the Wi-Fi credentials after flashing, the image contains none. Not yet tested on a device. Building it yourself still works as before.
- **Guides:** simpler installation in five steps, questions and answers, all limits in one table. All docs are up to date in English and German.
- **English is now the main language** of the README, guides, changelog and code comments. German versions are in [README.de.md](README.de.md) and [docs/de](docs/de/README.md). The integration itself still follows the language of Home Assistant.

## 0.8.0 (2026-12-20)
Firmware: flashing again is only needed for announcements and conversations from Home Assistant.
- **Announcements and conversations from Home Assistant** (`assist_satellite.announce`, `start_conversation`, `ask_question`) are played by the selected player. Tested on the device with Sonos, your own audio files (`media_id`) only on a computer.
- **Music Assistant:** Responses and announcements also play while music is playing. Tested after the release with a Sonos speaker, limits: [README](README.md#which-players-work).

## 0.7.0 (2026-12-20)
Firmware: flashing again is recommended.
- Wake word and question without a pause, with "Next-generation voice" in Home Assistant.
- Long responses start while the assistant is still writing.
- "Lower music while listening" is on for new entries.

## 0.6.0 (2026-12-19)
Firmware: no need to flash again.
- Two wake words, selectable in Home Assistant.

## 0.5.0 (2026-12-19)
First published version.
