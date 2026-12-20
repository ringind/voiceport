# Comparison with hass-tts-relay
As of 2026-12-20, [Deutsch](de/comparison_hass_tts_relay.md). Compared: [charludo/hass-tts-relay](https://github.com/charludo/hass-tts-relay) version 0.2.0 (commit `23795d5` of 2026-11-27) with [ringind/voiceport](https://github.com/ringind/voiceport) 0.9.0. Read only, nothing taken over.

> **License:** hass-tts-relay is under **AGPL-3.0**. VoicePort is under MIT. Code from hass-tts-relay must therefore not be copied into VoicePort, otherwise VoicePort would have to be under the AGPL. Rebuilding ideas and behavior is allowed, the implementation must be written independently. All proposals below are meant that way.

## 1. What hass-tts-relay does

Same goal as VoicePort: play responses and announcements of a voice satellite on any `media_player`, lower music while listening. The way is fundamentally different, though.

| Point | hass-tts-relay | VoicePort |
| --- | --- | --- |
| **Approach** | Pure HA integration. Monkey-patches the internal methods `AssistSatelliteEntity._internal_on_pipeline_event` and `_resolve_announcement_media_id` and reads the response address there | Own firmware on the Voice PE hands the address to the integration as an event, no intervention in HA internals (except `wake_words.py` as a fallback) |
| **Satellites** | Any `assist_satellite`: Voice PE with original firmware, Linux Voice Assistant, Wyoming and so on | Only the Voice PE with VoicePort firmware |
| **Firmware** | Stays original, updates from Nabu Casa keep coming | Must be flashed, updates only by USB |
| **Is the satellite still heard?** | Yes, it keeps playing the response itself. Option `silence`: the satellite gets a silent copy of the same length made with ffmpeg, so LED and follow-up timing fit. Or unplug the speaker | No, the internal speech is replaced in the firmware, the dialog waits for the real end on the player |
| **Target players** | Only players with announcements (Sonos, Music Assistant, ESPHome, Squeezebox, B&O, OwnTone). Others only through Music Assistant | Sonos and Music Assistant by announcement, all others by `PLAY` or `RESTORE` with own volume and restore logic |
| **Configuration** | One integration, "routes" as subentries (several satellites to one player) or YAML | One config entry per Voice PE |
| **Reply rules** | Jinja rules per route: replace the response with a sound, drop it, for example "quiet on misses", "chime instead of confirmation", intent card `type: tts_relay` with `title: silent` | Nothing of the kind |
| **Own sounds** | Folder `<config>/tts_relay/sounds/`, action `tts_relay.reload` | No |
| **Ducking while listening** | From `run-start` to `stt-vad-end`. Sonos: a silent announcement (`duck.mp3`) is started and cancelled through the Sonos websocket. Others: volume to 30% | From the satellite state `listening`, volume to 30%, shared per player, never during a response |
| **Volume change while ducked** | Patches `async_set_volume_level` / `volume_up` / `volume_down` of the player and holds changes back; "quieter" works relative to the volume before ducking | Changes of the user are kept (`user_change.py`) |
| **Streaming long LLM responses** | Option `stream`, starts at `intent-progress` with `tts_start_streaming` | The firmware hands over the address while the assistant is still writing (0.7.0) |
| **Format** | The Voice PE asks for FLAC, Sonos cannot play it: option `convert_to_wav` with ffmpeg, repair message | The firmware asks for MP3, no problem |
| **End of playback** | Not detected, "fire and forget" | Length is measured, exactly one final report to the device, follow-up question only when the player is free |
| **Stop** | Action `tts_relay.stop`, cancels Sonos announcements directly through the internal Sonos websocket | Stop word or button on the device; Sonos cancel only if the HA button "Cancel announcement", disabled by default, is enabled |
| **Announcements to several satellites** | The same text to the same player within 5 s plays only once | Duplicates only recognized by ID per device, the same announcement through two Voice PEs plays twice |
| **Pre-announcement chime** | Dropped | Played by the Voice PE itself |
| **Tests/CI** | pytest, hassfest, HACS, Nix flake, release zip | pytest, hassfest, HACS, firmware build, browser installer, release with firmware |
| **Minimum HA version** | 2026.11 | 2026.12.2 |

## 2. Advantages of hass-tts-relay over VoicePort

1. **No flashing.** The biggest advantage: installation in minutes, the original firmware and its updates stay, no USB, no entering the Wi-Fi again.
2. **Any satellite.** Also works with Linux Voice Assistant, Wyoming and other ESPHome satellites. Several satellites per route.
3. **Reply rules and own sounds.** "Quiet on misses" makes false wakes much less annoying, "chime instead of confirmation" and `silent` per intent card save talking time. Rules can react to HA states (night mode).
4. **Sonos ducking by silent announcement.** Sonos ducks the music itself, the real volume is never touched, so nothing has to be restored.
5. **Sonos announcement can be cancelled directly,** without the user having to enable a hidden button.
6. **Volume commands while ducked** are applied cleanly relative to the original volume.
7. **Announcement deduplication** across several satellites.
8. **YAML configuration** for people who want everything in Git.
9. **Small code** (about 70 KB of Python), easier to overview.

## 3. Disadvantages of hass-tts-relay compared to VoicePort

1. **Depends on HA internals.** Three monkey patches (pipeline callback, announcement resolution, volume methods of the player) plus access to internal Sonos objects (`speaker.websocket`). Every HA update can break it silently, the author warns about this himself. VoicePort is clearly more robust here.
2. **Double output** without `silence`. With `silence` it needs ffmpeg and one transcoding per response.
3. **No end synchronization.** The satellite only knows the length of the (silent) copy, not whether the player really played. A follow-up question can start while the player still speaks or when it did not play at all. VoicePort reports exactly one end and only opens the microphone after it.
4. **Only players with announcements.** VoicePort additionally handles simple players with own volume and restoration, including resuming the music.
5. **No error feedback on the device.** If the player fails, nobody notices. VoicePort shows the red LED ring.
6. **FLAC problem with Sonos** on the Voice PE, needs conversion (up to 100 ms more) or own firmware.
7. **Ducking ends at `stt-vad-end`** and only starts at `run-start`; announcements with the same text within 5 s are dropped on purpose (legitimate repetitions too).
8. **AGPL-3.0,** irrelevant for users, restrictive for reuse.
9. **Little tested:** version 0.2.0, one author, tested with Sonos.

**Conclusion:** hass-tts-relay wins on getting started and reach (no flashing, any satellite) and on convenience features (rules, sounds). VoicePort wins on robustness, dialog synchronization, player coverage and error behavior. The convenience features can be rebuilt independently for VoicePort, the basic approach (patching HA internals) does not fit our design decisions.

## 4. Improvements and new features for VoicePort

Numbers R1 to R11 (R = "relay comparison"), so they do not collide with Z/B/D/T from the [ideas](improvements.md). Where: integration (I), firmware (F), repository/docs (R). Effort in cards.

| No. | Measure | Where | Benefit | Effort | Risk |
| --- | --- | --- | --- | --- | --- |
| **R1** | **"Quiet on misses":** If no intent matched, do not speak an apology (optional, switch in the options). The firmware knows the response text (`on_tts_start`) and can send it or a flag with `voiceport_tts`; cleaner: HA delivers `no_intent_match` in the intent result, which reaches the device through `on_intent_end` or a pipeline event. Check feasibility in the probe first | F, I | high, false wakes become almost inaudible | medium, 1 to 2 cards | medium, flashing |
| **R2** | **Light reply rules:** selectable per Voice PE "chime instead of confirmation" (intent successful, short sound on the player or the Voice PE) and "intent card `silent`" (no response, for example when starting music). No Jinja engine, only fixed rules, needs the same information as R1 | F, I | medium to high | medium, 2 cards (after R1) | medium |
| **R3** | **Own sounds:** folder `<config>/voiceport/sounds/` for confirmation and error sounds, served statically by HA. Basis for R2 | I | medium | low, 1 card | low |
| **R4** | **Sonos stop without a hidden button:** check during setup whether "Cancel announcement" is enabled, otherwise a repair message with a one-click explanation, or enable the button after consent in the config flow. No access to Sonos internals | I | medium, the stop word really works | low, 1 card | low |
| **R5** | **Action `voiceport.stop`:** cancel a running response or announcement from automations (for example a doorbell interrupts). Uses the existing stop path | I | medium | low, 1 card | low |
| **R6** | **Announcement deduplication:** play the same announcement (same text or same media address) for the same player only once within a few seconds when several Voice PEs point to one player. Both devices still get a final report | I | medium, with several Voice PEs per room | low, 1 card | low |
| **R7** | **Check volume commands while ducked:** test "quieter" and "volume 50" while music plays. Expected: applies to the original volume, not the lowered one. If restoration and intent race: finish the restoration before the intent runs. No patching of player methods | – / I | medium, prevents "music suddenly far too quiet" | low, 1 test card (+1 fix) | low |
| **R8** | **Sonos ducking by announcement clip (check the variant):** instead of volume 30%, a silent announcement that Sonos ducks itself. Cancel through the HA button from R4 instead of the Sonos websocket. Advantage: the real volume is never touched. First check whether the cancel through the official button is fast enough | I | medium | medium, 1 to 2 cards | medium, Sonos behavior |
| **R9** | **More announcement players:** ESPHome media players (for example a second Voice PE, ESP speakers) and Squeezebox as `ANNOUNCE` adapters, only after testing volume and continuation of the music | I | medium | medium, 1 card each + test | low to medium |
| **R10** | **README section "Alternatives":** honest comparison with hass-tts-relay (no flashing, any satellite versus dialog synchronization, error display, all players). Helps users choose and sharpens our profile. Only link, take nothing over | R | medium | low | none |
| **R11** | **Strategic option "mode without firmware":** the VoicePort integration could offer a passive mode for satellites without VoicePort firmware. Deliberately **not recommended**: it would need the same patches of HA internals, contradicts our design decision and duplicates hass-tts-relay. R10 instead | I | high (reach) | high | high |

### Relation to existing items
- **B5 (night volume)** can be extended by R2/R3 (softer sound at night), but stays useful as a README example.
- **Z1 (emergency output on the Voice PE)** remains our unique feature compared to hass-tts-relay, which has no error feedback at all.
- **D6 (firmware updates through HA)** gains weight: "no flashing" is the biggest advantage of the other project. The more convenient updates are for us, the smaller the gap.

## 5. Recommended order
1. **R10, R4, R5, R6:** small, low risk, only integration and docs, one release.
2. **R7:** short device test with Daniel, fix if needed.
3. **R1:** the biggest gain in convenience, first feasibility in the probe, then firmware and flashing with Daniel's yes.
4. **R3, then R2:** builds on R1.
5. **R8, R9:** as needed.
6. **R11:** do not implement.

**Outcome (2026-12-20):** Daniel decided to implement everything except R11. R1 to R10 are in version 0.10.0, without a change to the firmware. How, and what has not been tested on real players: [checks.md](checks.md#comparison-with-hass-tts-relay-r1-to-r10-2026-12-20).
