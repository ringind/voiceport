# Voice commands: radio, shopping list and confirmation tone
Examples for your own automations around the Voice PE. They are not part of the integration, and VoicePort works without them. The sentences and spoken answers are German, the rest is English. [Other languages](#other-languages)

| File | What it does |
| --- | --- |
| [radio_script.yaml](../examples/voice_commands/radio_script.yaml) | Script "Play radio": finds a station in the Sonos favorites, otherwise in Music Assistant, and plays it in a room |
| [radio_automation.yaml](../examples/voice_commands/radio_automation.yaml) | "Spiele NDR 2 [im Wohnzimmer]" starts the script without a language model |
| [shopping_list_add.yaml](../examples/voice_commands/shopping_list_add.yaml) | "Füge Milch der Einkaufsliste hinzu" writes to the to-do list of your choice |
| [shopping_list_complete.yaml](../examples/voice_commands/shopping_list_complete.yaml) | "Streiche Milch von der Einkaufsliste" checks the item off there |
| [confirmation_tone.yaml](../examples/voice_commands/confirmation_tone.yaml) | A short tone when a command ends without a spoken answer |

## Setting up
1. **Script:** Under **Settings → Automations & scenes → Scripts**, create a new script, select **Edit in YAML** in the three dots menu and paste the file. Save it as "Play radio", so that its entity is `script.play_radio`.
2. **Automations:** Create a new automation for each file in the same way.
3. **Replace the placeholders:** all entities with `your_` in their name, plus rooms and stations. The top of each file says what to change.
4. **For a language model:** Expose only the script to Assist, under **Settings → Voice assistants → Expose**, and add the [instructions](#instructions-for-a-language-model).

No restart is needed. Each part also works alone, only the radio automation needs the script.

## Radio
- **Order:** First the favorites of the Sonos speaker (`source_list`), they start directly. Otherwise Music Assistant searches, and the script takes the station with the same name or else the first result.
- **Room:** The room you name, otherwise the area of the voice device, otherwise `default_room`. The keys under `rooms` are area IDs, for example `kuche` for "Küche". A room that is not listed also ends up in `default_room`.
- **Fixed list of stations:** The automation only reacts to the stations in its sentence. A placeholder such as `{station}` would also catch films, series and songs. A language model can start all other stations through the script.
- **Without Sonos:** Remove the two steps for the favorite. Music Assistant is then enough.
- **Words before the command:** Speech recognition sometimes hears "Und spiele …" or "Ich spiele …". The sentences therefore allow one such word at the beginning.
- **Answer:** Silent if it worked, because you hear the music. If the station is not found, the answer says so.

## Shopping list
**Why:** The built-in command of Home Assistant always writes to its internal shopping list, even if that list is not exposed to Assist. If you use another list, for example from Alexa or another to-do integration, the answer is a confirmation, but the item is missing on your list. Sentence triggers come before the built-in commands, so these automations take over.

- **Checking off instead of deleting:** "Lösche" and "entferne" also only mark the item as completed, so you can bring it back.
- **Similar names:** "Zwiebel" also finds "Zwiebeln", but "Eis" does not find "Reis". If several different items match, nothing changes and the answer asks for the exact name.
- **Checked answer:** The automations read the list again and only then answer "Milch hinzugefügt." or "Milch gestrichen." Otherwise they report the error.
- **Always spoken:** You cannot see the success, so the item is named. The option **After a completed command** of VoicePort does not shorten these answers.

## Confirmation tone
If an answer is empty, the voice device changes directly from `processing` to `idle`. The automation then plays a short tone from Home Assistant with `assist_satellite.announce`. With VoicePort it comes from the selected player, like every announcement.

- **When it plays:** after the radio automation, and after commands of a language model that replies with nothing, see below.
- **Commands without a language model:** If Home Assistant handles a command itself, it answers as before. For these you select a sound or silence in the [options of VoicePort](../README.md#spoken-a-sound-or-silent).
- **Limit:** The tone also plays if a run ends with an error after the sentence was recognized and there is no answer.

## Instructions for a language model
Add this to the instructions of your conversation agent. The effect depends on the model, so test it. A free sentence such as "Wir brauchen noch Milch" goes to the model, which needs your to-do list exposed to Assist. Unlike the automation, it may delete items completely.

```text
Radio stations: To play a radio station, always call the script tool "Play radio" (play_radio) with station = station name and room = the room of the voice device or the room the user named. Never use the media search for radio stations, even if it was used earlier in this conversation. Speech recognition may garble station names; pass the most likely real station name.

Confirmations after commands:
- Lights and sound (lights, music, radio, TV, media playback, volume): When the command was clearly understood and the tools carried it out successfully, your final reply must be completely empty (no text at all). The voice device then plays a short confirmation tone.
- Everything else (for example shopping list, timers, covers, climate, scenes, switches, appliances): After success, confirm in German in a few words and name what was changed, for example "Milch hinzugefügt.", "Milch gestrichen." or "Rollladen geschlossen."
- If you had to guess what the user meant, never reply empty: say briefly what you did, or ask a follow-up question before acting.
- Always speak to answer a question or to report that something failed or was not understood. Never confirm a change that no tool carried out.
```

Without the confirmation tone, remove the sentence about it.

## Other languages
Translate the sentences under `command`, the answers under `set_conversation_response` and `speech`, and the words that the steps "Clean up …" and "Read the station and the room" remove. `[...]` is optional, `(a|b)` is a choice, `{item}` is a placeholder. The syntax is in the [Home Assistant documentation](https://www.home-assistant.io/docs/automation/trigger/#sentence-trigger).

## What has been tested
As of 2026-12-22:
- **The original automations** run in one home with a Voice PE, Sonos and Music Assistant. Spoken on the device: starting radio stations and adding to the shopping list. Tested as text only: checking off and the instructions for the language model. The tone was only started by hand.
- **These neutral versions** were run in an isolated Home Assistant 2026.12.2 with simulated players and lists: sentences, rooms, errors and the tone. `tests/test_examples.py` checks their structure and the radio script with every change, but not the sentences.
- **Not tested:** the tone after a spoken command, and radio in a room other than that of the Voice PE.
