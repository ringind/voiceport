# Protocol between the Voice PE and the integration
As of 2026-12-23, version 2 (preparation, lease, speech on the device), before that card 06 of 2026-12-19. Based on [firmware/audio.md](../firmware/audio.md), ESPHome 2026.6.0, HA Core 2026.12.2. Since card 40 the firmware runs with ESPHome 2026.12.2, and the protocol probe has been repeated with it without errors.

## Decision
The device hands over, not HA. The forward path is an ESPHome event, the return channel an ESPHome action. Both use the existing encrypted API connection.

| Path | Assessment |
| --- | --- |
| **Event from the device** (chosen) | `homeassistant.event` ends up on the HA event bus, HA adds `device_id`. No special permissions needed ([manager.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/esphome/manager.py), 353 to 375) |
| Call an action from the device | Needs the ESPHome option that allows the device to perform actions, which is off for new entries |
| Tap it on the HA side | The pipeline events only go to the satellite entity, `assist_pipeline/pipeline.py` sends nothing to the bus. That would leave interfering with HA internals. Custom firmware is needed anyway to turn off the internal speech |

Since card 40, long responses (over 60 characters) start while the agent is still writing, as with the original ([audio.md](../firmware/audio.md), "Early start").

## Preparation: `esphome.voiceport_prepare`
Fired after `STT_END`, that is as soon as the question is understood. Fields `id` and `v` as below. The following `voiceport_tts` has the same `id`. The integration answers `ready` and keeps the device informed with `lease`. If the run ends without a response, the device sends `voiceport_stop`. After 300 s without a response the integration forgets the preparation. An announcement has no preparation.

## Forward path: `esphome.voiceport_tts`
Fired as soon as ESPHome wants to play the response (`TTS_END`, for long responses already `INTENT_PROGRESS`), and since card 41 also for announcements from HA. Exactly once per response or announcement.

| Field | Content |
| --- | --- |
| `device_id` | Added by HA, identifies the satellite. The device must not send this field itself, it would overwrite the value |
| `id` | 16 hex characters, generated randomly by the device per response. Unique together with `device_id` |
| `url` | Complete TTS URL from `TTS_END`, with an early start the same one from `RUN_START`. For announcements with custom media, the address of the ESPHome converter |
| `v` | Version of the protocol, `"2"`. If it is missing, the device does not know the statuses `ready`, `lease` and `local` |

The integration only accepts events of the configured device, requires non-empty fields and a URL of this HA instance under `/api/tts_proxy/` or, since card 41, under `/api/esphome/ffmpeg_proxy/<own device_id>/`. With every request the converter ends the previous one. The integration therefore loads the sound itself, exactly once, and passes it on to the player ([fast_path.md](https://github.com/ringind/voiceport/blob/main/docs/fast_path.md)). It ignores IDs it already knows.

## Return channel: action `voiceport_status`
In HA it is called `esphome.<device_name>_voiceport_status`, hyphens in the name become underscores. Parameters `id` and `status`, both text.

| `status` | Meaning | Final |
| --- | --- | --- |
| `ready` | Version 2: the preparation has arrived, the response will be taken care of | no |
| `lease` | Version 2: every 5 s while a preparation or response is open. If it stays away, the device helps itself | no |
| `accepted` | Job checked and queued, send immediately | no |
| `playing` | Playback is running, the stop word may become active | no |
| `finished` | Played completely. On Sonos: accepted and duration elapsed. On Music Assistant: its announcement has ended | yes |
| `stopped` | Canceled on request, on the device, on the player or by `voiceport.stop`. Also without `accepted` before it, if a response rule keeps the response silent | yes |
| `error` | Rejected, player unavailable or time exceeded | yes |
| `local` | Version 2: no player has the response, the device speaks it itself. The ID is then finished | yes |

Exactly one final report per ID, and only after the player has been restored. Causes are only in the HA log, without URL and text. The device acknowledges every call (`api.respond`). With `unknown_id` or `unknown_status` the HA action raises `HomeAssistantError`. This counts as outdated, do not repeat. With `unknown_id` to a status that is not final, the integration ends the response, because the device has given it up.

**Claim:** With version 2 the integration only starts the player if the device has confirmed a status that was sent less than 10 s ago. The device waits 15 s before it speaks itself. So both cannot speak.

After every end, also after a timeout, and immediately on a stop on the device, the device itself sends `VoiceAssistantAnnounceFinished`. This switches the satellite in HA from "responding" to "idle" ([assist_satellite.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/esphome/assist_satellite.py), 774 to 778).

## Stop: `esphome.voiceport_stop`
The button, stop word or wake word during an open job send this event once with the same `id`. The device is then ready immediately and only waits for the final report for the protocol's sake. The integration cancels the job or removes it from the queue, restores the player and reports `stopped`. If a new response arrives while a job is open, the device first sends the stop for the old one. The integration ignores unknown IDs.

## Time limits
Initial values. Only the 5 s without a status report are confirmed on the device (card 36).

| Where | Limit | Consequence |
| --- | --- | --- |
| Device | 5 s after the forward path without a status report, 2 s if the integration has already used version 2 since the connection | Stop to HA, the device speaks itself |
| Device | After `ready` or `lease`: 15 s without any report | Stop to HA. The device speaks itself if there was no `accepted` yet, otherwise job ended locally |
| Device | 5 s after a stop without a status report | Job ended locally |
| Device | Without `lease`: 90 s after `accepted` without `playing` | Stop to HA, job ended locally |
| Device | Without `lease`: 330 s after `playing` without a final report. Also for its own speech | Stop to HA, job ended locally |
| HA | 60 s in the queue | `error`. Must stay well below 300 s, because by default HA only keeps an unused TTS URL that long (`time_memory`) |
| HA | 20 s after calling playback without a proven start | stop, restore, `error` |
| HA | 10 s, later 5 to 15 s, without the player loading the sound | Address withdrawn, player restored, `local` or speech through the player of the Voice PE |
| HA | 3 leases in a row without a confirmation | stop, restore |
| HA | 300 s of playback | stop, restore, `error` |

## Error cases
- **Integration missing:** No status, the device speaks itself after 5 s.
- **HA disconnected:** The device cannot load the response either and ends with the error display.
- **Final report is lost:** HA restores the player anyway and repeats nothing. The device ends through its limit.
- **Late report after the time limit:** The device rejects it with `unknown_id`.
- **Device restarts:** The ID is forgotten there. HA plays to the end and restores.

## Privacy
The URL contains a random access token and can be fetched without logging in. As a bus event it also ends up in the recorder database by default. The token expires after the retention time above (checked about every 5 minutes). To avoid this, exclude `esphome.voiceport_tts` through `recorder: exclude: event_types:`, noted in the README (card 33). ESPHome itself writes the URL to the device log at level DEBUG (`voice_assistant.cpp`, `TTS_END`), keep in mind for cards 23 and 29.

## Evidence
Device side: [firmware/uebergabe.yaml](../firmware/uebergabe.yaml), included in `voiceport.yaml` since card 25. Firmware and probe use the same file. The behavior in the dialog (LED, stop word, follow-up questions) is in [audio.md](../firmware/audio.md), "Dialog", with its own probe. The probe runs as an ESPHome program directly on the computer, `check.py` plays the HA side through the real ESPHome API. The time limits are shortened for this. In the folder `firmware/probe/`:

```sh
uvx --python 3.13 --from esphome==2026.12.2 esphome compile host.yaml
.esphome/build/vpprobe/.pioenvs/vpprobe/program &
uvx --python 3.13 --from esphome==2026.12.2 python check.py
kill %1
```

Result 2026-12-19: 22 of 22 checks passed, and again after moving the file in card 25, including exactly one `voiceport_tts` per response (the next event is only the stop), foreign and outdated ID, unknown status, all three device limits, stop with and without a reply, and replacement by a new job.

Card 26 (2026-12-19): Return channel, ID check and device limits in `uebergabe.yaml` read against this protocol, no change needed. Probe rebuilt and run, 22 of 22. Trace of the device with shortened limits (acceptance 1.5 s, start 2 s, playback 3 s):

| Case | Result |
| --- | --- |
| Foreign ID, finished ID, ID after the time limit, ID replaced by a new job | `unknown_id`, the running job is not affected |
| No report after the forward path | `finished: timeout`, one release |
| No report after `accepted` | `finished: timeout`, one release |
| Final report after `playing` lost | `finished: timeout`, one release |
| Report after the stop lost | End through the short limit, one release |

Since card 27, an `accepted` or `playing` that was already on its way at the stop no longer extends the limit (`vp_stopping`, checked in the dialog probe). 22 of 22 also applies to this version.

Version 2 (2026-12-23): `check.py` passes 40 of 40 checks, `check_dialog.py` 84 of 84, in addition preparation, lease, speech on the device after `local` and after a missing report, stop during it and a new job during it. `esphome config` accepts `voiceport.yaml`. Not tested on a device.

`esp32.yaml` additionally checks that `on_tts_end` and sending `VoiceAssistantAnnounceFinished` through `id(va).get_api_connection()` compile for the ESP32-S3. `esphome compile` succeeded with ESPHome 2026.6.0 after 8 minutes. That compiled an earlier version of `uebergabe.yaml` without `accepted`, the final one was only checked with `esphome config` for `esp32.yaml`. The complete Voice PE configuration with the final version was built in card 25 ([firmware/README.md](../firmware/README.md)).

The HA side (card 22) is checked in a test HA with a simulated action, `tests/test_speech.py`. Checked with a real Home Assistant and the device as a program on the computer in card 35 (checks.md, "HA acceptance"). Checked on the Voice PE in card 36 (checks.md, "Device test"). The behavior of HA is derived from the source code.
