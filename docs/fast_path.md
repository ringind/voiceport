# Fast path to the response
How VoicePort keeps the time until the response short, what happens if something fails on the way, and what you can do yourself. [Deutsch](de/fast_path.md)

Tested on a computer and on 2026-12-25 on a Voice PE with Sonos, directly and through Music Assistant ([results](checks.md#device-test-of-0121-2026-12-25)). Not tested on the device: the volume after a crash.

## Where the time goes
| Section | Who decides |
| --- | --- |
| End of the question is recognized, speech becomes text | Home Assistant, setting "Finished speaking detection" |
| The assistant answers | A language model takes the longest, often several seconds |
| Text becomes speech | The text-to-speech engine. With streaming, the first sentence is enough |
| Response reaches the player and starts | VoicePort and the player |

VoicePort only controls the last section. It moves as much of it as possible into the thinking time.

## What VoicePort does
- **Prepare while the assistant thinks:** As soon as the question is understood, the Voice PE sends `esphome.voiceport_prepare`. The integration answers `ready`. When the response arrives, it no longer has to wait for the network before playing.
- **Load once:** The player gets an address of VoicePort (`/api/voiceport/audio/`), which passes the sound on while it is still being generated. Before, player and VoicePort each loaded it. Announcements with your own audio no longer wait for the measurement of their length.
- **Set the speech volume directly:** On simple players VoicePort no longer waits until the old volume is reported before setting the speech volume. The old one returns after the response. Music Assistant, Squeezebox and ESPHome need the wait, because they restore the volume they find.
- **Thinking sound:** The switch **Thinking sound** of the Voice PE, off by default, plays a short sound on the Voice PE if there is no response one second after the question. This does not make the response faster, but you notice that it is coming.
- **Start Sonos before the response:** The option **Let Sonos start before the response** is an experiment, off by default. The speaker already plays silence while the assistant thinks, and the speech follows in the same stream. The music stays quieter during that time. It needs the enabled button "Cancel announcement". If the response is not MP3 or in another format than the silence, it is played as usual. VoicePort remembers the format for the next time. The speech cannot be faster than the buffer of the speaker, and in the device test nothing was noticeably gained. One of three responses came twice, the cause is open. Leave it off.

## What you can do
- **Give the language model the right instructions,** see [below](#instructions-for-the-language-model).
- **Expose fewer entities to Assist.** With every question, the model gets a list of all exposed entities. Players with two entities, switches of devices and settings nobody asks about by voice make it longer. The exposure applies to all assistants, so check what the others need.
- **Let Home Assistant handle simple commands itself.** Set the assistant to prefer handling commands locally. "Turn on the light" then needs no language model.
- **A sound instead of a confirmation** saves the speech, see [Spoken, a sound or silent](../README.md#spoken-a-sound-or-silent).
- **Select the entity of the Sonos integration** for a Sonos speaker, not the one of Music Assistant.

Home Assistant already keeps speech it has generated once, so VoicePort does not generate frequent sentences in advance.

### Instructions for the language model
Add this to the instructions of your conversation agent (**Settings → Devices & services →** your language model **→ Conversation agent → Instructions**). Keep a copy of the old text, so that you can go back.

```text
Your answers are read aloud.
- Start at once with the answer itself, in one short sentence of at most eight words. No introduction, and do not repeat the question.
- Use at most two sentences, unless the user asks for details. No lists, no formatting, no links.
- If you need several devices or states, request them all in one step.
- Do not announce what you are about to do. Call the tool first, then answer.
```

- **Why a short first sentence:** With streaming, the speech starts as soon as the first sentence is complete. This only helps if both the model and the text-to-speech engine stream. Otherwise only the shorter answer saves time.
- **Why in one step:** Every round of tool calls is another request to the model.
- **Nothing that changes in the instructions:** Home Assistant sends your instructions first, then the list of entities. Some providers, for example OpenAI, process a beginning they already know faster. A template with current states, such as a list of the lights that are on, changes the beginning, and everything after it is processed again. A [sentence trigger](https://www.home-assistant.io/docs/automation/trigger/#sentence-trigger) answers such a question without the model. If you need the template, put it at the very end of your instructions.
- **Check the effect:** Ask the same question five times before and after. The time per section is in the three dots menu of the assistant under **Debug**. Measure first, because the effect depends on the model.

For radio, shopping list and silent confirmations there are [more instructions](voice_commands.md#instructions-for-a-language-model).

## If something fails
Exactly one of them speaks: the player or the Voice PE.

1. **The player does not load the sound.** VoicePort waits 10 s, after a few responses three times the slowest one so far (5 to 15 s). Then it withdraws the address, which from then on answers "410 Gone". So the player cannot start late, and the Voice PE speaks. A player that has loaded the sound is considered to be speaking, even if it reports nothing.
2. **The integration does not answer.** The Voice PE withdraws the response and speaks itself: after 2 s if it knows the integration, otherwise after 5 s. If the integration has answered `ready`, after 15 s without a report.
3. **The Voice PE is gone.** The integration only starts the player if the Voice PE has confirmed a report within the last 10 s. During the response it reports `lease` every 5 s. If the Voice PE no longer knows the response, or three in a row get lost, the playback ends and the player is restored.
4. **No player is selected.** The Voice PE speaks.

With the option **Voice PE speaks if the player fails** turned off, cases 1 and 4 end silently. Case 2 does not depend on it, because then nobody can be asked.

**After a crash:** VoicePort notes every volume it changes in the storage of Home Assistant (`voiceport.volumes`) and restores it after the start, unless somebody has changed it since.

**One speaker, two entities:** If a speaker exists through Sonos and Music Assistant, both entities count as one player. Responses wait for each other, and lowering is shared. VoicePort recognizes this by the same unique ID.

## Mixed versions
Firmware and integration agree on the version by the field `v` ([protocol](protocol.md)). Older firmware works with this integration and the other way round. Preparing, `lease` and `local` then stay unused.
