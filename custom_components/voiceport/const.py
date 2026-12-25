"""Constants for VoicePort."""

DOMAIN = "voiceport"
ESPHOME_DOMAIN = "esphome"

# Key in entry.options: entity ID of the media player for Assist responses.
CONF_MEDIA_PLAYER = "media_player"

# Keys in entry.options: entity IDs of further players that the user can switch to, and
# the one that is selected now. Missing or no longer offered counts as the one above.
CONF_MORE_PLAYERS = "more_media_players"
CONF_SELECTED_PLAYER = "selected_media_player"

# Key in entry.options: speech volume in percent, 0 to 100. Missing until the user
# sets one. Check for None, because 0 is a valid volume.
CONF_SPEECH_VOLUME = "speech_volume"

# Key in entry.options: lower the music of the player while the Voice PE listens.
# Missing in entries from before this option, which counts as off.
CONF_DUCK_MUSIC = "duck_music"

# Key in entry.options: entity IDs of players that also get quieter while the Voice PE
# listens, for example a TV. Independent of the option above.
CONF_DUCK_PLAYERS = "duck_media_players"

# Key in entry.options: lower it with a silent announcement instead of the volume, only
# on Sonos. Missing counts as off.
CONF_DUCK_ANNOUNCE = "duck_with_announcement"

# Keys in entry.options: what to hear if no sentence matched, and instead of the
# confirmation of an action. Values of Reply in rules.py, missing counts as "speak".
CONF_NOT_UNDERSTOOD = "not_understood"
CONF_CONFIRMATION = "confirmation"

# Key in entry.options: speak on the Voice PE if the player cannot. Missing counts as on.
CONF_FALLBACK = "voice_pe_fallback"

# Key in entry.options: repeat the last response after "Pardon?" and shorten it after
# "shorter". Missing counts as on.
CONF_PARDON = "pardon"

# Key in entry.options: let Sonos fetch silence while the assistant is thinking, so that
# the speech starts at once. Missing counts as off.
CONF_WARM_START = "warm_start"

# Set by ESPHome from the firmware's project name "Nabu Casa.Home Assistant Voice PE".
# Custom firmware has to keep that project name.
VOICE_PE_MANUFACTURER = "Nabu Casa"
VOICE_PE_MODEL = "Home Assistant Voice PE"

# Events of the Voice PE, see docs/protocol.md.
EVENT_TTS = "esphome.voiceport_tts"
EVENT_STOP = "esphome.voiceport_stop"
EVENT_PREPARE = "esphome.voiceport_prepare"
