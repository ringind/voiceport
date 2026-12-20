# VoicePort
Your Voice PE listens. The Home Assistant media player of your choice answers.

**English** · [Deutsch](README.de.md)

VoicePort plays the responses of the [Home Assistant Voice Preview Edition](https://www.home-assistant.io/voice-pe/) (Voice PE) on a media player of your choice, with its own speech volume. Afterwards the music continues at the old volume, as far as the player allows it. It consists of two parts, and you need both:

- **Integration** for Home Assistant (`custom_components/voiceport/`)
- **Firmware** for the Voice PE (`firmware/`). It replaces the original firmware.

> **Development status:** Version 0.8, not yet a stable 1.0. The firmware is based on a pre-release of the original firmware (26.12.0). Tested with one Voice PE and one Sonos speaker, directly and through Music Assistant, not with other players. The way back to the original firmware has not been tried yet. VoicePort is not a project of Home Assistant or Nabu Casa.

[Changes to the Voice PE](#what-changes-on-the-voice-pe) · [Player limits](#which-players-work) · [Installation](#installation) · [Updating](#updating) · [Permissions and privacy](#permissions-and-privacy) · [Troubleshooting](#troubleshooting) · [Original firmware](#back-to-the-original-firmware) · [Uninstalling](#uninstalling)

## What changes on the Voice PE
- Only the selected player plays responses. If it or Home Assistant fails, there is no response. The Voice PE does not step in.
- Sounds, timers and music on the Voice PE stay.
- The button, the wake word or "Stop" end the response. If the assistant asks a follow-up question, the Voice PE then listens without a wake word.
- **Announcements and conversations from Home Assistant** (`assist_satellite.announce`, `assist_satellite.start_conversation`, `assist_satellite.ask_question`) are also played by the selected player. The Voice PE itself plays the chime before them, at its own volume. `preannounce: false` turns it off. After the announcement of a conversation, the Voice PE listens without a wake word. This needs firmware 0.8.0 or later, and for your own audio files (`media_id`) also integration 0.8.0 or later. Tested on the device (with Sonos): text announcements with and without a chime, also while music plays, and a conversation with an answer. Your own audio files have only been tested on a computer.
- If a question does not come about (stop, player error or muted microphone), the Voice PE does not listen. `ask_question` then keeps waiting for an answer, so set a time limit in automations.
- **Wake words:** As with the original firmware, you select up to two in Home Assistant on the Voice PE, in the fields "Wake word" and "Wake word 2". The second one starts "Assistant 2", and "No wake word" turns a field off. Two words at the same time have been tested on the device. Not tested there yet are "No wake word" in the second field and whether the second word really starts "Assistant 2". VoicePort uses an internal function of Home Assistant for this. If an update changes it, the words selected last stay active until VoicePort is adapted.
- Long responses start while the assistant is still writing, as with the original. This only works if the text-to-speech engine can stream audio. It has been tested with Home Assistant Cloud and Sonos.
- The Voice PE no longer offers updates of the original firmware. You build and flash new VoicePort versions yourself.
- **Wake word and question without a pause:** Works from version 0.7 if "Next-generation voice" is on in Home Assistant ([step 5](#5-select-wake-words-and-test-the-response)). There is then no wake sound, and only the light shows that the Voice PE is listening.

## Which players work
When in doubt, VoicePort leaves the current playback alone and skips the response. The LED ring then lights up red for about 1 second.

| Player | Nothing playing | Music playing | Music paused |
| --- | --- | --- | --- |
| **Sonos** | Response | Response, Sonos lowers the music itself | Response, music stays paused |
| **Music Assistant** (from version 0.8.0, tested with a Sonos speaker) | Response | Response, Music Assistant lowers or pauses the music and resumes it | Response, music stays paused |
| **Others, simple media** (web radio or a file via `http(s)` or a media source) | Response | Response, then the media starts again. Files at the old position, radio live | No response |
| **Others with a possible queue** (can skip tracks, shuffle or enqueue, for example many streaming players) | Response | No response | No response |
| **Groups in Home Assistant**, players that cannot play media or only have an assumed state | Never | Never | Never |

There is also no response
- if the player is unavailable or does not report its state clearly,
- if a speech volume is set but Home Assistant cannot change or restore the volume of the player,
- on Sonos and Music Assistant, if the speech volume is 0,
- on Sonos, if the speaker does not support announcements (older models),
- if other players are playing video, a playlist or media that only the provider's app can start (for example `spotify:`).

Without a speech volume, the volume of the player stays unchanged, and Sonos then chooses it itself. If you change the volume during a response, your choice applies.

**With Music Assistant**, its announcement settings for the respective player apply as well: by default it limits the speech volume to 15 to 75%. Without a speech volume, it chooses the volume itself. A stop on the Voice PE does not cancel the announcement there, it speaks to the end. A player that was off stays on after the response.

VoicePort lowers playing music to 30% of its volume while the Voice PE listens, so that it understands you better. You can turn this off in the options. Entries set up before 0.7.0 keep their setting. The old volume is back before the response. This only works if Home Assistant knows the volume of the player and can change it.

## Installation
The order matters: the firmware comes last, because without the integration set up there are no responses at all.

### Requirements
- Home Assistant 2026.12.2 or later and an account with administrator rights
- A Voice PE with the original firmware, set up in Home Assistant through **ESPHome**. It must already answer you. If it does not, the [Voice PE guide](https://www.home-assistant.io/voice-pe/) helps.
- A media player in Home Assistant that [is supported](#which-players-work)
- For the firmware: a computer with macOS or Linux, a USB-C data cable, [uv](https://docs.astral.sh/uv/), `git`, about 5 GB of space and your Wi-Fi credentials (2.4 GHz). The first build took about 15 minutes in our test.

### 1. Check the player with a test announcement
You can do this before changing anything on the Voice PE. Stop the music on the player first, because the test announcement may replace it.

1. Open **Settings > Tools > Actions** and switch to **YAML mode**.
2. Replace both entities with your own and perform the action:

```yaml
action: tts.speak
target:
  entity_id: tts.your_text_to_speech
data:
  media_player_entity_id: media_player.your_player
  message: This is a test announcement.
```

If you hear nothing, the player usually cannot reach Home Assistant. Check the local URL under **Settings > System > Network**: the player must be able to open it. Only continue once you can hear the announcement.

### 2. Install the integration
**Through the Marketplace** (built in since Home Assistant 2026.11, formerly HACS). For repositories outside the catalog, the Marketplace requires a connected GitHub account.

1. Open **Settings > Marketplace**. The first time, read and accept the warning.
2. If you have not done so yet, connect GitHub: **Settings > Devices & services > Marketplace**, three dots menu, **Reconfigure**.
3. In the Marketplace, select **Add from link** in the upper right, enter `https://github.com/ringind/voiceport` and add it. If asked for the type, select Integration.
4. Open VoicePort and select **Install**.

Step 3 also works through this link: [Open VoicePort in the Marketplace](https://my.home-assistant.io/redirect/hacs_repository/?owner=ringind&repository=voiceport&category=integration).

**By hand:** Unpack `voiceport.zip` from the [latest release](https://github.com/ringind/voiceport/releases/latest) into the folder `custom_components/voiceport` in the configuration folder of Home Assistant, so that `custom_components/voiceport/manifest.json` is next to `configuration.yaml`. Then restart Home Assistant.

### 3. Set up the integration
1. Select **Settings > Devices & services > Add integration** and then **VoicePort**.
2. Select your Voice PE. Add a separate entry for each further Voice PE.
3. In the options of the new entry (gear icon), select the **Media player**. **Lower music while listening** is already on there and can be turned off.
4. On the device page of the Voice PE, set the **Speech volume**. Start low, for example at 20%.
5. Sonos only: on the device page of the speaker, enable the button **Cancel announcement**. It is disabled by default. Without it, Sonos speaks to the end after a stop.

Until the new firmware is installed, the Voice PE keeps answering itself.

### 4. Build and flash the firmware
Read [Back to the original firmware](#back-to-the-original-firmware) first. Unpack `voiceport-firmware.zip` from the same [release](https://github.com/ringind/voiceport/releases/latest) as the integration (or clone this repository). It contains the sources, not a ready-made image, because built firmware contains your Wi-Fi credentials. Then, in the `firmware/` folder:

1. Create `secrets.yaml` and enter your Wi-Fi credentials. They only come from this file. This firmware has no setup through Bluetooth or the app.

   ```sh
   cp secrets.example.yaml secrets.yaml
   ```

2. Check and build. This does not change the device yet.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.1 esphome config voiceport.yaml
   uvx --python 3.13 --from esphome==2026.12.1 esphome compile voiceport.yaml
   ```

3. Connect the Voice PE by USB and flash it. **This command replaces the original firmware.** If there are several ports, it asks for the right one. Do not unplug the cable until it is done.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.1 esphome upload voiceport.yaml --device SERIAL
   ```

4. Wait until the Voice PE is available in Home Assistant again. Its name and entities are kept. Depending on the previous firmware, the first start erases the settings on the device, including the key of Home Assistant. ESPHome then reports that the device has disabled encryption. Right after flashing you can confirm this. According to the source code, Home Assistant then sets a key again.

`secrets.yaml`, the `.esphome/` folder and the built firmware contain your Wi-Fi password. Do not share them.

### 5. Select wake words and test the response
1. On the device page of the Voice PE, select the **Wake word** and, if you like, **Wake word 2**. After the first flash it is "Okay Nabu".
2. If you like, turn on speaking without a pause: **Settings > System > Labs**, **Next-generation voice**. With Home Assistant OS, this installs the "Voice Support" app automatically. With a container, you have to run it yourself ([guide](https://www.home-assistant.io/integrations/voice_support/)). It first downloads about 174 MB and verifies "Okay Nabu", "Hey Jarvis" and "Hey Mycroft". If another word is active, the wake sound and the short pause stay.
3. Without music: say the wake word and ask "What time is it?". Without step 2, only speak after the sound. The response comes from the selected player only.
4. Adjust the speech volume and repeat.
5. With music, if your player can do this according to the [table](#which-players-work): music at 22%, speech at 45%. After the last word, the same media continues at 22%.
6. Ask for something longer and cancel the response with the button on the Voice PE.

## Updating
The [changelog](CHANGELOG.md) and the respective [release](https://github.com/ringind/voiceport/releases) tell you what changes and whether the firmware is affected.

1. **Integration:** Open VoicePort in the Marketplace and update it, then restart Home Assistant. The player, speech volume and options are kept.
2. **Firmware:** Only needed if the release says so. Then build and flash with the new sources and your `secrets.yaml` as in [step 4](#4-build-and-flash-the-firmware). For 0.8.0 it is only needed if you want to use announcements and conversations from Home Assistant. For Music Assistant, the new integration is enough. If you come from a version before 0.7.0, it is recommended: only since then do long responses start earlier and does speaking without a pause work. The first build then takes longer again, because ESPHome 2026.12.1 downloads new tools.

**Installed by hand and now switching to the Marketplace:** Back up the folder `custom_components/voiceport`, keep the entry under **Devices & services** and install VoicePort through the Marketplace as in [step 2](#2-install-the-integration). It replaces the folder. Then restart Home Assistant.

## Permissions and privacy
- **In Home Assistant:** Only administrators can set it up. Like every custom integration, VoicePort runs with full access inside Home Assistant. It only controls the selected player, its Sonos button for canceling and the status action of the Voice PE.
- **On the Voice PE:** The ESPHome option that allows a device to perform Home Assistant actions is not needed and can stay off.
- **On the network:** The player loads the response directly from Home Assistant. VoicePort does not use a cloud service of its own.
- **Response addresses:** The address (URL) of a response contains an access token. Anyone who knows it can fetch the response without logging in until it expires after a few minutes. VoicePort does not log it. However, Home Assistant stores it in the recorder database and logs it at log level DEBUG, as does the device log of the Voice PE. So check logs before sharing them.

If you do not want the addresses in the database, add this to `configuration.yaml` and restart. Extend an existing `recorder:` section, do not create a second one:

```yaml
recorder:
  exclude:
    event_types:
      - esphome.voiceport_tts
```

## Troubleshooting
| What you see | What to check |
| --- | --- |
| The Voice PE still answers itself | The original firmware is running. The diagnostics show `has_voiceport_firmware: false`. |
| LED ring red for about 1 second, no response | Is a player selected in the options? Does it fit the [table](#which-players-work)? |
| No response, red only after about 5 seconds | The integration is missing or disabled, or Home Assistant cannot be reached. |
| No response, red only after about 20 seconds | The player cannot reach Home Assistant. Repeat the test announcement from step 1. |
| The beginning of the question is missing | Without "Next-generation voice", only speak after the wake sound, see [step 5](#5-select-wake-words-and-test-the-response). |
| The wake sound plays despite "Next-generation voice" | Is the "Voice Support" app running? Can it verify all selected wake words? |
| A message under **Settings > System > Repairs** | The player is missing or not supported. The message tells you the next step. |

**Diagnostics:** **Settings > Devices & services > VoicePort**, three dots menu of the entry, **Download diagnostics**. `next_response` shows how a response would be played now or why not, for example `queue` (possible queue) or `paused`. It contains the entity ID of the player, but no titles, addresses or MAC.

**Log:** VoicePort writes the reason for skipped responses at level INFO ("not played on"). Turn it on in `configuration.yaml`:

```yaml
logger:
  logs:
    custom_components.voiceport: info
```

## Back to the original firmware
1. Connect the Voice PE by USB.
2. Open the [official installer](https://esphome.github.io/home-assistant-voice-pe/) in a browser with Web Serial, such as Chrome or Edge on a computer.
3. Connect, select the port of the Voice PE and install. 26.9.0 is the latest stable release, you find it under "Install Specific Version".
4. If the installer asks whether to erase the storage, both answers are possible. Expect to set up Wi-Fi again afterwards, because the old settings can be lost when switching to VoicePort.
5. Ask a test question. The Voice PE answers itself again.

The integration may stay installed, it just has nothing to do. Checksum of the factory image: [firmware/README.md](firmware/README.md#back-to-the-original-firmware).

## Uninstalling
Firmware first, otherwise the Voice PE stays silent.

1. [Install the original firmware](#back-to-the-original-firmware) and check it with a question.
2. **Settings > Devices & services > VoicePort**: delete each entry through its three dots menu. The "Speech volume" entity disappears with it. Home Assistant gives a general warning about deleting devices, but the Voice PE stays set up in ESPHome.
3. Open VoicePort in the Marketplace, three dots menu, **Uninstall**. Then remove the link under **Add from link**. If you installed by hand, delete the folder `custom_components/voiceport` instead.
4. Restart Home Assistant.
5. Undo your own additions: `recorder:` and `logger:` in `configuration.yaml`, and the "Cancel announcement" button on Sonos.
6. On the computer, delete `firmware/secrets.yaml` and `firmware/.esphome/`, they contain the Wi-Fi password.

## Development
Both parts are in this repository. Technical docs: [protocol](docs/protocol.md), [checklist](docs/checks.md), [firmware](firmware/README.md), [tests](tests/README.md), [roadmap](ROADMAP.md). English is the main language. German translations are in [docs/de](docs/de/README.md).

1. Clone the repository and open the folder in your coding assistant. Use [START.md](START.md) as the prompt.
2. After each completed step you can clear the chat and write "continue" in the same folder. Assistants that do not read AGENTS.md automatically need its content as a permanent project rule. Take the files, including STATUS.md, with you when you change computers.
3. `python next.py` (Python 3) shows only the current card. The assistant updates STATUS.md after a passed test.
4. `python tools/package.py` builds separate archives for the integration and the firmware in `dist/`, see the [checklist](docs/checks.md), "Packages".

## License
VoicePort is under the [MIT license](LICENSE). The firmware is based on [home-assistant-voice-pe](https://github.com/esphome/home-assistant-voice-pe) and [ESPHome](https://github.com/esphome/esphome), which are downloaded during the build and have their own licenses (GPLv3 and MIT, sounds CC BY 4.0). Built firmware is therefore also subject to the GPLv3: [firmware/README.md](firmware/README.md#license).
