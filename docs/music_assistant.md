# Music Assistant (card 42, 2026-12-20)
Sources: code of `music_assistant` in HA Core 2026.12.2, [music-assistant/server](https://github.com/music-assistant/server) 2.11.1 (`controllers/players/announcements.py`, `providers/sonos/player.py`), [music-assistant/client](https://github.com/music-assistant/client) 1.8.1. Read, tested with a simulated action and checked on one Sonos speaker, see the end. Check again when Music Assistant is updated.

- **Location:** `async_announce_music_assistant` in announce.py, `async_play_reported_announcement` in playback.py. The strategy is `ANNOUNCE` as for Sonos, speech.py distinguishes by `platform`.
- **Action:** `music_assistant.play_announcement` with `url`, `announce_volume` and `use_pre_announce: false`. Without the last field, Music Assistant plays a chime of its own for TTS URLs.
- **Two ways in Music Assistant:** If the player can do announcements itself (for example Sonos), it mixes them into the music. Otherwise Music Assistant pauses the music, sets the volume, plays the announcement and restores volume and playback. HA does not learn which way applies.
- **Volume:** Music Assistant limits it per player, by default to 15 to 75. A speech volume of 10% therefore becomes 15%. Volume 0 would be audible, hence `SKIP` in the strategy and `ValueError` in the adapter. Without a speech volume, the setting in Music Assistant applies, by default 85% louder than the music.
- **End:** The action only returns once the announcement is over and the player is restored. This gives `FINISHED`, unlike Sonos. On the second way, Music Assistant waits at least 2 s longer than the announcement lasts, so a follow-up question opens correspondingly later there. If the action returns more than 2 s before the earliest possible end, it counts as `STOPPED`.
- **Start:** Not reported. `playing` goes to the device as soon as the first audio of the response is available, after 20 s at the latest.
- **Errors:** When the connection is lost, the client aborts open commands with `CancelledError`. This is turned into an error, otherwise it would look like a stop on the device.
- **Stop on the Voice PE:** Music Assistant has no command for canceling. `media_stop` waits there for the end of the announcement and would then end the music, so it is not sent. The announcement speaks to the end, the device reports `stopped` immediately. A new response waits in Music Assistant until the old one is over (there at most 120 s).
- **Lower music while listening:** Before the announcement, VoicePort waits until HA reports the old volume (`wait_for_report`). Otherwise Music Assistant could remember the lowered volume and restore it afterwards.
- **Player that is off:** Music Assistant turns it on for the announcement and leaves it on.
- **Nothing playing:** An announcement instead of `play_media` in this case too, because it does not replace the queue.

## Acceptance on the device (2026-12-20, 14:30 to 14:34)
Integration 0.8.0, HA 2026.12.3, a Sonos speaker through Music Assistant, speech volume 20%. Daniel: everything fits. From the HA history and the recorded actions:
- **Without music (14:30):** `finished` 4.0 s after the action.
- **With music (14:33, radio at 36%):** lowered to 11% while listening, back at 36% before the announcement. The player kept reporting `playing` at 36%, so Music Assistant mixed the speech into the music.
- **Follow-up question:** `finished`, then the music was lowered for listening again 0.5 s later. The delay of at least 2 s only concerns the second way.
- **Stop:** `stopped` 2 s after `playing`, the music went on at 36%.
- **Not checked:** players without their own announcements (second way), groups, players that are off, loss of the connection to Music Assistant.
