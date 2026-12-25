# Changelog
The integration and the firmware share the same version. Details are in the respective [release](https://github.com/ringind/voiceport/releases). [Deutsch](docs/de/CHANGELOG.md)

## 0.13.2 (2026-12-25)
Firmware: flash again if you come from 0.12.2 or older, not after 0.13.0.
- **"Wie bitte?" while a response is playing** also counts if speech recognition hears any wrong word before it. [Results](docs/checks.md#pardon-n8-2026-12-25)

## 0.13.1 (2026-12-25)
Firmware: flash again if you come from 0.12.2 or older, not after 0.13.0. Contains everything from the pre-release 0.13.0.
- **"Pardon?" and "shorter, please"** are tested on the device with a computer voice. Two sentences that speech recognition got slightly wrong now count too. [Results](docs/checks.md#pardon-n8-2026-12-25)

## 0.13.0 (pre-release, 2026-12-25)
Firmware: flash again to get everything. "Interrupting" and "Keep listening" have been tested on the device with a computer voice, "Pardon?" only on a computer.
- **Interrupting:** Say the wake word during a response and go on with your next question. The response ends and the question counts, without saying the wake word again. On by default, switch "Ask while speaking". [How it works](firmware/audio.md#interrupting-2026-12-25)
- **Keep listening:** After every response the Voice PE listens for a few more seconds, with a soft sound. The next question needs no wake word. On by default, switch "Keep listening". [How it works](firmware/audio.md#keep-listening-2026-12-25)
- **"Pardon?" and "shorter, please":** VoicePort says the last response again, a little louder, or only its core. In English and German, only needs the integration. On by default, option **Repeat after "Pardon?"**. [How it works](docs/checks.md#pardon-n8-2026-12-25)
- **"Thinking sound" is on by default.** The new firmware turns it on once, also on devices that already have it off. If you turn it off afterwards, it stays off.
- Built with ESPHome 2026.12.2 instead of 2026.12.1, which only contains fixes.

## 0.12.2 (2026-12-25)
Firmware: flash again if you come from 0.11.2 or older, not after 0.12.0. Contains everything from the pre-releases 0.12.0 and 0.12.1, the functions are unchanged. Tested on the device with Sonos, directly and through Music Assistant. Not tested on the device: the old volume after a crash of Home Assistant.
- **Leave "Let Sonos start before the response" off:** In the test the response did not start noticeably sooner, and one of three responses came twice. The option is off by default. [Results](docs/checks.md#device-test-of-0121-2026-12-25)

## 0.12.1 (pre-release, 2026-12-23)
Firmware: no need to flash again after 0.12.0. Tested on a computer, not yet on the device.
- **Volume in one place:** Lowering while listening and the speech volume now follow the same rules. If you change the volume just before a response starts, or mute the player while the Voice PE listens, your choice stays in more cases. [Architecture](ARCHITECTURE.md#volume)
- **Instructions for the language model:** a text to copy for faster answers, and what slows them down. [Guide](docs/fast_path.md#instructions-for-the-language-model)

## 0.12.0 (pre-release, 2026-12-23)
Firmware: flash again to get everything. The older one keeps working. What is new has been tested on a computer, not yet on the device.
- **Faster start of the response:** VoicePort prepares the output while the assistant is thinking, loads the speech only once and passes it on at once. On simple players the wait for the old volume is gone. [How it works and what you can do](docs/fast_path.md)
- **The Voice PE also speaks** if no player is selected, if the player does not load the response, and with the new firmware if VoicePort does not answer. Until now there was silence. The response is never heard twice.
- **Old volume after a crash:** If Home Assistant stops while the music is lowered, the old volume returns after the start.
- **One speaker through Sonos and Music Assistant** counts as one player. Responses no longer overlap.
- **Switch "Thinking sound"** (new firmware, off by default): a short sound if the response takes longer than a second.
- **Option "Let Sonos start before the response"** (new firmware, off by default): an experiment for an even earlier start.
- **Examples for voice commands:** starting radio stations, adding to and checking off a shopping list of your choice, and a confirmation tone for language models. [Guide](docs/voice_commands.md)

## 0.11.2 (2026-12-21)
Firmware: no need to flash again. Contains everything from the pre-releases 0.11.0 and 0.11.1. Tested on the device with Sonos speakers: the Voice PE as the fallback, switching the output player, the button "Test output" and a further player that stays quiet until the response has ended.

## 0.11.1 (pre-release, 2026-12-21)
Firmware: no need to flash again. Contains everything from the pre-release 0.11.0, tested on the device except for the change below.
- **Further players stay quieter until the response has ended,** for example the TV. Until now they returned to their volume after 2 to 4 seconds, when listening ended, which was hardly audible. A command such as "TV louder" starts from their old volume.

## 0.11.0 (pre-release, 2026-12-20)
Firmware: no need to flash again. What is new has been tested on a computer, not yet on the device.
- **Voice PE speaks if the player fails:** If the player is unavailable or cannot play a response right now, the Voice PE speaks it itself, also in existing entries. Until now the response was skipped. You can turn this off in the options. [Limits](README.md#limits)
- **Entity "Output player":** Select further players in the options, and you or an automation switch which one answers, for example by room.
- **Further players get quieter while listening,** for example the TV.
- **Button "Test output":** plays a test sound through the selected player. If it fails, a message tells you the reason. It replaces the test with YAML during the installation.

## 0.10.1 (2026-12-20)
Firmware: no need to flash again. Contains everything from the pre-release 0.10.0. Tested on the device with a Sonos speaker: a sound instead of a confirmation, "quieter" while music plays and the action `voiceport.stop`.
- **"Quieter" with Music Assistant:** also applies to the old volume if the assistant only knows the second entity of the speaker, for example the one from Sonos.
- **README:** why a stop has no effect with Music Assistant, and which player to select for Sonos instead.

## 0.10.0 (pre-release, 2026-12-20)
Firmware: no need to flash again. What is new has been tested on a computer, not yet on the device.
- **A sound or silence instead of a response:** selectable for sentences that Home Assistant did not recognize and for confirmations, with your own sounds if you like. A single command can ask for silence. [README](README.md#spoken-a-sound-or-silent)
- **Action `voiceport.stop`:** stops responses and announcements from an automation.
- **Stop on Sonos:** Home Assistant offers to enable the button "Cancel announcement" with one click.
- **Same announcement to several Voice PEs** with one player is heard only once.
- **"Quieter" while music plays** now applies to the volume from before you spoke. Until now it could start from the lowered volume or have no effect.
- **More players:** Squeezebox and ESPHome also speak while music plays. Not tested on real players, limits: [README](README.md#which-players-work).
- **Experiment for Sonos:** The speaker can lower the music itself while the Voice PE listens, off by default.
- **README:** comparison with [hass-tts-relay](README.md#alternatives).

## 0.9.0 (2026-12-20)
Firmware: no need to flash again.
- **Firmware without building:** Every release now contains a finished image, and there is an [installer for the browser](https://ringind.github.io/voiceport/). You enter the Wi-Fi credentials after flashing, the image contains none. Building it yourself still works as before.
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
