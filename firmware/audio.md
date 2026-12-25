# Audio path
As of 2026-12-19 (card 05). Read in the ESPHome source code 2026.6.0 (commit `e2157a3d26`) and in the Voice PE configuration 26.9.0 ([README.md](README.md)). The HA counterpart is from Core 2026.12.2. Line numbers apply to this state. Since card 40 the base is 26.12.0 with ESPHome 2026.12.2, the changes are under "Dialog" and "Speaking without a pause".

## Result
**Yes, the TTS URL is available without a local player.** Without `media_player:` under `voice_assistant:`, `on_tts_end` still fires and passes the URL as `x`. The device then does not play the response. Shown by source code and generated code, and since card 36 also confirmed on the device.

## Sequence
Lines in [voice_assistant.cpp](https://github.com/esphome/esphome/blob/2026.6.0/esphome/components/voice_assistant/voice_assistant.cpp):

| HA event | With player (original) | Without player |
| --- | --- | --- |
| `RUN_START` (763) | URL is stored in `tts_response_url_` | same, but no trigger passes it on |
| `INTENT_PROGRESS` (808) | with `tts_start_streaming` the player plays immediately, `on_intent_progress` receives the URL | `on_intent_progress` receives an empty text |
| `TTS_START` (843) | `on_tts_start` with the response text, cut off from 500 characters | same |
| `TTS_END` (869) | Player plays unless already started (883), then `on_tts_end` with URL (892) | only `on_tts_end` with URL |
| State after `TTS_END` (894) | `STREAMING_RESPONSE` until the player is done | `IDLE` immediately |

- `on_tts_end` delivers the URL with a player too, but only after the play command (886 before 892). For "no internal speech", the assignment to the player therefore has to go.
- `external_media_player` itself stays in the firmware, for timer sounds and other sounds. Only the line `media_player: external_media_player` under `voice_assistant:` is dropped.
- `on_tts_stream_start` and `on_tts_stream_end` require `speaker:` and deliver raw audio instead of a URL. `speaker:` and `media_player:` are mutually exclusive. Not suitable for VoicePort.

## HA counterpart
In [assist_satellite.py](https://github.com/home-assistant/core/blob/2026.12.2/homeassistant/components/esphome/assist_satellite.py) the pipeline always ends with the TTS stage (615), and `TTS_END` contains the URL without checking for a player (448 to 453). HA already knows the URL at `RUN_START` (485 to 490).

## Consequences without a player
Derived from the source code, for cards 06 and 23. All points are solved: 1, 3 and 5 in "Dialog", 4 in "Early start", 2 since card 41 in "Announcements":

1. **No completion report.** The device only sends `VoiceAssistantAnnounceFinished` through the player path (478, 754). Only with it does HA switch the satellite from "responding" to "idle" (`handle_announcement_finished`, 774). Without a replacement it stays on "responding" until the next run.
2. **No announcements and no conversations from HA.** The feature flags `ANNOUNCE` and `START_CONVERSATION` are gone (`voice_assistant.h`, 168). HA then also does not request the wake word configuration when connecting (357 to 366). Solution since card 39: "Wake words".
3. **No automatic follow-up question.** `continue_conversation_` is only evaluated in `RESPONSE_FINISHED` (513). This state is not reached.
4. **No early start.** The URL only arrives with `TTS_END`, so for long responses later than in the original.
5. **Stop has no effect.** After `TTS_END` the device is `IDLE`. `voice_assistant.stop` then does nothing, and the stop word is not armed because `activate_stop_word_once` waits for the internal player. The external player needs its own way to stop.

## Dialog (card 27, rewritten in card 41)
`voice_assistant` has a player again, but a silent one: `vp_relay` from [components/voiceport_relay](components/voiceport_relay/relay.h). It passes every address on to VoicePort and is not visible in HA. ESPHome therefore takes the same path as in the original. LED, ducking, button, wake word, follow-up question, completion report to HA and `on_end` of the base work without copied code. [dialog.h](dialog.h) only tells ESPHome when the external player plays and ends. The automations are in [dialog.yaml](dialog.yaml).

| Event | LED | Satellite in HA | Afterwards |
| --- | --- | --- | --- |
| Response handed over, waiting or playing | responding | responding | Stop word only from `playing` |
| `finished` | idle | idle | if the agent asks a follow-up question, the device listens without a wake word, same conversation ID, same wake word (so same pipeline), LED without idle in between. Otherwise "Keep listening" |
| Button or stop word | idle immediately | idle immediately | `voiceport_stop`, no follow-up question |
| Wake word | idle for a moment, then waiting for the question | idle, then listening | `voiceport_stop`, then the device listens: "Interrupting". With the switch **Ask while speaking** off, the wake word only ends the response, as in the original |
| `stopped` from the player | idle | idle | no follow-up question |
| `error` or time limit expired | 1 s error, then idle | idle | no follow-up question, because the question was not audible. Also applies if VoicePort skips the response (`SKIP`) |

- **Detecting a stop:** ESPHome calls STOP on the player, `on_cancel` sends `voiceport_stop` and ends the dialog immediately.
- **No follow-up question** with a muted microphone or a ringing timer.
- **Stop word:** `activate_stop_word_once` of the base is aborted. It would turn the stop word on after 6 s and off again right away. A timer that is turned off during the response turns it off as in the original, the button and wake word keep working.
- **Time limit of ESPHome:** `tts_playback_start_timeout` is 110 s, above the sum of the VoicePort limits until the start (105 s). After an error from HA or a lost connection, ESPHome does not clear the limit, and it would abort a later dialog. `abandon` takes care of this.
- **Speech on the device:** If nobody else has the response, `vp_speak_local` plays it as an announcement on the internal player ([fast_path.md](https://github.com/ringind/voiceport/blob/main/docs/fast_path.md)). It gets a new ID that HA does not know, so a late status has no effect. LED, stop word, stop and follow-up question work as with an external player.
- **Preparation and thinking sound:** `on_stt_end` starts both. The thinking sound is the sound of the button of the base, 1 s after the question, unless the switch is off.
- **Check with ESPHome updates:** dialog.h accesses `state_`, `desired_state_`, `set_state_after_mic_stop_`, `continue_conversation_`, `run_active_`, `media_player_response_state_`, `start_with_detection_`, `wake_word_audio_buffer_duration_`, `clear_wake_word_verdict_` and `detection_`. `VoiceAssistant` is `final` since 2026.12, so this is done through explicit template instantiation instead of a derived class. If they are missing, the build fails. If only their sequence changes, this only shows in the dialog probe.
- **Follow-up question:** The microphone only opens after `finished`, so after the player has been restored. If music is playing there again, the device hears it too.
- **On the device (36, old version):** The follow-up question works, the gap is measured in docs/checks.md, "Device test". Not specifically checked: whether the voice from the external speaker triggers the stop word or wake word (the device does not know this signal and cannot cancel it out). The version from card 41 has not been checked on the device with speech yet.

Evidence: dialog probe on the computer with the real `voice_assistant.cpp` and the real dialog.yaml, without errors (most recently 2026-12-25 with "Keep listening" and ESPHome 2026.12.2, 116 checks). Simulated are the microphone, audio buffer, stop word model and the automations taken from the base. In the folder `firmware/probe/` (preferably in a copy of `firmware/` outside the project):

```sh
uvx --python 3.13 --from esphome==2026.12.2 python prepare.py
uvx --python 3.13 --from esphome==2026.12.2 esphome compile dialog.yaml
.esphome/build/vpdialog/.pioenvs/vpdialog/program > probe.log 2>&1 &
uvx --python 3.13 --from esphome==2026.12.2 python check_dialog.py
kill $!
```

## Interrupting (2026-12-25)
"Okay Nabu, and tomorrow?" during a response ends it, and the question counts at once. Applies to responses and announcements, on the player and on the Voice PE. Switch **Ask while speaking**, on by default.
- **Sequence:** The base only ends the response on a wake word. `Interruption::heard` runs right before that and notes the word and the detection, because `voice_assistant.stop` deletes both. `on_cancel` recognizes the wake word as the cause and starts `vp_listen_again`. The button and the stop word still only end the response.
- **Conversation:** The conversation ID stays, so the assistant knows what "and tomorrow?" refers to.
- **The end of the response must not count as the question:** The Voice PE hears the player, and Sonos is still audible for about 0.5 s after it has reported the stop. In the first test HA took this rest for the question whenever somebody paused after the wake word. `Interruption` therefore measures the level of the microphone channel without automatic gain, in steps of 100 ms:
  - **Goes on speaking:** After the wake word it stays about as loud as the wake word was (at most 12 dB below) and louder than the response before. The device sends everything since the wake word, so nothing of the question is lost. The rest of the response is in the recording too, so a wrong word can come first, for example "What? And how late is it?".
  - **Pause:** The device waits until VoicePort reports the end of the playback, then another 0.5 s, together at most 1.5 s, and listens from then on. HA does not verify the wake word in this case, because its audio is not sent.
- **If HA does not request the audio around the wake word:** The device waits for the end of the playback, plays the wake sound and then listens.
- **Limits:** If the player is about as loud at the Voice PE as you are, the device cannot tell the two apart. If it takes a quiet question for a pause, the first words are missing. If HA rejects the wake word, the response has already ended and the question is lost.
- **Agent still writing:** The device waits for the end of the old run in HA, at most 2.5 s. Otherwise its `RUN_END` would end the new question.
- **Limit of the dialog probe:** It has neither an audio buffer nor levels, so it only checks the way without the audio. The rest is checked on the device: docs/checks.md, "Interrupting".

## Keep listening (2026-12-25)
After a response, "And tomorrow?" needs no wake word. Switch **Keep listening**, on by default. `vp_release_satellite` starts `vp_continue`, `Continuation` in dialog.h decides.
- **Only after a response that was heard:** not after a stop, an error, an announcement, with a muted microphone or a ringing timer. If the agent asks a question itself, ESPHome listens as before.
- **The device waits by itself, HA only starts when somebody speaks.** So HA does not lower the music after every response, no speech recognition runs on silence, and nothing is sent. The satellite is idle in HA during the wait, only the LED shows it.
- **Who counts:** `Interruption` measures the level in steps of 100 ms. Somebody speaks if it is about as loud as the wake word (at most 12 dB below) and at least 3 dB louder than the room before the wake word. The decision comes 1.2 s after the first loud step, three steps have to be loud. A short noise is therefore not enough, and a wake word is detected before that and starts its own run.
- **Nothing is lost:** The run starts with the audio buffer from 0.3 s before the first loud step, up to 2.4 s. It uses the way of the wake word audio, but without the ID of a wake word, so HA does not look for one. ESPHome would wait for a verdict and abort after 5 s, `Continuation::started` clears that.
- **The end of the response must not count as a question:** VoicePort reports `finished` about 1.4 s after Sonos has become silent. A question in this gap counts too, but only after a pause of 0.3 s and 6 dB louder than the response. That applies until 0.5 s after the report.
- **Soft sound** ([sounds/make.py](sounds/make.py)) as soon as it is quiet, at the latest 0.5 s after the report. It does not count as loud. Off if "Wake sound" is off.
- **No endless loop:** At most five questions in a row without a wake word (`MAX_ROUNDS`). Silence or the wake word start a new count.
- **If HA does not request the audio around the wake word:** There is no buffer. The device then starts the run right after the sound and ends it if HA hears no speech for 5 s.
- **Limits:** A television that is as loud at the Voice PE as you are is taken for a question. If you speak much more quietly than the wake word, the device does not react. If the response was started with the button, there is no wake word to compare with, everything 10 dB above the silence then counts.
- **Limit of the dialog probe:** as above, it only checks the way without the audio. On the device: docs/checks.md, "Keep listening".

## Early start (card 40, 2026-12-19)
HA only sends `INTENT_PROGRESS` if the response gets longer than 60 characters and the TTS can stream. The URL from `RUN_START` then already delivers audio while the agent is still writing. `on_intent_progress` hands it over immediately, and `on_tts_end` then does not hand it over again.
- **Short responses** go through `on_tts_end` as before.
- **End before `on_tts_end`** (for example rejected): `vp_early_end` remembers the report, `on_tts_end` releases the dialog with it.
- **Stop while the agent is writing:** immediate, as with every response. ESPHome also aborts the run in HA. If `TTS_END` still arrives, `on_tts_end` ends the dialog again right away and HA receives a second completion report without consequences.
- **Agent error:** `vp_watch_early` stops the response.

## Announcements (card 41, 2026-12-20)
The assigned silent player is enough for ESPHome to report `ANNOUNCE` and `START_CONVERSATION`. `on_announce` then gives it the chime and the announcement one after the other, `on_speech` sends the announcement through `voiceport_tts` like a response. HA waits until `finished` arrives. With `start_conversation` and `ask_question` the device listens afterwards.
- **Chime:** The Voice PE plays it itself (`vp_chime`), only the speech comes from the speaker. Two jobs in a row would create a pause on the speaker. With a very fast player, the two can overlap.
- **Custom media (`media_id`)** are routed by HA through the converter of ESPHome (`/api/esphome/ffmpeg_proxy/`).
- **An announcement during a response** replaces it, as in the original.
- **Wake words** are read by HA itself again. `wake_words.py` stays for devices whose firmware does not report `ANNOUNCE`.
- **Limit:** If the device does not listen after `ask_question` (stop, error, muted), HA waits for the answer without a time limit. After a stop this is also the case in the original.
- **On the device (2026-12-20):** HA showed the new features after flashing without a reload. A text announcement ran through with Sonos, the satellite switched to "responding" and after `finished` to "idle". Sonos only accepted it after 7.3 s, in total it took 19.6 s. The HA server was at 99% load, which is the suspected cause. Repeat with a free server.
- **Conversation on the device (2026-12-20, 13:51 and 13:52):** Both times Sonos played the question immediately, and 0.2 to 0.5 s after `finished` the device listened without a wake word. The first time HA detected no speech for 8 s and aborted with `stt-stream-failed`. Daniel had already said something, probably before listening began, not proven. The second time the answer arrived, was processed and the response ran until `finished`.
- **Answers are commands:** With `start_conversation`, HA passes the answer to the assistant. "Green" as the answer to the test question turned on four lamps in green. For tests, choose a question whose answer does not switch anything.
- **Further runs on the device (2026-12-20):** Announcement without a chime 11.0 s (13:55). Announcement while music played 8.2 s (13:57), Sonos reported `playing` throughout with the same volume. Then a normal question with a follow-up question while music played: 0.1 s after the follow-up question the device listened without a wake word, same conversation ID, the answer arrived. The music only got quieter while listening (5% to 1%) and then louder again.

## Speaking without a pause (card 40, 2026-12-20)
With `wake_word_audio`, the base 26.12.0 keeps the last 1.5 s of audio and sends it along at the start. HA verifies the wake word once more and cuts it off, the rest goes to speech recognition. The wake sound and the 300 ms waiting time are then dropped.
- **Only if HA requests the audio** (`is_wake_word_audio_active()`): "Next-generation voice" in HA Labs must be on and the "Voice Support" app must be able to verify all selected wake words. Otherwise the device behaves as before, with sound and waiting time.
- **`wake_words.py` is only needed with firmware that does not report `ANNOUNCE`:** Without `ANNOUNCE`, HA does not request the wake words itself and then does not know that it should request the audio. VoicePort triggers the request (`_update_satellite_config`).
- **Waiting time 5 s instead of 2 s:** The device (base) and HA both wait 2 s for the verification by "Voice Support". The device aborts first (`wake-word-verification-timeout`), and the question is lost. HA, on the other hand, continues without a result after its limit. core.yaml therefore sets `wake_word_audio: timeout: 5s`, more than HA's maximum of 4 s (connection 1 s, start 1 s, verification 2 s).
- **Fast responses:** If `TTS_END` arrives while the microphone is still closing, the next state is only in `desired_state_` since 2026.12. `is_held` takes this into account.
- **Limit of the dialog probe:** It does not simulate `micro_wake_word` and the audio buffer. Speaking without a pause can only be checked on the device.

## Evidence
In the prepared folder `build/upstream` (README.md, section "Building the original", up to and including `perl`), the player line in a copy of the configuration was replaced by the following:

```yaml
  on_tts_end:
    - logger.log:
        format: "VOICEPORT_URL %s"
        args: ["x.c_str()"]
```

`esphome compile --only-generate` with ESPHome 2026.6.0 ran successfully. In the generated `main.cpp` the action is attached to `va->get_tts_end_trigger()`, and `va->set_media_player(...)` is missing. Cross-check with the original configuration: the call is present there. No firmware image was built and nothing was flashed. Only use the log line for testing, because the URL contains an access token.

## Wake words (card 39, 2026-12-19)
The device reports `ANNOUNCE`, so HA reads the words itself. The following only applies to firmware without it.

The ESPHome integration always creates "Wake word" and "Wake word 2" but only fills them with `ANNOUNCE` (`async_added_to_hass` in `esphome/assist_satellite.py`, HA 2026.12.2). The firmware answers the request even without `ANNOUNCE` and stores the active words itself (`WakeWordModel::enable`).
- **Solution:** `custom_components/voiceport/wake_words.py` triggers the request after every connection (`_update_satellite_config`). ESPHome does everything else as in the original: selection, "No wake word", second word starts "Assistant 2". The firmware stays unchanged.
- **Rejected:** custom select fields in the firmware. HA only assigns the spoken word to an assistant through its own fields, so the second word would always have started "Assistant 1". Reporting `ANNOUNCE` would allow announcements that the device does not perform.
- **Check with HA updates:** The method is not public. `tests/test_wake_words.py` checks it in the pinned HA version. If it is missing, VoicePort warns in the log and the words stay as they are.
- **On the device:** Both words respond. Not checked are "No wake word" in the second field and whether the second word starts "Assistant 2".
