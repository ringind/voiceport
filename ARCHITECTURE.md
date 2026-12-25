# Architecture
How VoicePort is built and why. For people who want to change or review the code. Installation and use: [README](README.md). [Deutsch](docs/de/ARCHITECTURE.md)

This is the overview. The details and the evidence are in the linked documents, above all the [protocol](docs/protocol.md), the [audio path of the firmware](firmware/audio.md) and the [checklist](docs/checks.md).

## Overview
The Voice PE listens, Home Assistant (HA) thinks, a media player of your choice speaks. VoicePort consists of two parts that only work together:

- The **firmware** replaces the internal speech output. Instead of playing a response, it hands its address to HA and keeps the dialog open until the playback has ended.
- The **integration** receives the address, plays it on the selected player, restores the player and reports the result to the device.

```mermaid
flowchart LR
  subgraph PE["Voice PE (firmware)"]
    VA["voice_assistant<br/>(ESPHome)"] --> Relay["vp_relay<br/>silent player"]
    Relay --> Handover["uebergabe.yaml<br/>ID, events, time limits"]
    Relay -- "chime" --> Speaker["internal speaker"]
  end
  subgraph HA["Home Assistant"]
    Pipeline["Assist pipeline<br/>and text-to-speech"]
    VP["VoicePort integration"]
  end
  Player["Selected media player"]
  VA <-- "audio, pipeline events" --> Pipeline
  Handover -- "event voiceport_prepare / _tts / _stop" --> VP
  VP -- "action voiceport_status" --> Handover
  VP -- "play, volume, restore" --> Player
  Player -- "loads the audio" --> VP
  VP -- "loads it once" --> Pipeline
```

Everything between the Voice PE and HA runs over the existing encrypted ESPHome connection. VoicePort opens no port and has no service of its own. It does not take part in speech recognition, the assistant or text-to-speech.

## Components
### Integration (`custom_components/voiceport/`)
One config entry per Voice PE, identified by its MAC address. The player, the speech volume, how to treat the music and the response rules are in the options of the entry.

| Area | Modules | Task |
| --- | --- | --- |
| Setup | `__init__.py`, `config_flow.py`, `satellite.py`, `number.py`, `select.py`, `button.py` | Connects all parts, finds the Voice PE in the registries, provides the entities |
| Output player | `selection.py` | Keeps the player from the question to the end of the response, even if an automation switches it |
| Input | `incoming.py` | Accepts the three events of its own device and checks ID and URL |
| Order | `queue.py` | One response at a time per player, recognizes duplicates, sends exactly one final report |
| Decision | `player_state.py`, `player_types.py`, `strategy.py` | Captures the player, knows what its integration can do and decides whether and how it may be interrupted |
| Response | `responses.py`, `warm.py` | Prepares while the assistant thinks and decides who speaks: the player or the Voice PE |
| Playback | `speech.py`, `relay.py`, `announce.py`, `output.py`, `playback.py`, `duration.py` | Runs a response, passes the sound on, controls the player, detects start and end |
| Volume | `volume.py`, `user_change.py`, `journal.py` | The only place that changes a volume. Knows the real one, keeps the choice of the user and restores after a crash |
| Return | `restore.py` | Returns the player to its media after a response |
| Listening | `ducking.py` | Lowers the output player and further selected players while the Voice PE listens |
| Volume commands | `volume_command.py` | Applies "quieter" and similar commands to the old volume if they met the lowered one |
| Response rules | `rules.py`, `sounds.py` | Decides whether a response is spoken, replaced by a sound or left out, and serves the sounds |
| "Pardon?" | `pardon.py` | Remembers the last response and answers "Pardon?" and "shorter, please" through sentence triggers of HA |
| Several devices | `repeats.py`, `speaker.py` | Plays the same announcement to several Voice PEs with one player once, recognizes a speaker with two entities |
| Automations | `services.py` | Action `voiceport.stop` |
| Setup help | `output_check.py` | Plays a test sound like a response and gives the reason if it fails |
| Feedback | `status.py`, `target.py`, `repairs.py`, `diagnostics.py` | Status to the device, repair messages, also fixable ones, diagnostics |
| Compatibility | `wake_words.py` | Fills the wake word fields for firmware that does not report announcements. Otherwise it does nothing |

The queue and the ducking are shared by all entries through `hass.data`, because several Voice PEs can use the same player.

### Firmware (`firmware/`)
An ESPHome configuration on top of the original `home-assistant-voice-pe`, which is pinned to a commit and downloaded during the build.

| File | Task |
| --- | --- |
| `core.yaml` | Shared part: pinned base, sounds, wake words, MP3 as the announcement format |
| `voiceport.yaml` | To build yourself, Wi-Fi credentials from `secrets.yaml` |
| `voiceport.factory.yaml` | For the published image, Wi-Fi setup after flashing, no credentials |
| `components/voiceport_relay/` | Silent player `vp_relay`. ESPHome believes it is playing, in fact the address is passed on |
| `uebergabe.yaml` | Handover to HA: IDs, events, status action and time limits |
| `dialog.yaml`, `dialog.h` | Keep the ESPHome dialog in step with the external playback: LED, stop word, follow-up question |
| `probe/` | Runs the protocol and the dialog as a program on the computer, without a device |

Sounds, timers and music on the Voice PE still use its internal player.

### Installer (`web/`, `tools/release_firmware.py`)
A static page on GitHub Pages with ESP Web Tools. It flashes the published image from the browser through USB. The page loads everything from its own address, ESP Web Tools is included with a fixed checksum. `tools/release_firmware.py` checks the finished image for credentials and creates the page together with the sources and license texts for the release.

### CI and releases (`.github/workflows/`)
| Workflow | Runs on | Task |
| --- | --- | --- |
| `tests.yml` | Push, pull request, daily | `pytest` with pinned packages. Also checks the docs, translations and workflows |
| `beta.yml` | Daily | `pytest` with the newest Home Assistant, betas included. Blocks nothing, only warns early |
| `hassfest.yml`, `hacs.yml` | Push, pull request, daily | Rules of HA and HACS |
| `firmware.yml` | Changes to `firmware/`, `web/`, `tools/` or the workflow itself, weekly | Builds both variants of the firmware from scratch |
| `probe.yml` | Changes to `firmware/` or the workflow itself, weekly | Plays Home Assistant against the dialog of the firmware, compiled for the computer |
| `release.yml` | A release is published | Builds the image, attaches it with its sources and licenses, then publishes the installer (not for pre-releases) |

Integration and firmware share one version number. `tools/package.py` builds `voiceport.zip` and `voiceport-firmware.zip` and aborts if the versions differ. Both archives are attached when the release is created. Steps: [checklist](docs/checks.md#releases).

## Data flow of a voice request
```mermaid
sequenceDiagram
  participant D as Voice PE
  participant H as HA pipeline
  participant V as VoicePort
  participant P as Player
  D->>H: wake word, question
  D->>V: voiceport_prepare (id)
  V->>D: ready
  Note over V,P: music is lowered while the Voice PE listens
  H->>D: address of the response
  D->>V: voiceport_tts (id, url)
  V->>D: accepted
  V->>P: old volume back, then play the response
  P->>V: loads the audio (passed on from HA)
  V->>D: playing
  Note over V,P: wait for the end, restore the player
  V->>D: finished
  Note over D: idle, or listens again after a follow-up question
```

1. **Listening:** HA sets the satellite to `listening`. `ducking.py` lowers music that is playing. As soon as the state changes, the old volume returns.
2. **Address:** HA delivers the address of the response at the end of the pipeline. For long responses the device already passes it on while the assistant is still writing, if the text-to-speech can stream.
3. **Handover:** `vp_relay` receives the play command. The device creates a random ID and sends `esphome.voiceport_tts` exactly once. HA adds the `device_id`.
4. **Check:** `incoming.py` only accepts events of its own device, and only addresses of this HA under the paths for text-to-speech or converted announcement media.
5. **Rule and queue:** `rules.py` looks up what the assistant did. A response that should stay silent gets `stopped` at once and goes no further. Otherwise the response gets `accepted` and waits until the player is free, at most 60 s.
6. **Preparation:** The old volume is restored first, so that the lowered one is never taken for the original. Only then is the player captured and a strategy chosen.
7. **Playback:** The player loads the audio through an address of VoicePort, which loads it once from HA and passes it on at once. So VoicePort knows its length and whether the player has fetched it. Many players do not report the end, or not distinguishably from a stop, so the length is needed to tell them apart. If the player does not fetch it in time, the address is withdrawn and the Voice PE speaks ([fast path](docs/fast_path.md)).
8. **End:** The player is restored, then exactly one final report follows: `finished`, `stopped` or `error`. The device tells HA that the output is over. After `finished`, it listens again without a wake word if the assistant asked a question.

**Stop:** The button, stop word or wake word end the dialog on the device immediately. The device sends `esphome.voiceport_stop`, the integration cancels the response and restores the player. A stop does not interrupt a restoration that is already running.

**Errors:** Both sides have their own time limits, so a lost message never blocks the device. During a response the integration reports every 5 s. If the device hears nothing at all, it speaks itself. All limits: [protocol](docs/protocol.md#time-limits).

## Announcements and conversations
`assist_satellite.announce`, `start_conversation` and `ask_question` take the same path as a response. Because `voice_assistant` has a player with `vp_relay`, ESPHome reports to HA that the device supports announcements and conversations.

- **Chime:** The Voice PE plays it itself. Only the speech goes to the player, because two jobs in a row would create a pause there.
- **Speech:** `vp_relay` passes the address on as `voiceport_tts`. The queue, strategy and status are the same as for a response.
- **Custom audio (`media_id`):** HA routes it through the converter of ESPHome. Every request there ends the previous one. VoicePort only makes one and passes the sound on.
- **Conversation:** After `finished`, the device listens without a wake word. After a stop, an error, with a muted microphone or a ringing timer it does not.

Details: [audio path](firmware/audio.md#announcements-card-41-2026-12-20).

## Player backends
`check_player` in `strategy.py` is a function without side effects. It decides from the state of the player and the speech volume. When in doubt, the player stays untouched, and the Voice PE speaks the response itself (option `voice_pe_fallback`, on by default).

| Strategy | When | What happens |
| --- | --- | --- |
| `ANNOUNCE` | Sonos, Music Assistant and Squeezebox, if the player supports announcements. ESPHome, if media is active and announcements have their own pipeline | The player speaks at its own volume (ESPHome: at that of the media) and continues the music itself |
| `PLAY` | Other players, nothing is playing | Set the volume, play, restore the volume |
| `RESTORE` | Other players with simple audio that can be started again | Pause, set the volume, play, then start the old media again at its position |
| Skip | Everything else, for example a possible queue, paused media, groups or an assumed state | No action on the player. The Voice PE speaks itself, or `error` goes to the device |

### Sonos
- **Playback:** `media_player.play_media` with `announce: true` and the volume in `extra`. Sonos mixes the speech into the music.
- **End:** HA does not pass it on. VoicePort waits for the length of the response plus 1 s, counted from the first available audio at the earliest. `finished` therefore means "accepted and enough time passed", not "proven to be heard".
- **Stop:** Through the HA button "Cancel announcement", which is disabled by default. Without it the speaker finishes the response.

### Music Assistant
- **Playback:** `music_assistant.play_announcement`, without its own chime. Music Assistant mixes or pauses the music and restores it itself.
- **End:** The action only returns when the announcement is over. The start is not reported. The first available audio counts as the start, otherwise the 20 s start limit.
- **Stop:** Not possible. The announcement speaks to the end, although the device is already free.
- **Volume:** Music Assistant applies its own limits, 15 to 75% by default.

Details: [Music Assistant](docs/music_assistant.md).

### Squeezebox and ESPHome
Built from the source code of both integrations, only tested with simulated players.

- **Squeezebox:** `play_media` with `announce: true` and `announce_volume`. The action saves the playlist, plays, restores everything and only then returns. A stop therefore sends `media_stop` and lets the action finish instead of canceling it.
- **ESPHome:** `play_media` with `announce: true`, without a volume. The end is calculated as for Sonos, a stop is not possible. Without active media, normal playback is used, because it can set the speech volume.

Details: [checklist](docs/checks.md#further-players-r9-2026-12-20).

### Other players
`output.py` controls the playback itself and borrows the [volume](#volume), `playback.py` follows the state of the player, and `restore.py` undoes every change. It records each change before the action is called, so an action that fails is undone too. If somebody changes the volume, stops the player or starts something else in the meantime, that choice wins.

### What a player can do
`player_types.py` describes every known integration by its properties, for example "has its own volume for announcements", "reports the end" or "can cancel". All other modules ask for a property, never for the name of an integration. Unknown integrations get the careful defaults.

| Property | Sonos | Music Assistant | Squeezebox | ESPHome | Others |
| --- | --- | --- | --- | --- | --- |
| Announces at its own volume | yes | yes | yes | no | no |
| Announces over active media, at its volume | – | – | – | yes | no |
| Reports the end | no | yes | yes | no | no |
| Can cancel | yes, with the button | no | yes | no | – |
| Needs the old volume to be reported first | no | yes | yes | yes | – |
| Can start before the speech exists | yes | no | no | no | no |

A new player with announcements of its own needs an adapter in `announce.py` and an entry in `TYPES`. The feature `MEDIA_ANNOUNCE` alone is not enough, because it does not prove a separate volume or that the music continues.

## Volume
Two parts of VoicePort change a volume: lowering while listening and the speech volume. Both only do it through `volume.py`, with one `SpeakerVolume` per speaker, even if the speaker has two entities.

- **Borrow and give back:** Whoever needs another volume borrows it. The old one is noted in the storage before the first action, so it also returns after a failed action or a crash.
- **The real volume:** Players often report a change seconds later. For up to 10 s, `SpeakerVolume` therefore knows that a report near the lowered volume is outdated, and names the old one. Nobody else has to consider that.
- **The user wins:** If somebody chooses another volume or mutes the player meanwhile, nothing is given back. The rules for this exist once, for listening and for the response.
- **Order:** Only whoever holds the lock of the speaker in the queue borrows the volume. Volume commands are the exception, they are carried out at once.

`tests/test_volume.py` fails if another module sets a volume or asks for the name of an integration.

## Ducking
"Ducking" means lowering the music while the Voice PE listens. It is separate from the playback of the response.

- **Trigger:** The state `listening` of the satellite, also for follow-up questions. Every other state ends it, after 60 s it ends in any case.
- **Level:** 30% of the current volume, at least 1%.
- **Shared per player:** The music stays low as long as one of the Voice PEs listens. Otherwise a second one would take the lowered volume for the original.
- **Never during a response:** Lowering needs the same lock as the queue.
- **Further players (option):** each with its own instance, so a TV that does not react never delays the response. They stay low until the satellite rests again, that is after the response, at most 5 minutes. A follow-up question keeps them low. A volume command for one of them ends that early and applies to its old volume.
- **Before the response:** The old volume is set first. For Sonos it is enough that the player has accepted it, because the announcement has its own volume. Simple players with a speech volume do not wait for the report either, `volume.py` names the old volume until it is reported. For Music Assistant, Squeezebox, ESPHome and without a speech volume, VoicePort waits until HA reports the old volume, at most 10 s.
- **Not applied** if nothing is playing, the player is muted, is an HA group, only has an assumed state, or its volume is unknown or cannot be set.
- **User changes** to the volume or mute while listening are kept.
- **Volume commands:** HA often carries out "quieter" before the player has reported the old volume. `volume_command.py` reads the command from the chat log of HA, and the ducking applies it again to the old volume. Methods of the player are not changed.
- **Sonos with an announcement (option):** Instead of changing the volume, VoicePort plays silence as an announcement, for which Sonos lowers the music itself. The cancel button ends it.

## Key design decisions
| Decision | Reason |
| --- | --- |
| The device hands over the response, HA does not intercept it | Pipeline events only go to the satellite entity. Intercepting them would mean changing HA internals, and the internal speech has to be turned off in the firmware anyway |
| Event to HA, action back to the device | An event needs no permission. Letting the device call actions would need an ESPHome option that is off by default |
| Silent player instead of no player | ESPHome keeps its normal sequence. LED, follow-up questions, announcements and the report to HA work as in the original |
| Better no response from the player than a destroyed queue | HA can neither read nor restore the queue of a player |
| The internal speaker only replaces a failed player, can be turned off | Speech comes from the selected player. The Voice PE only speaks if the player has not fetched the sound and can no longer get it. Otherwise it could be heard twice |
| Calculate the length instead of trusting the player | Many players do not report the end, or not distinguishably from a stop |
| Exactly one final report, after the restoration | A follow-up question only opens the microphone when the player is free again |
| Never log addresses | They contain an access token. The logs therefore only name the type of an error, not its message |
| Pin versions and commits | Builds stay reproducible, as far as the base allows it. Changes in ESPHome internals are noticed on an update |
| Read debug data for the response rules, and speak when in doubt | HA tells the device only the text. The alternative would be to intercept the pipeline. If the data is missing, nothing breaks |
| Publish the image only with sources and licenses | The firmware is under the GPLv3 |

## Known limits
The limits for users are in the [README](README.md#limits). These matter for development:

- **ESPHome internals:** `dialog.h` accesses protected fields of `voice_assistant`. If one is missing, the build fails. If only their behavior changes, only the dialog probe shows it. CI runs it on every change to the firmware, so also with an ESPHome update.
- **Pre-release base:** The firmware is based on 26.12.0 of the original, a pre-release. The stop word model and some Python packages are not pinned.
- **HA internals:** `wake_words.py` uses a private method of the ESPHome integration, but only for firmware that does not report announcements.
- **More HA internals:** `rules.py` reads the debug runs of `assist_pipeline`, `volume_command.py` the chat log of `conversation`. Both only read. If they change, every response is spoken and commands are no longer repeated. `pardon.py` registers sentences in the agent manager of `conversation`, but only while its Voice PE listens. If that changes, the assistant gets "Pardon?".
- **End on Sonos:** It is calculated, not reported. If the length is unknown, the player stays reserved for 300 s.
- **Unknown length on other players:** A stop on the player then looks like a normal end.
- **Time limits in the worst case:** Only with older firmware, without reports every 5 s: the device waits 90 s for the start. Queue (60 s), returning to the old volume (10 s) and start (20 s) can together take longer. The device then gives up and the integration ends the response.
- **HA crashes while listening or speaking:** The player keeps the changed volume until HA has started again, then VoicePort restores it. Music that was interrupted does not continue.
- **Fetching is not hearing:** A player that has fetched the sound but does not play it stays silent, and so does the Voice PE.
- **One speaker, two entities:** Only recognized if both have the same unique ID, as with Sonos and Music Assistant.
- **No firmware updates through HA:** The update entity of the original is left out, because it would install the original firmware.
- **Tested hardware:** One Voice PE and one Sonos speaker, directly and through Music Assistant. The path for other players has only been tested with simulated players.
