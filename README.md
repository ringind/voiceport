# VoicePort
Your Voice PE listens. The Home Assistant media player of your choice answers.

**English** · [Deutsch](README.de.md)

▶ **[Watch the VoicePort video on YouTube](https://youtu.be/vARNSBvoVkI)**

## In short
- **What it does:** VoicePort plays the responses of the [Home Assistant Voice Preview Edition](https://www.home-assistant.io/voice-pe/) (Voice PE) on a media player of your choice, with its own speech volume. Afterwards the music continues at the old volume, as far as the player allows it.
- **Two parts, you need both:** an **integration** for Home Assistant (`custom_components/voiceport/`) and a **firmware** for the Voice PE (`firmware/`) that replaces the original one.
- **Good to know first:** It works best with Sonos and Music Assistant. With many other players the Voice PE itself has to speak while music is playing, see [Which players work](#which-players-work) and [Limits](#limits).
- **How to install:** check the player, install the integration, then the firmware, in [five steps](#installation). You can go [back to the original firmware](#back-to-the-original-firmware).

## What makes VoicePort special
- **Your speakers instead of the small one in the Voice PE:** The response comes from a Home Assistant media player you choose, at a speech volume of its own.
- **Music is treated with care:** It gets quieter while you speak and continues afterwards as before. When in doubt, VoicePort leaves your queue alone, and the Voice PE speaks itself.
- **The Voice PE stays a full voice assistant:** follow-up questions, "Stop", timers, two wake words, announcements and conversations from Home Assistant, and long responses that start while the assistant is still writing.
- **As quiet as you like:** Replace confirmations with a short sound, stay silent after a false activation, and use [your own sounds](#spoken-a-sound-or-silent).
- **Everything in Home Assistant:** set up through the interface in English or German, with diagnostics and repair messages. No cloud service of its own and no YAML needed.
- **Firmware without building:** installed in the browser. The published image contains no Wi-Fi credentials and comes with its complete source code.
- **Open and traceable:** pinned versions, automated tests for every change, and a [checklist](docs/checks.md) with the evidence for every decision. What has not been tested is stated as such.
- **Made for working with a coding assistant:** small cards, saved progress and fixed rules, see [Development](#development).

> **Development status:** Version 0.13, not yet a stable 1.0. The firmware is based on a pre-release of the original firmware (26.12.0). Tested with one Voice PE and one Sonos speaker, directly and through Music Assistant, not with other players. What is new in 0.13 has been tested on the device with a computer voice, not with a real one. The old volume after a crash of Home Assistant has not been tested there. The way back to the original firmware with the official installer worked on the device. VoicePort is not a project of Home Assistant or Nabu Casa.

[Changes to the Voice PE](#what-changes-on-the-voice-pe) · [Players](#which-players-work) · [Spoken, a sound or silent](#spoken-a-sound-or-silent) · [Limits](#limits) · [Installation](#installation) · [Q&A](#questions-and-answers) · [Alternatives](#alternatives) · [Updating](#updating) · [Permissions and privacy](#permissions-and-privacy) · [Troubleshooting](#troubleshooting) · [Original firmware](#back-to-the-original-firmware) · [Uninstalling](#uninstalling)

## What changes on the Voice PE
- The selected player plays the responses. The Voice PE only speaks itself if the player fails. Sounds, timers and music on the Voice PE stay.
- The button or "Stop" end the response. If the assistant asks a follow-up question, the Voice PE then listens without a wake word.
- **Interrupting:** Say the wake word during a response and go on with your next question: "Okay Nabu, and tomorrow?" The response ends and the question counts. If you pause after the wake word, it waits for about half a second until the speaker is silent and then listens. If the speaker is very loud at the Voice PE, the question can be misunderstood. The switch **Ask while speaking** on the device page turns this off, the wake word then only ends the response.
- **Keep listening:** After a response, the Voice PE listens for about five more seconds. A soft sound and the light show it. "And at the weekend?" then needs no wake word. If nobody speaks, it ends silently. Only somebody who is about as loud as the wake word was counts, so that the TV or a conversation further away is usually ignored. After five questions in a row without a wake word, you have to say it again. The switch **Keep listening** on the device page turns this off, and turning off **Wake sound** removes the soft sound.
- **"Pardon?" and "shorter, please":** "Pardon?" says the last response again, a little louder. "Shorter, please" only says its core. Right after the response this needs no wake word. Also "What did you say?", "Say that again" or "Summarize that", and the same in German. Your speech volume stays as it is. You can turn this off in the options with **Repeat after "Pardon?"**.
- **Announcements and conversations from Home Assistant** (`assist_satellite.announce`, `assist_satellite.start_conversation`, `assist_satellite.ask_question`) are also played by the selected player. The Voice PE itself plays the chime before them, at its own volume. `preannounce: false` turns it off. After the announcement of a conversation, the Voice PE listens without a wake word.
- **Wake words:** As with the original firmware, you select up to two in Home Assistant on the Voice PE, in the fields "Wake word" and "Wake word 2". The second one starts "Assistant 2", and "No wake word" turns a field off.
- Long responses start while the assistant is still writing, as with the original.
- **Wake word and question without a pause:** Works if "Next-generation voice" is on in Home Assistant ([step 5](#5-select-wake-words-and-test-the-response)). There is then no wake sound, and only the light shows that the Voice PE is listening.
- VoicePort lowers playing music to 30% of its volume while the Voice PE listens, so that it understands you better. The old volume is back before the response. You can turn this off in the options.
- **The TV gets quieter too, if you like:** Under **Also lower these players during a question** you select further players. They get quieter as soon as the Voice PE listens, and their old volume returns when the response has ended. If you change their volume by voice, for example "TV louder", that starts from their old volume.
- **Thinking sound:** The Voice PE plays a short sound if the response takes longer than a second. You can turn it off on the device page with the switch **Thinking sound**.
- **"Quieter" while music plays** applies to the volume you had before you spoke, not to the lowered one.
- **Several Voice PEs, one player:** If the same announcement goes to several Voice PEs with the same player within 5 seconds, it is heard once. It also ends on all of them if you stop it.
- **If the player fails,** the Voice PE speaks the response itself, see [Limits](#limits). You can turn this off in the options with **Voice PE speaks if the player fails**. Then the response is skipped, and the LED ring lights up red for about 1 second.

## Which players work
When in doubt, VoicePort leaves the current playback alone. Where the table says "No response" or "Never", the player stays silent and the Voice PE speaks the response itself, unless you have turned that off.

| Player | Nothing playing | Music playing | Music paused |
| --- | --- | --- | --- |
| **Sonos** | Response | Response, Sonos lowers the music itself | Response, music stays paused |
| **Music Assistant** (tested with a Sonos speaker) | Response | Response, Music Assistant lowers or pauses the music and resumes it | Response, music stays paused |
| **Squeezebox** (not tested on a real player) | Response | Response, Squeezebox pauses the music and resumes it | Response, music stays paused |
| **ESPHome** with separate channels for media and announcements (not tested on a real player) | Response | Response over the music, at the volume of the music | Response at the volume of the music, music stays paused |
| **Others, simple media** (web radio or a file via `http(s)` or a media source) | Response | Response, then the media starts again. Files at the old position, radio live | No response |
| **Others with a possible queue** (can skip tracks, shuffle or enqueue, for example many streaming players) | Response | No response | No response |
| **Groups in Home Assistant**, players that cannot play media or only have an assumed state | Never | Never | Never |

Without a speech volume, the volume of the player stays unchanged, and Sonos and Music Assistant then choose it themselves. If you change the volume during a response, your choice applies.

## Spoken, a sound or silent
You can shorten responses in the options of the VoicePort entry, separately for each Voice PE. By default everything is spoken.

| Option | Applies to | Choices |
| --- | --- | --- |
| **If no command was recognized** | "Sorry, I couldn't understand that", for example after a false activation | speak, sound, silent |
| **After a completed command** | "Turned on the light" and similar confirmations | speak, sound, silent |

Both only apply to what Home Assistant handles itself. Answers to questions, errors with a reason and follow-up questions are always spoken, and so is every response of a language model. If your assistant is a language model, it also answers the sentences that Home Assistant does not recognize, so the first option then has no effect.

**Your own sounds:** Put `confirm.mp3` and `error.mp3` (or `.wav`) into the folder `voiceport/sounds` in the configuration folder of Home Assistant. They apply immediately. Without them VoicePort uses two short built-in sounds. They play on the selected player at the speech volume.

**Silent for a single command:** An intent of your own can ask for silence with a card, independent of the options. Example for `configuration.yaml`, then restart:

```yaml
conversation:
  intents:
    StartRadio:
      - "start the radio"
intent_script:
  StartRadio:
    action:
      - action: media_player.play_media
        target:
          entity_id: media_player.your_player
        data:
          media_content_id: http://your.radio/stream.mp3
          media_content_type: music
    speech:
      text: "OK"
    card:
      type: voiceport
      title: silent
      content: ""
```

**Stop from an automation:** The action `voiceport.stop` stops the running and waiting responses and announcements, for example when the doorbell rings. It returns when the players are restored. With `device_id` it only applies to certain Voice PEs.

```yaml
action: voiceport.stop
```

**Quieter at night:** This automation lowers the speech volume in the evening and raises it again in the morning. Create a new automation, select **Edit in YAML** in the three dots menu, paste the text and replace the entity (twice) with the **Speech volume** of your Voice PE. Adjust the times and values, they are percentages. Do not use 0, some players then give [no response](#limits). With Music Assistant, its own lower limit of 15% applies. The chime before announcements is not affected, the Voice PE plays it itself.

```yaml
alias: Voice PE quieter at night
triggers:
  - trigger: time
    at: "22:00:00"
    id: night
  - trigger: time
    at: "07:00:00"
    id: day
actions:
  - if:
      - condition: trigger
        id: night
    then:
      - action: number.set_value
        target:
          entity_id: number.your_voice_pe_speech_volume
        data:
          value: 10
    else:
      - action: number.set_value
        target:
          entity_id: number.your_voice_pe_speech_volume
        data:
          value: 25
```

**Another player by room or time:** In the options, select one or more **Further players to switch to**. The device of the Voice PE then has the entity **Output player**. You or an automation switch with it which player answers. Its choices are entity IDs. A switch applies from the next question, a response that has already been asked for stays on its player.

```yaml
alias: Voice PE answers on the soundbar while the TV is on
triggers:
  - trigger: state
    entity_id: media_player.your_tv
actions:
  - action: select.select_option
    target:
      entity_id: select.your_voice_pe_output_player
    data:
      option: >-
        {{ 'media_player.your_player'
           if is_state('media_player.your_tv', ['off', 'standby', 'unavailable'])
           else 'media_player.your_soundbar' }}
```

**More examples:** starting radio stations, a shopping list of your choice and a confirmation tone for language models, ready to copy with German sentences: [voice commands](docs/voice_commands.md).

## Limits
| Area | Limit |
| --- | --- |
| **Failure** | If Home Assistant fails, there is no response. If only VoicePort does not answer, the Voice PE speaks itself after 2 to 15 seconds. If the player fails, the Voice PE speaks itself, unless you have turned that off. |
| **Voice PE speaks if the player fails** | On by default, but so far only tested with a simulated Voice PE. It steps in if no player is selected, or if the player is unavailable, cannot play a response right now, for example because of a queue, or does not load it within 5 to 15 seconds. It speaks at its own volume, not at the speech volume. It does not step in at speech volume 0, or once the player has loaded the response, because you could then hear it twice. |
| **Player state** | No response if the player is unavailable or does not report its state clearly. |
| **Speech volume** | No response if one is set but Home Assistant cannot change or restore the volume of the player. On Sonos, Music Assistant and Squeezebox, also none at speech volume 0. |
| **Sonos** | No response on speakers that do not support announcements (older models). |
| **Music Assistant** | Its own announcement settings apply as well: by default it limits the speech volume to 15 to 75%. A stop on the Voice PE or with `voiceport.stop` does not cancel the announcement, it speaks to the end. For a Sonos speaker, select the one of the Sonos integration instead, there the stop works, even if Music Assistant plays the music. A player that was off stays on after the response. |
| **Squeezebox and ESPHome** | Built from their source code and only tested with simulated players. ESPHome speaks over music at the volume of the music, not at the speech volume, and cannot cancel the response. |
| **Other players** | No response while they play video, a playlist or media that only the provider's app can start (for example `spotify:`). |
| **Lowering music while listening** | Only works if Home Assistant knows the volume of the player and can change it. Many TVs do not allow that if a soundbar plays the sound. Then select the soundbar. If Home Assistant crashes while you speak, the players stay quiet until it has started again. |
| **Let Sonos lower the music itself** | An experiment, off by default and not tested on a real speaker. Instead of changing the volume, VoicePort plays up to 15 seconds of silence as an announcement. Needs the button "Cancel announcement", otherwise the volume is changed as usual. |
| **Let Sonos start before the response** | An experiment, off by default and not recommended: in the device test with Sonos the response did not start noticeably sooner, and one of three responses came twice. The speaker plays silence while the assistant is thinking. The music stays quieter during that time. Needs the button "Cancel announcement" and has no effect together with **Let Sonos lower the music itself**. [Details](docs/fast_path.md) |
| **Sound or silence instead of a response** | VoicePort reads what the assistant did from internal debug data of Home Assistant. If an update changes it, every response is spoken. |
| **Repeat after "Pardon?"** | Only the last response, for 10 minutes, and no announcements. If a language model has just asked you something, "Pardon?" goes to the model, which then answers itself, at the normal volume. If the Voice PE speaks because the player fails, it is not louder. If another device asks the same during your question, Home Assistant only confirms it there. |
| **Announcements and conversations** | Tested on the device (with Sonos): text announcements with and without a chime, also while music plays, and a conversation with an answer. Your own audio files (`media_id`) have only been tested on a computer. |
| **`ask_question`** | If the question does not come about (stop, player error or muted microphone), the Voice PE does not listen and the action keeps waiting. Set a time limit in automations. |
| **Wake words** | Two at the same time have been tested on the device, but not "No wake word" in the second field or whether the second word really starts "Assistant 2". VoicePort uses an internal function of Home Assistant for this. If an update changes it, the words selected last stay active until VoicePort is adapted. |
| **Early start of long responses** | Only if the text-to-speech engine can stream audio. Tested with Home Assistant Cloud and Sonos. |
| **Firmware updates** | The Voice PE no longer offers updates of the original firmware, and VoicePort updates do not show up in Home Assistant either. You install them [by USB](#updating). |

## Installation
Plan about half an hour. Keep to the order: check the player, set up the integration, and only then change the firmware. Until step 4 the Voice PE keeps answering itself, so you can stop at any point before that.

| Step | What you do | Where |
| --- | --- | --- |
| 1 | Check that the player is suitable | Home Assistant |
| 2 | Install the integration | Home Assistant |
| 3 | Connect the Voice PE and the player, test the output | Home Assistant |
| 4 | Install the firmware | Computer with USB |
| 5 | Select wake words and test | Home Assistant and Voice PE |

### Requirements
- Home Assistant 2026.12.2 or later and an account with administrator rights
- A Voice PE that is set up in Home Assistant through **ESPHome** and already answers you. If it does not, the [Voice PE guide](https://www.home-assistant.io/voice-pe/) helps.
- A media player in Home Assistant that [is supported](#which-players-work)
- For step 4: a computer with Chrome or Edge, a USB-C data cable (not just a charging cable) and your Wi-Fi name and password (2.4 GHz)

### 1. Check the player
Look up your player in the [table](#which-players-work). It fits if there is a response while nothing is playing. If the same speaker is available several times, for example through Sonos and Music Assistant, the Sonos one is the better choice, because a response can be stopped there.

**Done when** you know which player to select. Whether it can really play sound from Home Assistant, you test in step 3 with a button, before you change the firmware.

### 2. Install the integration
**Through the Marketplace** (recommended):

1. Connect GitHub once, if you have not done so yet: **Settings > Devices & services > Marketplace**, three dots menu, **Reconfigure**. The Marketplace requires this for repositories outside its catalog.
2. Click [Open VoicePort in the Marketplace](https://my.home-assistant.io/redirect/hacs_repository/?owner=ringind&repository=voiceport&category=integration). If the link does not work: **Settings > Marketplace**, **Add from link** in the upper right, enter `https://github.com/ringind/voiceport`, type Integration.
3. Open VoicePort and select **Install**.
4. Restart Home Assistant.

**By hand** (without the Marketplace): Unpack `voiceport.zip` from the [latest release](https://github.com/ringind/voiceport/releases/latest) into the folder `custom_components/voiceport` in the configuration folder of Home Assistant. The file `custom_components/voiceport/manifest.json` must then exist. Restart Home Assistant.

**Done when** VoicePort appears under **Settings > Devices & services > Add integration**.

### 3. Set up the integration
1. Select **Settings > Devices & services > Add integration** and then **VoicePort**.
2. Select your Voice PE. Add a separate entry for each further Voice PE.
3. Open the options of the new entry (gear icon) and select the **Media player**. **Lower music while listening** is already on there and can be turned off.
4. On the device page of the Voice PE, set the **Speech volume**. Start low, for example at 20%.
5. Sonos only: Home Assistant shows a message under **Settings > System > Repairs**. Open it and submit to enable the button **Cancel announcement** of the speaker. It is disabled by default. Without it, Sonos speaks to the end after a stop. Home Assistant reloads Sonos about 30 seconds later.

6. Stop the music on the player and press **Test output** on the device page of the Voice PE. Four short notes come from the player at the speech volume. If something is wrong, Home Assistant shows a message with the reason. If the player cannot reach Home Assistant, check the local URL under **Settings > System > Network**: the player must be able to open it.

**Done when** you hear the test sound. The Voice PE still answers itself, that is correct at this point.

### 4. Install the firmware
**This step replaces the original firmware.** Read [Back to the original firmware](#back-to-the-original-firmware) first. Installing the published image worked on our Voice PE, coming from the original firmware 26.9.0.

1. Connect the Voice PE to the computer by USB.
2. Open the [VoicePort installer](https://ringind.github.io/voiceport/) in Chrome or Edge.
3. Select **Install VoicePort**, choose the port of the Voice PE and follow the steps. Do not unplug the cable until it is done.
4. Enter your Wi-Fi name and password when asked. They go through the cable directly to the Voice PE. If you miss the question, set up Wi-Fi with the Home Assistant app through Bluetooth, as with a new Voice PE.
5. Wait until the Voice PE is available in Home Assistant again. Its name and entities are kept.
6. If ESPHome reports that the device has disabled encryption, confirm this. It happens because the first start can erase the old settings, including the key of Home Assistant. Home Assistant then sets a new one by itself.

**Done when** the Voice PE is available in Home Assistant again. If the installer does not work for you, download `voiceport-voice-pe.factory.bin` from the [latest release](https://github.com/ringind/voiceport/releases/latest) and install this file with [ESPHome Web](https://web.esphome.io/), or [build the firmware yourself](#build-the-firmware-yourself).

### 5. Select wake words and test the response
1. On the device page of the Voice PE, select the **Wake word** and, if you like, **Wake word 2**. After the first flash it is "Okay Nabu".
2. Without music: say the wake word, wait for the sound and ask "What time is it?". The response comes from the selected player only.
3. Adjust the speech volume and repeat.
4. With music, if your player [can do this](#which-players-work): after the response, the music continues at its old volume.
5. Ask for something longer and cancel the response with the button on the Voice PE.

**Done when** the response comes from your player. If not, see [Troubleshooting](#troubleshooting).

**Optional, speaking without a pause:** Turn on **Next-generation voice** under **Settings > System > Labs**. You then no longer have to wait for the sound. With Home Assistant OS, this installs the "Voice Support" app automatically. With a container, you have to run it yourself ([guide](https://www.home-assistant.io/integrations/voice_support/)). It first downloads about 174 MB and verifies "Okay Nabu", "Hey Jarvis" and "Hey Mycroft". If another word is active, the sound and the short pause stay.

## Build the firmware yourself
Only needed if you want to change the firmware or do not want to use the finished image. You need macOS or Linux, [uv](https://docs.astral.sh/uv/), `git` and about 5 GB of space. The first build took about 15 minutes in our test. Unpack `voiceport-firmware.zip` from the [latest release](https://github.com/ringind/voiceport/releases/latest) or clone this repository. Then, in the `firmware/` folder:

1. Create `secrets.yaml` and enter your Wi-Fi credentials. With this variant they only come from this file, there is no setup through Bluetooth or the app.

   ```sh
   cp secrets.example.yaml secrets.yaml
   ```

2. Check and build. This does not change the device yet.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.2 esphome config voiceport.yaml
   uvx --python 3.13 --from esphome==2026.12.2 esphome compile voiceport.yaml
   ```

3. Connect the Voice PE by USB and flash it. If there are several ports, it asks for the right one. Do not unplug the cable until it is done.

   ```sh
   uvx --python 3.13 --from esphome==2026.12.2 esphome upload voiceport.yaml --device SERIAL
   ```

`secrets.yaml`, the `.esphome/` folder and firmware you built yourself contain your Wi-Fi password. Do not share them.

After that, continue with point 5 of [step 4](#4-install-the-firmware).

## Questions and answers
**Why does the Voice PE need a different firmware?** The original firmware plays every response itself. Only the VoicePort firmware hands it over to Home Assistant and waits until the player has finished.

**How do I get the response faster?** Most of the time passes while a language model is thinking. A short first sentence and simple commands without a language model help the most. How this works and what VoicePort does itself: [fast path](docs/fast_path.md).

**Do I need a Sonos speaker?** No, but Sonos and Music Assistant work best, because they can also speak while music is playing. The [table](#which-players-work) shows what other players can do.

**Why does my streaming player not respond while it is playing?** Many players have a queue that Home Assistant can neither read nor restore. A response would delete it, so VoicePort leaves the player alone and the Voice PE speaks itself. If the player is also available through Music Assistant, select it there.

**Does the Voice PE still make any sound itself?** Yes: sounds, timers, the chime before announcements and music that you play on it. Speech goes to the player, and only comes from the Voice PE if the player fails.

**What happens if the player or Home Assistant fails?** If the player fails, the Voice PE speaks the response itself. If you turn off **Voice PE speaks if the player fails** in the options, there is no response and the LED ring lights up red. If Home Assistant fails, there is never a response.

**Do I lose my device or automations in Home Assistant?** The name and entities of the Voice PE are kept. You usually have to enter the Wi-Fi credentials again.

**Does the published firmware contain Wi-Fi credentials?** No. You enter yours after flashing, and they are stored only on your Voice PE. Firmware you build yourself does contain yours, so do not share it.

**Does VoicePort send anything to the cloud?** VoicePort has no cloud service of its own. Whether your question goes to the cloud depends on the speech recognition, assistant and text-to-speech you use in Home Assistant.

**Can I use several Voice PEs?** Yes, with one VoicePort entry for each, each with its own player and speech volume. They can also share a player.

**Does it work with other ESPHome voice assistants?** No, only with the Home Assistant Voice Preview Edition.

**Responses take a long time. Is that VoicePort?** Usually not. In our measurements VoicePort itself needed about 0.1 seconds, and the assistant several seconds: [measurements](docs/performance.md).

**Do I get updates automatically?** The Marketplace shows updates of the integration. You install the firmware by USB, and only when the release says so: [Updating](#updating).

**Can I go back?** Yes, with the official installer: [Back to the original firmware](#back-to-the-original-firmware). It worked on our device.

## Alternatives
[hass-tts-relay](https://github.com/charludo/hass-tts-relay) has the same goal and takes a different path. Compared on 2026-12-20 with its version 0.2.0, from its source code and documentation, without running it.

| | hass-tts-relay | VoicePort |
| --- | --- | --- |
| **Installation** | Integration only, the satellite keeps its original firmware and updates | Integration and a firmware by USB |
| **Satellites** | Every Assist satellite, also Linux Voice Assistant or Wyoming | Only the Voice PE |
| **Players** | Those with announcements, others through Music Assistant | Also simple players, whose media is resumed |
| **End of the response** | Not detected on the player. The satellite follows the length of the audio | Follow-up questions only start once the player is done |
| **Player fails** | Not shown on the satellite | The Voice PE speaks itself, or shows a red LED ring |
| **Rules for responses** | Templates, also depending on states in Home Assistant | Two options and a card |
| **Home Assistant** | Hooks into internal functions, which an update can break | Uses an event and an action, internals only for extras |

**In short:** If you do not want to flash anything or have other satellites, take hass-tts-relay. If you have a Voice PE and follow-up questions, error display or a simple player matter to you, take VoicePort. Do not use both for the same Voice PE.

## Updating
The [changelog](CHANGELOG.md) and the respective [release](https://github.com/ringind/voiceport/releases) tell you what changes and whether the firmware is affected.

1. **Integration:** The player, speech volume and options are kept.
   - Open VoicePort under **Settings > Marketplace**. If there is a new version, it says **Update available**. Select **Update** and confirm.
   - If the new version is missing: three dots menu, **Refresh information**. On its own, the Marketplace only checks repositories outside its catalog every 48 hours and after a restart of Home Assistant.
   - Restart Home Assistant, through **Restart Home Assistant** on the same page or the message under **Settings > System > Repairs**. The old version keeps running until then.
2. **Firmware:** Only needed if the release says so. Install it as in [step 4](#4-install-the-firmware). If you are asked whether to erase the device, do not do so, then the Wi-Fi credentials are kept. If you build it yourself, use the new sources and your existing `secrets.yaml`.

**Installed by hand and now switching to the Marketplace:** Back up the folder `custom_components/voiceport`, keep the entry under **Devices & services** and install VoicePort through the Marketplace as in [step 2](#2-install-the-integration). It replaces the folder. Then restart Home Assistant.

## Permissions and privacy
- **In Home Assistant:** Only administrators can set it up. Like every custom integration, VoicePort runs with full access inside Home Assistant. It only controls the players you select, their Sonos button for canceling the status action of the Voice PE and its own player if yours fails. It only enables that button after you confirm the repair message.
- **On the Voice PE:** The ESPHome option that allows a device to perform Home Assistant actions is not needed and can stay off.
- **On the network:** The player loads the response directly from Home Assistant. VoicePort does not use a cloud service of its own.
- **"Pardon?":** VoicePort keeps the last response in memory only, not in a log, a state or the diagnostics. For "shorter, please", the language model of your assistant gets a longer response that did not come from Home Assistant itself once more.
- **Sounds:** The confirmation, error and test sound can be fetched from Home Assistant without logging in, because the player has to load them. Other files in the folder are not served.
- **Address for the player:** The player gets a response through an address of VoicePort with a random name. It works without logging in, only for this response, and is withdrawn if the player does not use it.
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
| The Voice PE answers itself | Either the player cannot play the response right now: press **Test output** on the device page of the Voice PE, the message tells you the reason. Or the original firmware is running: then the diagnostics show `has_voiceport_firmware: false`. |
| LED ring red for about 1 second, no response | Press **Test output** on the device page of the Voice PE, the message tells you the reason. Is a player selected in the options? Does it fit the [table](#which-players-work)? |
| The Voice PE only answers itself after several seconds | The integration is missing or disabled, or the player cannot reach Home Assistant. Press **Test output** on the device page of the Voice PE, the message tells you the reason. |
| No response, red only after about 15 seconds | Home Assistant cannot be reached. |
| No response, red only after 20 seconds or more | The player has loaded the response but did not report a start. Press **Test output** on the device page of the Voice PE, the message tells you the reason. |
| The beginning of the question is missing | Without "Next-generation voice", only speak after the wake sound, see [step 5](#5-select-wake-words-and-test-the-response). |
| The wake sound plays despite "Next-generation voice" | Is the "Voice Support" app running? Can it verify all selected wake words? |
| A message under **Settings > System > Repairs** | The player is missing or not supported. The message tells you the next step. |
| No response, but no red light either | Is a sound or silence selected in the [options](#spoken-a-sound-or-silent)? |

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
4. Enter your Wi-Fi credentials in the browser when asked. After the installation the installer also offers "Erase User Data". You do not need it.
5. In Home Assistant, the Voice PE needs your attention under **Settings > Devices & services**: confirm that it has disabled encryption. Until then its entities are unavailable. Home Assistant then sets a new key by itself.
6. Select your wake words again, and check the sensitivity and volume. They are back to their defaults ("Okay Nabu"). Name, area and assistants are kept.
7. Ask a test question. The Voice PE answers itself again.

The integration may stay installed, it just has nothing to do. Checksum of the factory image: [firmware/README.md](firmware/README.md#back-to-the-original-firmware).

## Uninstalling
Firmware first, otherwise the Voice PE stays silent.

1. [Install the original firmware](#back-to-the-original-firmware) and check it with a question.
2. **Settings > Devices & services > VoicePort**: delete each entry through its three dots menu. The entities of VoicePort, such as "Speech volume", disappear with it. Home Assistant gives a general warning about deleting devices, but the Voice PE stays set up in ESPHome.
3. Open VoicePort in the Marketplace, three dots menu, **Uninstall**. Then remove the link under **Add from link**. If you installed by hand, delete the folder `custom_components/voiceport` instead.
4. Restart Home Assistant.
5. Undo your own additions: `recorder:` and `logger:` in `configuration.yaml`, the folder `voiceport/sounds` and the "Cancel announcement" button on Sonos.
6. If you built the firmware yourself, delete `firmware/secrets.yaml` and `firmware/.esphome/` on the computer, they contain the Wi-Fi password.

## Development
Both parts are in this repository. Start with the [architecture](ARCHITECTURE.md). Technical docs: [protocol](docs/protocol.md), [checklist](docs/checks.md), [firmware](firmware/README.md), [tests](tests/README.md), [measurements](docs/performance.md), [ideas](docs/improvements.md), [roadmap](ROADMAP.md). All docs are available in English and [German](docs/de/README.md).

1. Clone the repository and open the folder in your coding assistant. Use [START.md](START.md) as the prompt.
2. After each completed step you can clear the chat and write "continue" in the same folder. Assistants that do not read AGENTS.md automatically need its content as a permanent project rule. Take the files, including STATUS.md, with you when you change computers.
3. `python next.py` (Python 3) shows only the current card. The assistant updates STATUS.md after a passed test.
4. `python tools/package.py` builds separate archives for the integration and the firmware in `dist/`, see the [checklist](docs/checks.md), "Packages". GitHub builds the finished firmware image and the web installer when a release is published ("CI: firmware").

## License
VoicePort is under the [MIT license](LICENSE). The firmware is based on [home-assistant-voice-pe](https://github.com/esphome/home-assistant-voice-pe) and [ESPHome](https://github.com/esphome/esphome), which are downloaded during the build and have their own licenses (GPLv3 and MIT, sounds CC BY 4.0). Built firmware is therefore also subject to the GPLv3. Every published image comes with its complete source code and all license texts: [firmware/README.md](firmware/README.md#license).
