# Performance: measurement and measures (P1 to P5)
As of 2026-12-20, 15:20. P1 to P5 are closed. Home Assistant 2026.12.3, VoicePort 0.8.0, Sonos speaker, since the afternoon through Music Assistant. The host was at 36 to 37% load. Earlier measurements: [checks.md](checks.md), "Performance". Details of the changes in HA are in the local change log.

## Measurement script (P5)
[tools/messung.py](../tools/messung.py) reads the debug events of the pipeline and the logged actions and prints a table. It changes nothing and prints no tokens. `--hide-questions` leaves out what was said.

- **Live:** set `HA_URL` and `HA_TOKEN` (long-lived token of an administrator), then `.venv/bin/python tools/messung.py "EnhancedGPT schnell"`. So far only tested against a stand-in of the WebSocket API, not against Daniel's HA.
- **Offline:** pass saved answers of `assist_pipeline/pipeline_debug/get` and `logbook/get_action_calls` as JSON files.
- **Limits:** HA only keeps the last runs since its start. "Start" is the status `playing`: with Music Assistant the moment the first speech is available, with Sonos only the acceptance of the job. The sound on the speaker comes later in both cases.

First table, made offline from runs of 2026-12-20:

| Question | End found by | Answered by | Wake word check | Text recognized to first text | to text finished | Ready to player called | Player called to start | Text recognized to start |
|---|---|---|---|---|---|---|---|---|
| Wie früh ist es? | engine | agent, 2 rounds | 1.06 | 4.31 | 4.44 | 0.13 | 0.09 (Sonos, acceptance only) | 4.67 |
| Wie viel Uhr ist es? | engine | HA | 0.55 | 0.31 | 0.31 | 0.08 | 1.04 | 1.45 |
| Wie viel frisst es? | engine | agent, 1 round | 1.69 | 2.10 | 2.38 | 0.07 | 0.36 | 2.63 |
| Stopp. (as answer to a follow-up question) | HA | agent, 5 rounds | – | 6.17 | 6.51 | 0.07 | 0.79 | 7.09 |

Voice test with Daniel on the Voice PE, 2026-12-20, 15:12 to 15:13, Sonos through Music Assistant, host at 36% load. Daniel: OK.

| Recognized text | End found by | Answered by | Wake word check | Text recognized to first text | to text finished | Ready to player called | Player called to start | Text recognized to start |
|---|---|---|---|---|---|---|---|---|
| Wenn die Fenster sind offen. | engine | agent, 2 rounds | 0.51 | 2.60 | 2.97 | 0.06 | 1.14 | 3.86 |
| Wie wird das Wetter morgen? | engine | HA | 0.64 | 0.02 | 0.02 | 0.02 | 0.78 | 0.83 |
| Ist: Welche Lichter sind an? | engine | agent, 2 rounds | 0.59 | 2.24 | 2.83 | 0.15 | 1.52 | 4.04 |

A fourth run ended after 0.07 s, aborted by the device during the wake word check (`satellite_aborted`). The last two responses ended as `stopped` before their end, the cause was not checked.

## End of speech (P3)
Two detectors run at the same time: the speech recognition (Soniox) and HA itself, which waits for 0.7 s of silence ("default"). The first one wins. The script shows which one it was.

- In three of four runs Soniox was first. Once HA was first ("Stopp."), the text then followed after 0.08 s.
- **Derived, not measured:** because HA's detector runs along, the wait after the last word should normally stay below about 0.8 s. The events do not contain the last word itself. An exact value needs a recording of the spoken question.
- **Decision:** nothing to change. Only "aggressive" (0.25 s) would shorten it, and Daniel rejected that.

## Assistant (P1)
Measured in HA with `conversation.process`, agents alternating, time to the finished text in s, four runs each. One single run per question before that is left out, its first answer took 3.4 s both times.

| Question | previous agent, median (range) | "OpenAI schnell", median (range) |
|---|---|---|
| Sky | 1.83 (1.21 to 2.51) | 1.47 (1.28 to 1.80) |
| Temperature in the bedroom | 2.31 (2.08 to 2.62) | 2.01 (1.96 to 2.39) |
| Height of the Eiffel Tower | 2.94 (2.40 to 3.71) | 2.94 (2.72 to 3.25) |

- **Agent unchanged:** "OpenAI schnell" saves at most about 0.4 s, and the ranges overlap. Using it would change the fallback agent of Video Assist for all assistants. It stays unassigned.
- **New:** HA answers questions about open windows, tomorrow's weather and humidity itself (automation `voice_zustandsfragen`), in 0.01 to 0.03 s instead of 2 to 4 s through the agent. The lights question takes 0.01 to 0.03 s. All tested as text.
- **By voice:** only the weather question was answered by HA itself, 0.83 s from the recognized text to the start. The questions about windows and lights were recognized with a wrong or additional word, matched no sentence and went to the agent (3.86 and 4.04 s). The agent answered the lights question, but for the windows it said that it has no window sensors. The sentence triggers for windows and lights are therefore not confirmed by voice, humidity was not asked.
- **Already local:** time, date, current weather and room temperature, through `prefer_local_intents`. Misheard questions such as "Wie früh ist es?" still go to the agent.
- **Stays as it is:** a bare "Stopp." goes to the agent, which then tries to pause players (6.5 s). Daniel decided on 2026-12-20 not to change that.
- **Server load:** this morning's full load has passed, Jellyfin is at under 1%. The cause was not investigated further.

## Start on the speaker (P2)
- **Already as intended:** short responses come as MP3 (24 kHz, mono, about 40 KB for 3.4 s) without conversion, and through the internal address. Once generated, HA delivers them in under 0.02 s. WAV at 48 kHz would be about nine times as large.
- **What remains:** generating the speech, 0.4 to 1.0 s until the first audio. Short responses take longer, because HA only streams from 60 characters on. Neither VoicePort nor an option in HA can change that.
- **Decision:** no change. Not measured: the time from the first audio to the sound on the speaker through Music Assistant, and other voices or engines. Both need test announcements in the room.

## Hand over the address earlier (P4)
Not built. VoicePort calls the player 0.07 to 0.13 s after the response is ready. An earlier address could save this and the preparation in the player, but the speech itself can only be generated once the text exists. In return, music would be interrupted during the whole thinking time, and an error of the agent would leave the player waiting. It would also need new firmware. Reconsider if a measurement with sound shows that the player needs much time to prepare.
